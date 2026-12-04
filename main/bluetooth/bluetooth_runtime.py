# asyncio 事件循环管理
import asyncio
import threading
import logging

from main.bluetooth.bluetooth_manager import BluetoothManager

logger = logging.getLogger(__name__)


class BluetoothRuntime:

    def __init__(self):

        self.loop = asyncio.new_event_loop()

        self.manager = BluetoothManager()

        self.thread = threading.Thread(
            target=self._run,
            name="bluetooth-event-loop",
            daemon=True
        )

        self._started = threading.Event()

        self._stopped = False

    def _run(self):

        asyncio.set_event_loop(self.loop)

        self._started.set()

        try:
            self.loop.run_forever()

        finally:

            pending = asyncio.all_tasks(self.loop)

            for task in pending:
                task.cancel()

            if pending:
                self.loop.run_until_complete(
                    asyncio.gather(
                        *pending,
                        return_exceptions=True
                    )
                )

            self.loop.close()

    def start(self):

        if self.thread.is_alive():
            return

        self.thread.start()

        if not self._started.wait(timeout=10):
            raise TimeoutError("蓝牙事件循环启动失败")

    def submit(self, coroutine, timeout=30):

        if self._stopped or not self.thread.is_alive():
            coroutine.close()
            raise RuntimeError("蓝牙运行时尚未启动或已经关闭")

        future = asyncio.run_coroutine_threadsafe(
            coroutine,
            self.loop
        )

        return future.result(timeout=timeout)

    def stop(self):

        if self._stopped:
            return

        if self.thread.is_alive():

            self.submit(
                self.manager.close(),
                timeout=60
            )

            self._stopped = True

            self.loop.call_soon_threadsafe(
                self.loop.stop
            )

            self.thread.join(timeout=10)

            if self.thread.is_alive():
                raise TimeoutError("蓝牙事件循环停止超时")

        else:
            self._stopped = True
