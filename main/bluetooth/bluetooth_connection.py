# 单个设备的连接生命周期
import asyncio
import inspect
import logging

from typing import Callable, Optional

from bleak import BleakClient
from bleak.backends.device import BLEDevice

from .bluetooth_device import BluetoothDevice
from .bluetooth_event import BluetoothEvent

logger = logging.getLogger(__name__)


class BluetoothConnection:

    def __init__(
            self,
            device: BLEDevice,
            manager
    ):
        """
        :param device: 设备
        :param manager: 管理器
        """
        self.manager = manager

        self.device_info = BluetoothDevice(
            name=device.name,
            address=device.address
        )

        self.device = device
        self.address = device.address

        self.client: Optional[BleakClient] = None

        self.state = "DISCONNECTED"

        self.auto_reconnect = True

        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 10

        self.reconnect_interval = 3
        self.max_reconnect_interval = 30

        # 是否人为断开
        self.manual_disconnect = False

        # 自动重连任务
        self.reconnect_task = None

        # 设备操作锁
        self.operation_lock = asyncio.Lock()

        # 通知回调
        self.notify_callbacks = {}

        # 当前连接代次，防止旧连接的回调影响新连接
        self._generation = 0

    # ===================================
    # 状态
    # ===================================

    @property
    def is_connected(self):

        return (
                self.client is not None
                and self.client.is_connected
        )

    def get_status(self):

        self.device_info.connected = self.is_connected
        self.device_info.state = self.state
        self.device_info.reconnect_attempts = self.reconnect_attempts

        return self.device_info.to_dict()

    async def _set_state(
            self,
            state: str,
            event: Optional[str] = None,
            message: str = ""
    ):

        self.state = state
        self.device_info.state = state
        self.device_info.connected = self.is_connected

        if event:
            await self.manager.events.publish(
                BluetoothEvent(
                    event=event,
                    address=self.address,
                    data=self.get_status(),
                    message=message
                )
            )

    # ===================================
    # 建立连接
    # ===================================

    async def connect(self):

        self.manual_disconnect = False

        async with self.operation_lock:

            if self.is_connected:
                return True

            await self._set_state("CONNECTING")

            try:

                self._generation += 1
                generation = self._generation

                client = BleakClient(
                    self.device,
                    disconnected_callback=lambda c: self._on_disconnect(
                        c, generation
                    ),
                    timeout=self.manager.config.bluetooth_connect_timeout
                )

                self.client = client

                await client.connect()

                if not client.is_connected:
                    raise ConnectionError("设备连接后状态异常")

                self.reconnect_attempts = 0
                self.device_info.last_error = None

                await self._set_state(
                    "CONNECTED",
                    "device_connected",
                    "蓝牙设备连接成功"
                )

                return True

            except Exception as e:

                self.client = None

                self.device_info.last_error = str(e)

                await self._set_state(
                    "DISCONNECTED",
                    message=str(e)
                )

                logger.exception(
                    "设备连接失败: %s",
                    self.address
                )

                raise

    # ===================================
    # 主动断开
    # ===================================

    async def disconnect(self):

        self.manual_disconnect = True

        if self.reconnect_task:

            task = self.reconnect_task
            self.reconnect_task = None

            if task is not asyncio.current_task():
                task.cancel()

                try:
                    await task
                except asyncio.CancelledError:
                    pass

        async with self.operation_lock:

            client = self.client

            await self._set_state("DISCONNECTING")

            self._generation += 1

            if client and client.is_connected:
                await client.disconnect()

            self.client = None

            await self._set_state(
                "DISCONNECTED",
                "device_disconnected",
                "主动断开蓝牙设备"
            )

    # ===================================
    # 意外断开回调
    # ===================================

    def _on_disconnect(self, client, generation):

        if generation != self._generation:
            return

        if client is not self.client:
            return

        self.client = None

        self.state = "DISCONNECTED"
        self.device_info.connected = False

        if self.manual_disconnect:
            return

        asyncio.create_task(
            self._handle_unexpected_disconnect()
        )

    async def _handle_unexpected_disconnect(self):

        await self.manager.events.publish(
            BluetoothEvent(
                event="device_disconnected",
                address=self.address,
                data=self.get_status(),
                message="设备意外断开"
            )
        )

        if self.auto_reconnect and not self.manual_disconnect:
            self._start_reconnect()

    # ===================================
    # 自动重连
    # ===================================

    def _start_reconnect(self):

        if self.reconnect_task and not self.reconnect_task.done():
            return

        self.reconnect_task = asyncio.create_task(
            self._reconnect()
        )

    async def _reconnect(self):

        await self._set_state(
            "RECONNECTING",
            "reconnect_started",
            "开始自动重连"
        )

        try:
            while (
                    not self.manual_disconnect
                    and self.reconnect_attempts
                    < self.max_reconnect_attempts
            ):

                self.reconnect_attempts += 1

                interval = min(
                    self.reconnect_interval
                    * (2 ** (self.reconnect_attempts - 1)),
                    self.max_reconnect_interval
                )

                await asyncio.sleep(interval)

                if self.manual_disconnect:
                    return

                try:

                    # 重新查找设备，不能一直依赖旧的 BLEDevice
                    device = await self.manager.resolve_device(
                        self.address
                    )

                    self.device = device

                    await self.manager.reconnect_connection(self)

                    if self.is_connected:
                        await self._restore_notifications()

                        await self._set_state(
                            "CONNECTED",
                            "reconnect_succeeded",
                            "自动重连成功"
                        )

                        return

                except asyncio.CancelledError:
                    raise

                except Exception as e:

                    self.device_info.last_error = str(e)

                    logger.warning(
                        "设备 %s 第 %s 次重连失败: %s",
                        self.address,
                        self.reconnect_attempts,
                        e
                    )

            if not self.manual_disconnect:
                await self._set_state(
                    "DISCONNECTED",
                    "reconnect_exhausted",
                    "自动重连次数已耗尽"
                )

        finally:

            self.reconnect_task = None

    # ===================================
    # 恢复通知订阅
    # ===================================

    async def _restore_notifications(self):

        if not self.is_connected:
            return

        for uuid, callback in list(
                self.notify_callbacks.items()
        ):
            await self.client.start_notify(
                uuid,
                callback
            )

    # ===================================
    # 写入数据
    # ===================================

    async def write(
            self,
            characteristic_uuid: str,
            data: bytes,
            response: bool = True
    ):

        async with self.operation_lock:
            if not self.is_connected:
                raise ConnectionError("设备尚未连接")

            await self.client.write_gatt_char(
                characteristic_uuid,
                data,
                response=response
            )

        await self.manager.events.publish(
            BluetoothEvent(
                event="data_written",
                address=self.address,
                data={
                    "uuid": characteristic_uuid,
                    "hex": data.hex()
                },
                message="数据写入成功"
            )
        )

    # ===================================
    # 读取数据
    # ===================================

    async def read(self, characteristic_uuid: str):

        async with self.operation_lock:
            if not self.is_connected:
                raise ConnectionError("设备尚未连接")

            data = await self.client.read_gatt_char(
                characteristic_uuid
            )

            return bytes(data)

    # ===================================
    # 订阅通知
    # ===================================

    async def start_notify(
            self,
            characteristic_uuid: str,
            callback: Callable
    ):

        if not self.is_connected:
            raise ConnectionError("设备尚未连接")

        def handler(sender, data):

            try:

                result = callback(
                    sender,
                    bytes(data)
                )

                if inspect.isawaitable(result):
                    asyncio.create_task(result)

            except Exception:

                logger.exception("蓝牙通知回调执行失败")

        async with self.operation_lock:

            await self.client.start_notify(
                characteristic_uuid,
                handler
            )

            self.notify_callbacks[characteristic_uuid] = handler

    # ===================================
    # 取消通知
    # ===================================

    async def stop_notify(self, characteristic_uuid: str):

        async with self.operation_lock:
            if self.is_connected:
                await self.client.stop_notify(
                    characteristic_uuid
                )

            self.notify_callbacks.pop(
                characteristic_uuid,
                None
            )

    # ===================================
    # 获取 GATT 服务
    # ===================================

    async def get_services(self):

        if not self.is_connected:
            raise ConnectionError("设备尚未连接")

        result = []

        for service in self.client.services:

            characteristics = []

            for char in service.characteristics:
                characteristics.append({
                    "uuid": char.uuid,
                    "description": char.description,
                    "properties": char.properties
                })

            result.append({
                "uuid": service.uuid,
                "description": service.description,
                "characteristics": characteristics
            })

        self.device_info.services = result

        return result
