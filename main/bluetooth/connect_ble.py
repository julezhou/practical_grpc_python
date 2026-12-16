# 蓝牙连接管理模块
import logging

from bleak import BleakClient
from .manager_ble import manager_ble

logger = logging.getLogger(__name__)


class ConnectBle:
    """
    BLE 设备连接管理
    """

    def __init__(self):
        pass

    async def connect_device(self, address: str):
        """
        连接 BLE 设备

        :param address: BLE 设备地址
        :return: (是否成功, 消息)
        """
        try:
            # 检查设备是否存在
            device_info = manager_ble.devices.get(address)

            if device_info is None:
                return False, f"设备 {address} 不存在"

            # 检查是否已经连接
            existing_client = manager_ble.connected_devices.get(address)

            if existing_client is not None:
                if existing_client.is_connected:
                    return True, f"设备 {address} 已连接"

                # 清理失效连接
                manager_ble.connected_devices.pop(address, None)

            # 创建客户端
            client = BleakClient(address)

            # 建立连接
            await client.connect()

            if not client.is_connected:
                return False, f"设备 {address} 连接失败"

            # 保存真实客户端实例
            manager_ble.connected_devices[address] = client

            logger.info(f"设备 {address} 连接成功")

            return True, f"设备 {address} 连接成功"

        except Exception as e:
            logger.exception(f"连接设备 {address} 失败")

            # 连接失败时清理可能残留的客户端
            manager_ble.connected_devices.pop(address, None)

            return False, str(e)

    async def disconnect_device(self, address: str):
        """
        断开 BLE 设备

        :param address: BLE 设备地址
        :return: (是否成功, 消息)
        """
        try:
            # 获取之前保存的客户端实例
            client = manager_ble.connected_devices.get(address)

            if client is None:
                return False, f"设备 {address} 不存在连接记录"

            # 执行断开
            if client.is_connected:
                await client.disconnect()

            # 确认断开
            if client.is_connected:
                return False, f"设备 {address} 断开失败"

            # 删除连接记录
            manager_ble.connected_devices.pop(address, None)

            logger.info(f"设备 {address} 已断开连接")

            return True, f"设备 {address} 已断开连接"

        except Exception as e:
            logger.exception(f"断开设备 {address} 失败")
            return False, str(e)

    async def read_data(self, address: str, uuid: str, data: bytes):
        try:
            client = BleakClient(address)
            data = await client.read_gatt_char(uuid)
            print("读取的数据：", data)
            print("十六进制：", data.hex())
        except Exception as e:
            logger.exception(f"读取设备 {address} 数据失败")
            return False, str(e)

    async def write_data(self, address: str, uuid: str, data: bytes, response: bool = False):
        """
        写入数据到 BLE 设备
        :param address: 设备地址
        :param uuid: 特征UUID
        :param data: 写入数据
        :param response: 是否等待响应(response=True 表示使用带 GATT 写响应的方式，具体是否支持取决于设备特征值的属性)
        :return: 是否成功
        """
        try:
            client = BleakClient(address)
            await client.write_gatt_char(uuid, data, response)
            print("写入的数据：", data)
            print("十六进制：", data.hex())
        except Exception as e:
            logger.exception(f"写入设备 {address} 数据失败")
            return False, str(e)

    # Notify：数据通知（实时接收）
    async def notify_data(self, address: str, uuid: str):
        """
        数据通知（实时接收）
        :param address: 设备地址
        :param uuid: 特征UUID
        :return: 是否成功
        """
        try:
            client = BleakClient(address)
            await client.start_notify(uuid, self.notification_handler)
            await asyncio.sleep(30)
            await client.stop_notify(uuid)
        except Exception as e:
            logger.exception(f"设备 {address} 数据通知失败")
            return False, str(e)

    def notification_handler(sender, data):
        print("收到设备数据：", data.hex())


# 全局实例
connect_ble = ConnectBle()
