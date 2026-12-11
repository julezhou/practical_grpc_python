# =====================================================================
# asyncio 事件循环运行时
# ---------------------------------------------------------------------
# bleak 的全部 API 都是协程，必须跑在同一个 asyncio 事件循环里。
# BluetoothRuntime 在独立守护线程中运行该事件循环，并提供 submit()
# 把其它线程（MQTT 回调、命令执行线程）的协程投递进来执行。
#
# 调用关系：
#   main.py 启动 → BluetoothRuntime.start()
#   agent.handlers → runtime.submit(manager.xxx(...)) → 蓝牙线程执行
# =====================================================================

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any, Coroutine, Optional

logger = logging.getLogger(__name__)


class BluetoothRuntime:
    """独立线程上的 asyncio 事件循环 + 蓝牙管理器宿主"""

    def __init__(self, manager: Optional[Any] = None) -> None:
        # 专用于蓝牙的事件循环
        self.loop = asyncio.new_event_loop()
        # 蓝牙管理器（由 main 注入，避免循环导入）
        self.manager = manager
        # 守护线程：主线程退出时自动结束
        self.thread = threading.Thread(
            target=self._run,
            name="bluetooth-event-loop",
            daemon=True,
        )
        # 事件循环就绪信号
        self._started = threading.Event()
        self._stopped = False

    # ------------------------------------------------------------------
    # 线程主体
    # ------------------------------------------------------------------

    def _run(self) -> None:
        """事件循环线程入口"""
        asyncio.set_event_loop(self.loop)
        self._started.set()

        try:
            self.loop.run_forever()
        finally:
            # 停止时取消未完成任务，避免资源泄漏
            pending = asyncio.all_tasks(self.loop)
            for task in pending:
                task.cancel()
            if pending:
                self.loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )
            self.loop.close()
            logger.info("蓝牙事件循环已关闭")

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def start(self) -> None:
        """启动事件循环线程并等待就绪"""
        if self.thread.is_alive():
            return

        self.thread.start()

        if not self._started.wait(timeout=10):
            raise TimeoutError("蓝牙事件循环启动失败")

        logger.info("蓝牙事件循环已启动")

    def stop(self) -> None:
        """关闭蓝牙管理器并停止事件循环"""
        if self._stopped:
            return

        if self.thread.is_alive():
            if self.manager is not None:
                try:
                    self.submit(self.manager.close(), timeout=60)
                except Exception:
                    logger.exception("关闭蓝牙管理器时出错")

            self._stopped = True
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(timeout=10)

            if self.thread.is_alive():
                raise TimeoutError("蓝牙事件循环停止超时")
        else:
            self._stopped = True

    # ------------------------------------------------------------------
    # 投递协程
    # ------------------------------------------------------------------

    def submit(self, coroutine: Coroutine, timeout: float = 30) -> Any:
        """
        把协程投递到蓝牙事件循环执行并等待结果。

        :param coroutine: 要执行的协程对象
        :param timeout: 最长等待秒数
        :return: 协程返回值
        """
        if self._stopped or not self.thread.is_alive():
            coroutine.close()
            raise RuntimeError("蓝牙运行时尚未启动或已经关闭")

        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        return future.result(timeout=timeout)

    def submit_soon(self, coroutine: Coroutine) -> "concurrent.futures.Future":
        """投递协程但不等待结果（用于事件通知等无需返回值的场景）"""
        if self._stopped or not self.thread.is_alive():
            coroutine.close()
            raise RuntimeError("蓝牙运行时尚未启动或已经关闭")

        return asyncio.run_coroutine_threadsafe(coroutine, self.loop)
