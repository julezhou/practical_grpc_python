# 蓝牙连接管理模块
import bleak
import logging

from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from proto.generated import agent_pb2
from .manager_ble import manager_ble

logger = logging.getLogger(__name__)


class ConnectBle:
    def __init__(self):
        self.client = None

    async def connect_device(self, address: str):
        """
        连接到 BLE 设备
        :param address: 设备地址
        :return: 连接结果
        """
        try:
            device_info = manager_ble.devices[address]
            client = BleakClient(address)
            await client.connect()
            if client.is_connected:
                manager_ble.connected_devices[address] = device_info
        except Exception as e:
            logger.error(f"无法连接到 {device.name}: {e}")

    async def disconnect_device(self, address: str):
        """
        断开 BLE 设备
        :param address: 设备地址
        :return: 断开结果
        """
        try:
            client = manager_ble.connected_devices[address]
            if client is not None:
                client = BleakClient(address)
                await client.disconnect()
            del manager_ble.connected_devices[address]
        except Exception as e:
            logger.error(f"无法从 {address} 断开连接: {e}")
