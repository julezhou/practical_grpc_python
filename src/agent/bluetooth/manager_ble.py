# 蓝牙管理器
# 职责说明
# 1. 负责蓝牙设备的搜索、设备信息获取
# 2. 负责蓝牙设备的连接、断开、数据发送、数据接收
import uuid

import logging
import asyncio

from bleak import BleakScanner, BleakAdapter, BleakClient
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from agent.bluetooth.mac_utils import normalize_mac
from proto import agent_pb2

logger = logging.getLogger(__name__)


class ManagerBle:
    def __init__(self):
        self.client = None
        self.scanner = None
        # 已发现设备：MAC 地址 -> BLEDevice（连接模块依赖此结构，不可改成元组）
        self.devices: dict[str, BLEDevice] = {}
        # 与 devices 配套的广播数据：MAC 地址 -> AdvertisementData
        # bleak 3.x 中 rssi / service_uuids / tx_power / manufacturer_data 等
        # 均在广播数据中，BLEDevice 本身只有 address / name / details 三个槽位
        self.advertisements: dict[str, AdvertisementData] = {}
        # protobuf 设备台账（供旧接口 manage_device_enty 使用，
        # 与 BLEDevice 池分开，避免污染 devices 契约）
        self.proto_devices: dict[str, agent_pb2.AgeBleDevice] = {}
        # 操作系统当前已连接的设备地址集合（用于标记扫描到的设备连接状态）
        self.connected_addresses: set[str] = set()
        # Agent 自己维护的 BleakClient 连接池（由 connect_ble 写入），
        # 不可被系统查询到的 BLEDevice 覆盖，否则后续读写会取不到客户端
        self.connected_devices: dict[str, BleakClient] = {}
        # 已连接设备的最后一份快照：(BLEDevice, AdvertisementData | None)
        # 键为归一化 MAC；扫描重置时用于保留已连接设备，防止其从结果中消失
        self._connected_entries: dict[str, tuple[BLEDevice, AdvertisementData | None]] = {}
        # 蓝牙适配器是否可用（True 表示可用）。字段名与 status() 方法区分，
        # 避免属性与方法重名导致方法被覆盖。
        self.available = True

    async def status(self) -> bool:
        """
        探测蓝牙适配器是否可用。
        通过一次短扫描（1 秒）探测适配器工作状态。

        :return: True 表示适配器可用，False 表示不可用。
        """
        try:
            self.available = True
            await BleakScanner.discover(
                timeout=1,
            )
        except Exception as e:
            logger.error("发现设备时出错: %s", e)
            self.available = False
            return False
        return True

    async def get_connected_devices(self):
        """
        获取操作系统当前已连接的 BLE 设备
        """
        adapter = await BleakAdapter.get()

        devices = await adapter.get_connected_devices()
        # 仅记录系统报告已连接的地址集合，不覆盖 connected_devices
        # （后者由 connect_ble 保存 BleakClient 实例，供 GATT 读写使用）
        self.connected_addresses = {
            device.address for device in devices
        }

        logger.info(
            "[系统连接查询] 当前已连接设备数量: %d",
            len(self.connected_addresses)
        )

        return devices

    def _active_connected_keys(self) -> set[str]:
        """返回当前有效连接的归一化 MAC 集合（连接池 + 系统已连接）。"""
        keys = {normalize_mac(address) for address in self.connected_addresses}
        for address, client in self.connected_devices.items():
            if getattr(client, "is_connected", False):
                keys.add(normalize_mac(address))
        return {key for key in keys if key}

    def is_connected(self, address: str) -> bool:
        """按归一化 MAC 判断设备当前是否处于连接状态。"""
        key = normalize_mac(address)
        return bool(key) and key in self._active_connected_keys()

    def reset_scan_results(self) -> None:
        """开始新一轮扫描前重置上次扫描结果，但保留已连接设备。

        BLE 设备建立连接后通常不再发送广播，Bleak 扫描很可能发现不到它们。
        若直接清空 devices / advertisements，已连接设备会从新列表中消失，
        连接状态与 GATT 读写也会失真。因此这里只清除未连接设备的扫描缓存，
        并为已连接设备保留最后一次广播数据（用于 RSSI / 服务 UUID 展示）。

        注意：connected_devices（BleakClient 连接池）始终不动，保证连接实时性。
        """
        connected = self._active_connected_keys()
        kept_devices: dict[str, BLEDevice] = {}
        kept_advs: dict[str, AdvertisementData] = {}
        self._connected_entries = {}

        for address, device in self.devices.items():
            key = normalize_mac(address)
            if key not in connected:
                continue
            kept_devices[address] = device
            adv = self.advertisements.get(address)
            if adv is not None:
                kept_advs[address] = adv
            self._connected_entries[key] = (device, adv)

        # 兼容连接池中已有、但旧扫描池未登记的设备
        for address, client in self.connected_devices.items():
            key = normalize_mac(address)
            if key in self._connected_entries or not getattr(client, "is_connected", False):
                continue
            ble_address = getattr(client, "address", address)
            device = BLEDevice(ble_address, None, {})
            kept_devices.setdefault(ble_address, device)
            adv = self.advertisements.get(address)
            if adv is not None:
                kept_advs.setdefault(ble_address, adv)
            self._connected_entries[key] = (device, adv)

        self.devices = kept_devices
        self.advertisements = kept_advs
        logger.info(
            "已重置上次扫描结果；保留已连接设备 %d 台，当前连接池 %d 台",
            len(self._connected_entries),
            len(self.connected_devices),
        )

    def manage_device_enty_dto(
        self,
        device: BLEDevice,
        adv_data: AdvertisementData = None,
    ):
        """登记蓝牙设备及其广播数据。

        :param device: bleak 扫描得到的 BLEDevice 对象
        :param adv_data: 与之对应的广播数据（可选，含 rssi / service_uuids 等）
        """
        address = device.address
        is_new = address not in self.devices

        # devices 始终保存 BLEDevice，供 connect_ble 创建 BleakClient 使用
        self.devices[address] = device

        # 广播数据单独保存，供 scan_ack 构造 AgeBleDevice 使用
        if adv_data is not None:
            self.advertisements[address] = adv_data

        logger.info(
            "[设备管理] %s | 地址=%s | 名称=%s | 总数=%d",
            "新增设备" if is_new else "更新设备",
            address,
            device.name,
            len(self.devices),
        )

    def manage_device_enty(self, device: agent_pb2.AgeBleDevice):
        """登记 protobuf 格式的设备信息到 proto_devices 台账。

        注意：不写入 self.devices（该字典保存 bleak 的 BLEDevice，
        供 connect_ble 创建 BleakClient 使用，两者类型不可混用）。
        """
        address = device.address
        is_new = address not in self.proto_devices

        # 整体替换，保证 device_id / 时间戳 / repeated / map 字段同步更新
        stored = agent_pb2.AgeBleDevice()
        stored.CopyFrom(device)
        self.proto_devices[address] = stored

        logger.info(
            "[设备管理] %s | 地址=%s | 名称=%s | 已连接=%s | 总数=%d",
            "新增设备" if is_new else "更新设备",
            address,
            stored.name,
            stored.connected,
            len(self.proto_devices),
        )
        return stored

    def build_device(
            self,
            address: str,
            name: str = None,
            rssi: int = None,
            local_name: str = None,
            service_uuids: list = None,
            manufacturer_data: dict = None,
            service_data: dict = None,
            tx_power: list = None,
    ) -> agent_pb2.AgeBleDevice:
        """
        构建蓝牙设备信息
        @param address: 设备地址
        @param name: 设备名称
        @param rssi: 设备信号强度
        @param local_name: 设备广播名称
        @param service_uuids: 设备服务UUID
        @param manufacturer_data: 设备制造商数据
        @param service_data: 设备服务数据
        @param tx_power: 设备TX功率
        @return: 蓝牙设备信息
        """
        ageBleDevice = agent_pb2.AgeBleDevice()
        ageBleDevice.device_id = str(uuid.uuid4())
        ageBleDevice.address = address or ""
        ageBleDevice.name = name or ""
        ageBleDevice.rssi = rssi if rssi is not None else 0
        ageBleDevice.local_name = local_name or ""
        ageBleDevice.service_uuids.extend(service_uuids or [])
        ageBleDevice.manufacturer_data.update(manufacturer_data or {})
        ageBleDevice.service_data.update(service_data or {})
        ageBleDevice.tx_power = tx_power if tx_power is not None else 0
        ageBleDevice.connecting = False
        ageBleDevice.connected = False
        return ageBleDevice

    def detection_callback(self, device, adv_data):
        """
        检测回调
        @param device: 设备信息
        @param adv_data: 广播信息
        @return: 蓝牙设备信息
        """
        address = device.address

        logger.info(
            "[回调触发] 实例ID=%s | 地址=%s | 字典ID=%s | 数量=%d",
            id(self),
            address,
            id(self.devices),
            len(self.devices)
        )

        self.manage_device_enty_dto(device=device, adv_data=adv_data)

    async def discover_scan(
        self,
        timeout: float = 10,
        service_uuids: list = None,
    ) -> dict[str, tuple[BLEDevice, AdvertisementData | None]]:
        """执行一次 BLE 发现扫描并登记结果。

        每次扫描前都会重置上一轮扫描结果，同时保留当前已连接设备，
        保证扫描列表不残留旧设备、已连接设备连接状态实时准确。

        Args:
            timeout: 扫描时长（秒）。
            service_uuids: 可选的 Service UUID 过滤列表。

        Returns:
            本轮扫描发现的设备，并合并本轮未广播到的已连接设备，
            格式为 {MAC 地址: (BLEDevice, AdvertisementData | None)}；
            扫描失败时返回空字典。
        """
        logger.info("开始扫描，timeout=%s, service_uuids=%s", timeout, service_uuids)
        # 1. 重置上次扫描结果（保留已连接设备与连接池）
        self.reset_scan_results()
        scan_result: dict[str, tuple[BLEDevice, AdvertisementData]] = {}

        try:
            self.available = True
            scan_result = await BleakScanner.discover(
                timeout=timeout,
                return_adv=True,
                service_uuids=service_uuids,
            )
            await self.get_connected_devices()
        except Exception:
            self.available = False
            logger.exception("扫描时出错")
            return {}

        for address, (device, adv_data) in scan_result.items():
            logger.info("[发现设备] %s", address)
            # 同时保存 BLEDevice 与广播数据，供后续回执与连接使用
            self.manage_device_enty_dto(device=device, adv_data=adv_data)

        # 2. 合并已连接但本轮未广播到的设备（连接后通常不再广播）
        merged: dict[str, tuple[BLEDevice, AdvertisementData | None]] = dict(scan_result)
        connected = self._active_connected_keys()
        seen = {normalize_mac(address) for address in merged}
        for key, (device, adv) in self._connected_entries.items():
            if key not in connected or key in seen:
                continue
            if device.address not in merged:
                merged[device.address] = (device, adv)
                self.devices.setdefault(device.address, device)
                if adv is not None:
                    self.advertisements.setdefault(device.address, adv)

        logger.info(
            "扫描结束，本轮发现设备数：%d（含已连接设备共 %d）",
            len(scan_result),
            len(merged),
        )
        return merged

    async def runtime_scan(self, timeout=30):
        """
        运行时扫描
        @param timeout: 扫描超时时间
        @return: None
        """
        await self.get_connected_devices()
        scanner = BleakScanner(
            detection_callback=self.detection_callback
        )
        logger.info("开始扫描...")
        await scanner.start()
        try:
            self.available = True
            await asyncio.sleep(timeout)
        except Exception as e:
            self.available = False
            logger.error(f"扫描时出错: {e}")
        finally:
            await scanner.stop()

        logger.info("扫描结束")


manager_ble = ManagerBle()
