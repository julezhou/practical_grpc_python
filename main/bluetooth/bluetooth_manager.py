# 多设备连接池管理
import asyncio
import logging

from typing import Optional

from bleak import BleakScanner
from bleak.backends.device import BLEDevice

import main.config.app_info as app_info

from .bluetooth_connection import BluetoothConnection
from .bluetooth_event import BluetoothEvent, BluetoothEventManager
from .bluetooth_exception import (
    BluetoothDeviceNotFoundException,
    BluetoothConnectionLimitException
)

logger = logging.getLogger(__name__)


class BluetoothManager:

    def __init__(self, config=None):

        self.config = app_info.info
        # 连接数量控制
        self.max_connections = self.config.bluetooth_connect_max_count

        # 设备连接池
        self.connections: dict[str, BluetoothConnection] = {}

        # 扫描设备缓存
        self.devices: dict[str, BLEDevice] = {}

        # 事件管理器
        self.events = BluetoothEventManager()

        # 控制连接建立过程
        self._connect_lock = asyncio.Lock()

        # 控制扫描过程
        self._scan_lock = asyncio.Lock()

        self._closed = False

    # ===================================
    # 扫描设备
    # ===================================

    async def scan(self, timeout=None):

        if self._closed:
            raise RuntimeError("蓝牙管理器已经关闭")

        timeout = timeout or self.config.bluetooth_scan_timeout

        async with self._scan_lock:

            logger.info("开始扫描 BLE 设备")

            # 发布“扫描开始”事件（业务层据此置扫描中标记）
            await self.events.publish(
                BluetoothEvent(
                    event="scan_started",
                    address="",
                    message=f"开始扫描 BLE 设备，超时 {timeout} 秒"
                )
            )

            # return_adv=True：同时返回广播数据（信号强度、服务UUID、是否可连接）
            found_devices = await BleakScanner.discover(
                timeout=timeout,
                return_adv=True
            )

            result = []

            # found_devices 结构：{地址: (BLEDevice, AdvertisementData)}
            for address, (device, adv) in found_devices.items():

                self.devices[address] = device

                item = {
                    "address": address,
                    "name": device.name or adv.local_name or "",
                    "rssi": adv.rssi,
                    "service_uuids": list(adv.service_uuids or []),
                    "connectable": getattr(adv, "connectable", True),
                }

                result.append(item)

                # 发布“发现设备”事件（业务层据此登记设备列表）
                await self.events.publish(
                    BluetoothEvent(
                        event="device_discovered",
                        address=address,
                        data=item,
                        message=item["name"] or "未命名设备"
                    )
                )

            logger.info(
                "扫描结束，发现 %s 个设备",
                len(result)
            )

            # 发布“扫描完成”事件（业务层据此清除扫描中标记）
            await self.events.publish(
                BluetoothEvent(
                    event="scan_completed",
                    address="",
                    data={"count": len(result)},
                    message=f"扫描完成，共发现 {len(result)} 个设备"
                )
            )

            return result

    # ===================================
    # 解析设备
    # ===================================

    async def resolve_device(self, address: str):

        device = self.devices.get(address)

        if device is not None:
            return device

        async with self._scan_lock:

            device = self.devices.get(address)

            if device is not None:
                return device

            device = await BleakScanner.find_device_by_address(
                address,
                timeout=self.config.bluetooth_scan_timeout
            )

            if device is None:
                raise BluetoothDeviceNotFoundException(
                    f"找不到蓝牙设备: {address}"
                )

            self.devices[address] = device

            return device

    # ===================================
    # 连接指定设备
    # ===================================

    async def connect_device(self, address: str):

        if self._closed:
            raise RuntimeError("蓝牙管理器已经关闭")

        async with self._connect_lock:

            connection = self.connections.get(address)

            if connection and connection.is_connected:
                return connection.get_status()

            # 检查当前已连接数量
            active_count = sum(
                1 for item in self.connections.values()
                if item.is_connected
            )

            if (
                    active_count >= self.max_connections
                    and not (
                    connection
                    and not connection.is_connected
            )
            ):
                raise BluetoothConnectionLimitException(
                    f"最多允许连接 {self.max_connections} 个设备"
                )

            # 获取 BLEDevice
            device = await self.resolve_device(address)

            if connection is None:

                connection = BluetoothConnection(
                    device=device,
                    manager=self
                )

                connection.auto_reconnect = (
                    self.config.bluetooth_reconnect_auto
                )

                connection.max_reconnect_attempts = (
                    self.config.bluetooth_reconnect_attempt_max
                )

                connection.reconnect_interval = (
                    self.config.bluetooth_reconnect_interval
                )

                connection.max_reconnect_interval = (
                    self.config.bluetooth_reconnect_interval_max
                )

                self.connections[address] = connection

            else:

                connection.device = device

            await connection.connect()

            return connection.get_status()

    # ===================================
    # 获取连接对象
    # ===================================

    def get_device(self, address: str):

        connection = self.connections.get(address)

        if connection is None:
            raise BluetoothDeviceNotFoundException(
                f"设备尚未纳入连接管理: {address}"
            )

        return connection

    # ===================================
    # 断开指定设备
    # ===================================

    async def disconnect_device(self, address: str):

        connection = self.get_device(address)

        await connection.disconnect()

        return connection.get_status()

    # ===================================
    # 断开所有设备
    # ===================================

    async def disconnect_all(self):

        results = await asyncio.gather(
            *[
                connection.disconnect()
                for connection in self.connections.values()
            ],
            return_exceptions=True
        )

        errors = [
            str(result)
            for result in results
            if isinstance(result, Exception)
        ]

        return {
            "success": not errors,
            "errors": errors
        }

    # ===================================
    # 移除设备
    # ===================================

    async def remove_device(self, address: str):

        connection = self.connections.get(address)

        if connection is None:
            return False

        await connection.disconnect()

        self.connections.pop(address, None)
        self.devices.pop(address, None)

        return True

    # ===================================
    # 获取全部设备状态
    # ===================================

    def get_status(self):

        return {
            "total": len(self.connections),

            "connected_count": sum(
                1 for item in self.connections.values()
                if item.is_connected
            ),

            "devices": [
                item.get_status()
                for item in self.connections.values()
            ]
        }

    # ===================================
    # 数据写入
    # ===================================

    async def write(
            self,
            address: str,
            characteristic_uuid: str,
            data: bytes,
            response=True
    ):

        connection = self.get_device(address)

        await connection.write(
            characteristic_uuid,
            data,
            response
        )

    # ===================================
    # 数据读取
    # ===================================

    async def read(
            self,
            address: str,
            characteristic_uuid: str
    ):

        connection = self.get_device(address)

        return await connection.read(
            characteristic_uuid
        )

    # ===================================
    # 订阅通知
    # ===================================

    async def start_notify(
            self,
            address: str,
            characteristic_uuid: str,
            callback
    ):

        connection = self.get_device(address)

        await connection.start_notify(
            characteristic_uuid,
            callback
        )

    # ===================================
    # 取消通知
    # ===================================

    async def stop_notify(
            self,
            address: str,
            characteristic_uuid: str
    ):

        connection = self.get_device(address)

        await connection.stop_notify(
            characteristic_uuid
        )

    # ===================================
    # 获取 GATT 服务
    # ===================================

    async def get_services(self, address: str):

        connection = self.get_device(address)

        return await connection.get_services()

    # ===================================
    # 关闭管理器
    # ===================================

    async def close(self):

        self._closed = True

        result = await self.disconnect_all()

        self.connections.clear()
        self.devices.clear()

        return result

    async def reconnect_connection(self, connection):
        """重新连接指定的设备"""
        async with self._connect_lock:
            active_count = sum(
                1 for item in self.connections.values()
                if item.is_connected and item is not connection
            )

            if active_count >= self.max_connections:
                raise BluetoothConnectionLimitException(
                    "当前蓝牙连接数量已达到上限，等待空闲连接"
                )

            device = await self.resolve_device(
                connection.address
            )

            connection.device = device

            await connection.connect()
