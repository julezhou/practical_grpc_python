# 蓝牙连接管理模块
import logging
import asyncio

from bleak import BleakClient

from agent.bluetooth.mac_utils import format_mac, normalize_mac
from agent.bluetooth.manager_ble import manager_ble

logger = logging.getLogger(__name__)


class ConnectBle:
    """
    BLE 设备连接管理
    """

    def __init__(self):
        pass

    def _get_client(self, address: str):
        """获取已经连接的客户端（按标准化 MAC 匹配，附带诊断信息）。"""
        mac = format_mac(address)
        client = manager_ble.connected_devices.get(mac)

        if client is None:
            # 列出当前实际已连接的设备，便于快速判断是地址写错还是尚未连接
            connected = ", ".join(sorted(manager_ble.connected_devices)) or "无"
            raise RuntimeError(
                f"设备 {address} 没有连接（当前已连接：{connected}）；"
                "请确认已发送 connect_device 命令，且 device_id 使用 BLE MAC 地址而非预设设备主键"
            )

        if not client.is_connected:
            manager_ble.connected_devices.pop(mac, None)
            raise RuntimeError(f"设备 {mac} 当前未连接")

        return client

    async def connect_device_by_uuid(self, uuid: str):
        """
        根据设备 UUID 连接 BLE 设备

        :param uuid: 设备 UUID
        :return: (是否成功, 消息)
        """
        try:
            if not uuid:
                return False, "设备 UUID 不能为空"

            # 遍历已经扫描到的设备
            target_address = None

            for address in manager_ble.devices:
                # bleak 3.x 的 BLEDevice 没有 metadata 属性，
                # 广播 Service UUID 保存在 manager_ble.advertisements 中
                adv = manager_ble.advertisements.get(address)
                service_uuids = adv.service_uuids if adv is not None else []

                # 忽略大小写进行匹配
                if uuid.lower() in [
                    item.lower() for item in service_uuids
                ]:
                    target_address = address
                    break

            # 未找到设备
            if target_address is None:
                return False, f"未找到 UUID 为 {uuid} 的 BLE 设备"

            # 调用现有连接方法
            logger.info(f"根据 UUID {uuid} 连接设备 {target_address}")
            return await self.connect_device(target_address)

        except Exception as e:
            logger.exception(f"根据 UUID {uuid} 连接设备失败")
            return False, str(e)

    async def connect_device(self, address: str):
        """
        连接 BLE 设备
        :param address: BLE 设备地址
        :return: (是否成功, 消息)
        """
        client = None

        # 标准化 MAC，保证连接池键与读写命令传入的地址写法无关
        mac = format_mac(address)
        compact = normalize_mac(address)

        try:
            if not compact:
                return False, f"设备标识 {address} 不是有效的 BLE MAC 地址"

            # 获取扫描到的设备对象；若键写法不同，则按归一化地址在扫描池中匹配
            device_info = manager_ble.devices.get(mac)
            if device_info is None:
                device_info = next(
                    (
                        dev for key, dev in manager_ble.devices.items()
                        if normalize_mac(key) == compact
                    ),
                    None,
                )

            if device_info is None:
                return False, f"扫描池中未找到设备 {mac}，请先执行蓝牙扫描"

            # 记录设备对象信息，便于排查连接问题
            logger.debug(
                "待连接设备：%s | 类型：%s | 地址类型：%s",
                device_info,
                type(device_info).__name__,
                type(address).__name__,
            )

            # 检查是否已经连接
            existing_client = manager_ble.connected_devices.get(mac)

            if existing_client is not None:
                if existing_client.is_connected:
                    return True, f"设备 {mac} 已连接"

                manager_ble.connected_devices.pop(mac, None)

            # 使用扫描得到的 BLEDevice 对象创建客户端
            client = BleakClient(device_info)

            # 建立连接
            await client.connect()

            if not client.is_connected:
                return False, f"设备 {mac} 连接失败"

            # 保存客户端实例（统一使用标准化 MAC 作为键）
            manager_ble.connected_devices[mac] = client

            logger.info(f"设备 {mac} 连接成功")

            return True, f"设备 {mac} 连接成功"

        except Exception as e:
            logger.exception(f"连接设备 {mac} 失败")

            # 清理连接记录
            manager_ble.connected_devices.pop(mac, None)

            # 清理可能残留的连接
            if client is not None and client.is_connected:
                await client.disconnect()

            return False, str(e)

    async def disconnect_device(self, address: str):
        """
        断开 BLE 设备
        :param address: BLE 设备地址
        :return: (是否成功, 消息)
        """
        mac = format_mac(address)

        try:
            client = manager_ble.connected_devices.get(mac)

            if client is None:
                return False, f"设备 {mac} 不存在连接记录"

            if client.is_connected:
                await client.disconnect()

            # 删除连接记录
            manager_ble.connected_devices.pop(mac, None)

            if client.is_connected:
                return False, f"设备 {mac} 断开失败"

            logger.info(f"设备 {mac} 已断开连接")

            return True, f"设备 {mac} 已断开连接"

        except Exception as e:
            logger.exception(f"断开设备 {address} 失败")
            return False, str(e)

    async def read_data(self, address: str, uuid: str):
        """
        读取 BLE 设备数据
        :param address: BLE 设备地址
        :param uuid: 特征 UUID
        :return: (是否成功, 数据)
        """
        try:
            # 获取已经连接的客户端
            client = self._get_client(address)

            # 读取特征值
            data = await client.read_gatt_char(uuid)

            logger.debug(
                "读取的数据：%s | 十六进制：%s",
                data,
                data.hex(),
            )

            return True, data

        except Exception as e:
            logger.exception(f"读取设备 {address} 数据失败")
            return False, str(e)

    async def write_data(
            self,
            address: str,
            uuid: str,
            data: bytes,
            response: bool = False
    ):
        """
        写入数据到 BLE 设备
        :param address: 设备地址
        :param uuid: 特征 UUID
        :param data: 写入数据
        :param response: 是否等待 GATT 写响应
        """
        try:
            # 获取已经连接的客户端
            client = self._get_client(address)

            # 写入特征值
            await client.write_gatt_char(
                uuid,
                data,
                response=response
            )

            logger.debug(
                "写入的数据：%s | 十六进制：%s",
                data,
                data.hex(),
            )

            return True, "数据写入成功"

        except Exception as e:
            logger.exception(f"写入设备 {address} 数据失败")
            return False, str(e)

    async def notify_data(
            self,
            address: str,
            uuid: str,
            duration: float = 30,
            callback=None,
    ):
        """BLE 数据通知（实时接收）。

        :param address: 设备地址
        :param uuid: 特征 UUID
        :param duration: 监听时长，None 表示持续监听
        :param callback: 自定义通知回调 (sender, data)；默认仅打印日志
        """
        client = None
        notify_started = False
        handler = callback or self.notification_handler

        try:
            # 获取已经连接的客户端
            client = self._get_client(address)

            # 开启通知
            await client.start_notify(uuid, handler)

            notify_started = True

            logger.info(f"设备 {address} 开始监听数据")

            # 持续监听
            if duration is None:
                await asyncio.Event().wait()
            else:
                await asyncio.sleep(duration)

            return True, "通知监听结束"

        except asyncio.CancelledError:
            logger.info(f"设备 {address} 通知监听已取消")
            raise

        except Exception as e:
            logger.exception(f"设备 {address} 数据通知失败")
            return False, str(e)

        finally:
            # 停止通知，但不主动断开蓝牙连接
            if notify_started and client is not None:
                try:
                    await client.stop_notify(uuid)
                    logger.info(f"设备 {address} 已停止通知")
                except Exception:
                    logger.exception(f"设备 {address} 停止通知失败")

    def notification_handler(self, sender, data):
        """
        BLE 通知数据回调

        :param sender: 特征值对象
        :param data: 接收到的数据
        """
        logger.info(
            "收到设备数据：%s | 十六进制：%s",
            data,
            data.hex(),
        )


# 全局实例
connect_ble = ConnectBle()
