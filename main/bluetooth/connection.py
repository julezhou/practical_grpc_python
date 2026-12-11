# =====================================================================
# 单设备 BLE 连接
# ---------------------------------------------------------------------
# 职责：
#   1. 连接 / 断开 / 意外断开检测 / 自动重连（指数退避）
#   2. GATT 特征值读 / 写
#   3. 通知订阅 / 取消订阅；重连成功后自动恢复订阅
#
# 说明：
#   - 每个实例对应一个 BLE 设备（按地址）
#   - 通过 manager.events 发布连接类领域事件
#   - 不感知 MQTT / protobuf
# =====================================================================

from __future__ import annotations

import asyncio
import inspect
import logging
from datetime import datetime
from typing import Any, Callable, Optional

from bleak import BleakClient
from bleak.backends.device import BLEDevice

from main.bluetooth.events import BluetoothEvent
from main.bluetooth.exceptions import (
    BluetoothNotConnectedException,
    BluetoothOperationException,
)
from main.bluetooth.models import ConnectionStatus, utc_now

logger = logging.getLogger(__name__)

# 通知回调：sender（特征标识）+ data（字节）
NotifyCallback = Callable[[Any, bytes], Any]


class BluetoothConnection:
    """单个 BLE 设备的连接生命周期管理"""

    def __init__(self, device: BLEDevice, manager: Any) -> None:
        # 所属管理器（用于发布事件、重新解析设备、配置）
        self.manager = manager

        # ---------- 设备标识 ----------
        self.device = device
        self.address = device.address
        self.device_id = device.address
        self.name = device.name or ""

        # ---------- 连接客户端 ----------
        self.client: Optional[BleakClient] = None
        self.state = "DISCONNECTED"

        # ---------- 自动重连 ----------
        self.auto_reconnect = True
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 10
        self.reconnect_interval = 5
        self.max_reconnect_interval = 60
        # 人为断开标志：为 True 时不触发自动重连
        self.manual_disconnect = False
        self.reconnect_task: Optional[asyncio.Task] = None

        # ---------- 并发控制 ----------
        # 串行化 GATT 操作，避免读写冲突
        self.operation_lock = asyncio.Lock()

        # ---------- 通知订阅 ----------
        # key = characteristic_uuid（大写），value = {"service_uuid", "callback"}
        self.notify_callbacks: dict[str, dict[str, Any]] = {}

        # ---------- 连接代次 ----------
        # 防止旧连接的 disconnected_callback 影响新连接
        self._generation = 0

        # 连接成功时间
        self.connected_at: Optional[datetime] = None
        self.last_error: Optional[str] = None

    # ==================================================================
    # 状态
    # ==================================================================

    @property
    def is_connected(self) -> bool:
        """设备当前是否处于已连接状态"""
        return self.client is not None and self.client.is_connected

    def get_status(self) -> ConnectionStatus:
        """生成连接状态快照"""
        return ConnectionStatus(
            device_id=self.device_id,
            address=self.address,
            name=self.name,
            connected=self.is_connected,
            state=self.state,
            reconnect_attempts=self.reconnect_attempts,
            last_error=self.last_error,
        )

    def has_notify(self, characteristic_uuid: str) -> bool:
        """查询特征是否已订阅通知"""
        return characteristic_uuid.upper() in self.notify_callbacks

    # ==================================================================
    # 连接
    # ==================================================================

    async def connect(self, timeout: Optional[float] = None) -> bool:
        """
        建立 BLE 连接；成功返回 True，失败抛异常。

        :param timeout: 本次连接超时（秒）；None 使用管理器配置默认值
        """
        self.manual_disconnect = False
        connect_timeout = (
            float(timeout) if timeout else float(self.manager.config.bluetooth_connect_timeout)
        )

        async with self.operation_lock:
            if self.is_connected:
                return True

            await self._set_state("CONNECTING")

            try:
                self._generation += 1
                generation = self._generation

                client = BleakClient(
                    self.device,
                    disconnected_callback=lambda c: self._on_disconnect(c, generation),
                    timeout=connect_timeout,
                )
                self.client = client
                await client.connect()

                if not client.is_connected:
                    raise ConnectionError("设备连接后状态异常")

                self.reconnect_attempts = 0
                self.last_error = None
                self.connected_at = utc_now()

                await self._set_state(
                    "CONNECTED",
                    event="device_connected",
                    message="蓝牙设备连接成功",
                )
                return True

            except Exception as exc:
                self.client = None
                self.last_error = str(exc)
                await self._set_state("DISCONNECTED", message=str(exc))
                logger.exception("设备连接失败: %s", self.address)
                raise

    # ==================================================================
    # 断开
    # ==================================================================

    async def disconnect(self, reason: str = "主动断开蓝牙设备") -> None:
        """
        主动断开连接（会取消自动重连）。

        :param reason: 断开原因，写入 device_disconnected 事件
        """
        self.manual_disconnect = True

        # 取消进行中的重连任务
        if self.reconnect_task is not None:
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

            if client is not None and client.is_connected:
                try:
                    await client.disconnect()
                except Exception:
                    logger.exception("断开设备时出错: %s", self.address)

            self.client = None
            self.connected_at = None

            await self._set_state(
                "DISCONNECTED",
                event="device_disconnected",
                message=reason,
            )

    # ==================================================================
    # 意外断开与自动重连
    # ==================================================================

    def _on_disconnect(self, client: BleakClient, generation: int) -> None:
        """bleak disconnected_callback（可能来自事件循环线程）"""
        if generation != self._generation or client is not self.client:
            return

        self.client = None
        self.state = "DISCONNECTED"
        self.connected_at = None

        if self.manual_disconnect:
            return

        # 意外断开：在事件循环中处理事件与重连
        asyncio.create_task(self._handle_unexpected_disconnect())

    async def _handle_unexpected_disconnect(self) -> None:
        """意外断开：发布事件并按策略启动自动重连"""
        await self.manager.events.publish_async(
            BluetoothEvent(
                event="device_disconnected",
                address=self.address,
                data=self.get_status().to_dict(),
                message="设备意外断开",
                timestamp=utc_now(),
            )
        )

        if self.auto_reconnect and not self.manual_disconnect:
            self._start_reconnect()

    def _start_reconnect(self) -> None:
        """启动重连任务（若已有则忽略）"""
        if self.reconnect_task is not None and not self.reconnect_task.done():
            return
        self.reconnect_task = asyncio.create_task(self._reconnect())

    async def _reconnect(self) -> None:
        """指数退避自动重连"""
        await self._set_state(
            "RECONNECTING",
            event="reconnect_started",
            message="开始自动重连",
        )

        try:
            while (
                not self.manual_disconnect
                and self.reconnect_attempts < self.max_reconnect_attempts
            ):
                self.reconnect_attempts += 1

                # 指数退避：interval * 2^(n-1)，封顶 max_reconnect_interval
                interval = min(
                    self.reconnect_interval * (2 ** (self.reconnect_attempts - 1)),
                    self.max_reconnect_interval,
                )
                await asyncio.sleep(interval)

                if self.manual_disconnect:
                    return

                try:
                    # 重新解析设备（旧 BLEDevice 可能失效）
                    device = await self.manager.resolve_device(self.address)
                    self.device = device

                    await self.connect()

                    if self.is_connected:
                        await self._restore_notifications()
                        await self._set_state(
                            "CONNECTED",
                            event="reconnect_succeeded",
                            message="自动重连成功",
                        )
                        return

                except asyncio.CancelledError:
                    raise

                except Exception as exc:
                    self.last_error = str(exc)
                    logger.warning(
                        "设备 %s 第 %s 次重连失败: %s",
                        self.address,
                        self.reconnect_attempts,
                        exc,
                    )

            if not self.manual_disconnect:
                await self._set_state(
                    "DISCONNECTED",
                    event="reconnect_exhausted",
                    message="自动重连次数已耗尽",
                )
        finally:
            self.reconnect_task = None

    async def _restore_notifications(self) -> None:
        """重连成功后恢复之前订阅的通知特征"""
        if not self.is_connected:
            return

        for char_uuid, entry in list(self.notify_callbacks.items()):
            try:
                await self.client.start_notify(char_uuid, entry["callback"])
            except Exception:
                logger.exception("恢复通知订阅失败: %s", char_uuid)

    # ==================================================================
    # GATT：写
    # ==================================================================

    async def write(
        self,
        characteristic_uuid: str,
        data: bytes,
        with_response: bool = True,
        service_uuid: str = "",
    ) -> int:
        """
        写入特征值。

        :return: 写入字节数
        :raises BluetoothNotConnectedException: 设备未连接
        :raises BluetoothOperationException: 写入失败
        """
        async with self.operation_lock:
            if not self.is_connected:
                raise BluetoothNotConnectedException(f"设备尚未连接: {self.address}")

            try:
                await self.client.write_gatt_char(
                    characteristic_uuid,
                    bytes(data),
                    response=with_response,
                )
            except Exception as exc:
                raise BluetoothOperationException(f"写入特征值失败: {exc}") from exc

        # 写入成功后发本地审计事件（proto DeviceEvent 无写入类型，仅供日志）
        await self.manager.events.publish_async(
            BluetoothEvent(
                event="data_written",
                address=self.address,
                data={
                    "device_id": self.device_id,
                    "service_uuid": service_uuid,
                    "characteristic_uuid": characteristic_uuid,
                    "hex": bytes(data).hex(),
                },
                message="数据写入成功",
                timestamp=utc_now(),
            )
        )
        return len(data)

    # ==================================================================
    # GATT：读
    # ==================================================================

    async def read(self, characteristic_uuid: str) -> bytes:
        """
        读取特征值。

        :raises BluetoothNotConnectedException: 设备未连接
        :raises BluetoothOperationException: 读取失败
        """
        async with self.operation_lock:
            if not self.is_connected:
                raise BluetoothNotConnectedException(f"设备尚未连接: {self.address}")

            try:
                data = await self.client.read_gatt_char(characteristic_uuid)
                return bytes(data)
            except Exception as exc:
                raise BluetoothOperationException(f"读取特征值失败: {exc}") from exc

    # ==================================================================
    # GATT：通知订阅
    # ==================================================================

    async def start_notify(
        self,
        characteristic_uuid: str,
        callback: NotifyCallback,
        service_uuid: str = "",
    ) -> None:
        """
        订阅特征值通知。

        :param characteristic_uuid: 特征 UUID
        :param callback: 收到通知时的回调（同步或协程）
        :param service_uuid: 所属服务 UUID（仅记录，便于事件上报）
        """
        if not self.is_connected:
            raise BluetoothNotConnectedException(f"设备尚未连接: {self.address}")

        char_key = characteristic_uuid.upper()

        def handler(sender, data) -> None:
            """bleak 通知入口：包装用户回调并保证异常不打断事件循环"""
            try:
                result = callback(sender, bytes(data))
                if inspect.isawaitable(result):
                    asyncio.create_task(result)
            except Exception:
                logger.exception("蓝牙通知回调执行失败: %s", characteristic_uuid)

        async with self.operation_lock:
            if not self.is_connected:
                raise BluetoothNotConnectedException(f"设备尚未连接: {self.address}")
            try:
                await self.client.start_notify(characteristic_uuid, handler)
            except Exception as exc:
                raise BluetoothOperationException(f"订阅通知失败: {exc}") from exc

            self.notify_callbacks[char_key] = {
                "service_uuid": service_uuid,
                "characteristic_uuid": characteristic_uuid,
                "callback": handler,
            }

    async def stop_notify(self, characteristic_uuid: str) -> None:
        """取消订阅特征值通知"""
        char_key = characteristic_uuid.upper()

        async with self.operation_lock:
            if self.is_connected:
                try:
                    await self.client.stop_notify(characteristic_uuid)
                except Exception:
                    logger.exception("取消通知订阅失败: %s", characteristic_uuid)

            self.notify_callbacks.pop(char_key, None)

    # ==================================================================
    # GATT 服务发现
    # ==================================================================

    async def get_services(self) -> list[dict[str, Any]]:
        """列出设备全部 GATT 服务与特征"""
        if not self.is_connected:
            raise BluetoothNotConnectedException(f"设备尚未连接: {self.address}")

        result: list[dict[str, Any]] = []
        for service in self.client.services:
            characteristics = [
                {
                    "uuid": char.uuid,
                    "description": char.description,
                    "properties": list(char.properties),
                }
                for char in service.characteristics
            ]
            result.append(
                {
                    "uuid": service.uuid,
                    "description": service.description,
                    "characteristics": characteristics,
                }
            )
        return result

    # ==================================================================
    # 内部工具
    # ==================================================================

    async def _set_state(
        self,
        state: str,
        event: Optional[str] = None,
        message: str = "",
    ) -> None:
        """更新连接状态，必要时发布领域事件"""
        self.state = state

        if event:
            await self.manager.events.publish_async(
                BluetoothEvent(
                    event=event,
                    address=self.address,
                    data=self.get_status().to_dict(),
                    message=message,
                    timestamp=utc_now(),
                )
            )
