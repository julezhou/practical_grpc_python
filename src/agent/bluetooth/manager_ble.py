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
        # 操作系统当前已连接的设备地址集合（用于标记扫描到的设备连接状态）
        self.connected_addresses: set[str] = set()
        # Agent 自己维护的 BleakClient 连接池（由 connect_ble 写入），
        # 不可被系统查询到的 BLEDevice 覆盖，否则后续读写会取不到客户端
        self.connected_devices: dict[str, BleakClient] = {}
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
        """
        管理蓝牙设备
        """
        address = device.address

        if address not in self.devices:
            logger.info("[新增设备] %s", address)

            self.devices[address] = agent_pb2.AgeBleDevice()
            self.devices[address].CopyFrom(device)

        else:
            logger.info("[更新设备] %s", address)

            target = self.devices[address]

            # 保留原来的 device_id
            target.name = device.name
            target.rssi = device.rssi
            target.local_name = device.local_name
            target.tx_power = device.tx_power

            # repeated 字段：先清空再更新
            target.ClearField("service_uuids")
            target.service_uuids.extend(device.service_uuids)

            # map 字段：先清空再更新
            target.manufacturer_data.clear()
            target.manufacturer_data.update(device.manufacturer_data)

            target.service_data.clear()
            target.service_data.update(device.service_data)

            # 更新连接状态
            target.connected = device.connected
            target.connecting = device.connecting

        logger.info(
            "[设备管理] 地址=%s | 名称=%s | 已连接=%s | 连接中=%s | 总数=%d",
            address,
            self.devices[address].name,
            self.devices[address].connected,
            self.devices[address].connecting,
            len(self.devices)
        )

        return self.devices[address]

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

    async def discover_scan(self, timeout=10, service_uuids: list = None):
        """
        发现扫描
        @param timeout: 扫描超时时间
        @param service_uuids: 扫描服务UUID
        @return: 扫描结果列表
        """
        logger.info("开始扫描...")
        devices = dict()
        try:
            self.available = True
            devices = await BleakScanner.discover(
                timeout=timeout,
                return_adv=True,
                service_uuids=service_uuids
            )
            await self.get_connected_devices()
            logger.info("扫描结束")
        except Exception as e:
            self.available = False
            logger.error(f"扫描时出错: {e}")
        logger.info("扫描结束")

        for address, (device, adv_data) in devices.items():
            logger.info("[发现设备] %s", address)

            # 同时保存 BLEDevice 与广播数据，避免 scan_ack 取不到 RSSI / UUID 等信息
            self.manage_device_enty_dto(device=device, adv_data=adv_data)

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
