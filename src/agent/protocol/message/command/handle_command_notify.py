# =====================================================================
# handle_command_notify.py —— GATT 通知订阅 / 取消命令处理
# ---------------------------------------------------------------------
# 职责：
#   1. start_notify：后台启动通知监听，收到设备数据时上报
#      DeviceEvent(notification) 到 Java 网关；
#   2. stop_notify ：取消对应监听任务（由 notify_data 的 finally 停止订阅）。
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from proto.agent_pb2 import (
    DeviceEvent,
    DeviceNotificationEvent,
    StartNotifyCommand,
    StopNotifyCommand,
)

from agent.bluetooth.connect_ble import connect_ble
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


class CommandNotifyHandler:
    """通知类命令处理器。"""

    def __init__(self) -> None:
        # 正在监听的通知任务：(device_id, characteristic_uuid) -> asyncio.Task
        self._notify_tasks: dict[tuple[str, str], asyncio.Task] = {}

    async def start_notify(self, message: StartNotifyCommand):
        """启动通知监听（后台任务，持续监听直到 stop_notify）。"""
        address = message.device_id
        char_uuid = message.characteristic_uuid
        key = (address, char_uuid)

        old_task = self._notify_tasks.get(key)
        if old_task is not None and not old_task.done():
            old_task.cancel()
            logger.info("已存在通知监听，先取消旧任务：%s", key)

        def on_notification(_sender, data: bytes) -> None:
            """设备通知回调：封装为 DeviceEvent 并上行。"""
            notification = DeviceNotificationEvent()
            notification.device_id = address
            notification.service_uuid = message.service_uuid
            notification.characteristic_uuid = char_uuid
            notification.data = bytes(data)
            notification.received_at = datetime.now(timezone.utc)

            event = DeviceEvent()
            event.notification.CopyFrom(notification)
            sender.send_body("device_event", event, correlation_id=address)

        # duration=None 表示持续监听，由 stop_notify 取消任务
        task = asyncio.create_task(
            connect_ble.notify_data(address, char_uuid, duration=None, callback=on_notification)
        )
        self._notify_tasks[key] = task
        logger.info("Starting notify... device=%s char=%s", address, char_uuid)

        # 让出一次事件循环，使订阅中的异常能被及时捕获
        await asyncio.sleep(0)
        if task.done() and not task.cancelled():
            exc = task.exception()
            if exc is not None:
                self._notify_tasks.pop(key, None)
                raise RuntimeError(str(exc)) from exc

    async def stop_notify(self, message: StopNotifyCommand):
        """停止指定特征的通知监听。"""
        key = (message.device_id, message.characteristic_uuid)
        logger.info("Stopping notify... device=%s char=%s", key[0], key[1])

        task = self._notify_tasks.pop(key, None)
        if task is not None and not task.done():
            task.cancel()
            # 等待 finally 中的 stop_notify 完成，避免残留订阅
            try:
                await task
            except asyncio.CancelledError:
                pass


handle = CommandNotifyHandler()
