# =====================================================================
# 进程内事件总线
# ---------------------------------------------------------------------
# 职责：
#   1. 作为蓝牙层与协议/传输层之间的“松耦合桥梁”
#   2. 蓝牙层只发布领域事件（BluetoothEvent），不感知 MQTT / protobuf
#   3. Agent 业务层订阅事件后，再转换为 AgentMessage 发往 Java
#
# 线程模型：
#   - 蓝牙事件循环线程、MQTT 回调线程、主线程均可能 publish
#   - 回调可能是同步函数，也可能是协程；协程会 schedule 到调用方事件循环
#   - 订阅 / 退订使用锁保护，publish 遍历的是副本，允许回调中退订
# =====================================================================

from __future__ import annotations

import asyncio
import inspect
import logging
import threading
from typing import Any, Callable

logger = logging.getLogger(__name__)

# 事件监听器：接收单个事件对象，可返回协程
Listener = Callable[[Any], Any]


class EventBus:
    """线程安全的进程内发布 / 订阅事件总线"""

    def __init__(self) -> None:
        # 监听器列表（加锁保护并发订阅 / 退订）
        self._listeners: list[Listener] = []
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # 订阅 / 退订
    # ------------------------------------------------------------------

    def subscribe(self, callback: Listener) -> None:
        """注册事件监听器；重复注册同一函数会被忽略"""
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def unsubscribe(self, callback: Listener) -> None:
        """取消事件监听器；不存在时静默忽略"""
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    # ------------------------------------------------------------------
    # 发布
    # ------------------------------------------------------------------

    def publish(self, event: Any) -> None:
        """
        同步发布事件。

        - 同步监听器：立即调用
        - 协程监听器：提交到当前线程事件循环；若当前线程无事件循环，
          则在独立线程中执行，避免 MQTT / 蓝牙线程被阻塞
        """
        with self._lock:
            listeners = list(self._listeners)

        for callback in listeners:
            try:
                result = callback(event)
                if inspect.isawaitable(result):
                    self._schedule_awaitable(result)
            except Exception:
                # 单个监听器异常不影响其它监听器
                logger.exception("事件监听器执行失败: %s", getattr(callback, "__name__", callback))

    async def publish_async(self, event: Any) -> None:
        """
        异步发布事件：协程监听器会被 await，同步监听器立即调用。
        供蓝牙 asyncio 事件循环内的业务使用。
        """
        with self._lock:
            listeners = list(self._listeners)

        for callback in listeners:
            try:
                result = callback(event)
                if inspect.isawaitable(result):
                    await result
            except Exception:
                logger.exception("事件监听器执行失败: %s", getattr(callback, "__name__", callback))

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------

    @staticmethod
    def _schedule_awaitable(awaitable) -> None:
        """把协程安全地调度到合适的位置执行"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is not None and loop.is_running():
            # 当前线程有运行中的事件循环：创建任务
            loop.create_task(awaitable)
        else:
            # 无事件循环（例如 paho 回调线程）：用一次性线程跑完
            def _runner() -> None:
                try:
                    asyncio.run(awaitable)
                except Exception:
                    logger.exception("事件协程执行失败")

            threading.Thread(target=_runner, name="event-bus-task", daemon=True).start()


# 全局事件总线单例：bluetooth 层与 agent 层通过它解耦
bus = EventBus()
