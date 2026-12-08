# 事件分发
import inspect
import logging

from enum import Enum
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

logger = logging.getLogger(__name__)


@dataclass
class BluetoothEvent:
    """蓝牙事件"""
    # 事件名称
    event: str
    # 设备地址
    address: str
    # 事件数据
    data: Any = None
    # 事件消息
    message: str = ""
    # 事件时间戳
    timestamp: str = ""

    def __post_init__(self):
        """
        蓝牙事件
        """
        if not self.timestamp:
            self.timestamp = datetime.now().astimezone().isoformat()


class BluetoothEventManager:

    def __init__(self):
        """
        蓝牙事件管理器
        """
        self._listeners = []

    def subscribe(self, callback: Callable):
        """
        订阅蓝牙事件
        :param callback: 监听器回调函数
        """
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable):
        """
        取消订阅蓝牙事件
        :param callback: 监听器回调函数
        """
        if callback in self._listeners:
            self._listeners.remove(callback)

    async def publish(self, event: BluetoothEvent):
        """
        发布蓝牙事件
        :param event: 蓝牙事件
        """
        for callback in list(self._listeners):
            try:
                result = callback(event)
                if inspect.isawaitable(result):
                    await result

            except Exception:
                logger.exception("蓝牙事件监听器执行失败")


"""
| 事件 | 含义 |
| - | - |
| device_connected | 设备连接成功 |
| device_disconnected | 设备断开 |
| reconnect_started | 开始重连 |
| reconnect_succeeded | 重连成功 |
| reconnect_failed | 重连失败 |
| reconnect_exhausted | 重连次数耗尽 |
| notification | 收到设备通知 |
| data_written | 数据写入成功 |
| device_error | 设备异常 |
"""


class BluetoothEventType(Enum):
    """蓝牙事件类型常量（事件数据用上面的 BluetoothEvent 数据类，二者不再同名覆盖）"""
    DEVICE_CONNECTED = "device_connected"  # 设备连接成功
    DEVICE_DISCONNECTED = "device_disconnected"  # 设备断开
    RECONNECT_STARTED = "reconnect_started"  # 开始重连
    RECONNECT_SUCCEEDED = "reconnect_succeeded"  # 重连成功
    RECONNECT_FAILED = "reconnect_failed"  # 重连失败
    RECONNECT_EXHAUSTED = "reconnect_exhausted"  # 重连次数耗尽
    NOTIFICATION = "notification"  # 收到设备通知
    DATA_WRITTEN = "data_written"  # 数据写入成功
    DEVICE_ERROR = "device_error"  # 设备异常
