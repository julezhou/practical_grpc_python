# =====================================================================
# 心跳与状态上报调度
# ---------------------------------------------------------------------
# 职责：
#   1. 按固定间隔发送 AgentHeartbeat
#   2. 每 N 次心跳附带一次 AgentStatusReport（完整状态）
#   3. 采集进程内存 / CPU 指标（psutil 可选，缺失时降级）
#
# 线程模型：
#   使用 threading.Timer 链式调度，不阻塞 MQTT / 蓝牙线程。
#   指标采集读取 BluetoothManager 的只读接口，线程安全。
# =====================================================================

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Optional

from proto.generated import agent_pb2

from main.protocol import converters
from main.protocol.envelope import EnvelopeBuilder

logger = logging.getLogger(__name__)

# AgentRunState 数值常量（与 proto 枚举一致，避免反复查表）
_RUN_STATE_RUNNING = agent_pb2.AGENT_RUN_STATE_RUNNING
_RUN_STATE_BUSY = agent_pb2.AGENT_RUN_STATE_BUSY
_RUN_STATE_STOPPING = agent_pb2.AGENT_RUN_STATE_STOPPING
_RUN_STATE_ERROR = agent_pb2.AGENT_RUN_STATE_ERROR


def collect_process_metrics() -> tuple[int, float]:
    """
    采集当前进程内存与 CPU 使用率。

    - 优先使用 psutil
    - 未安装时返回 (0, 0.0)，不影响心跳发送
    """
    try:
        import psutil

        process = psutil.Process()
        memory = int(process.memory_info().rss)
        cpu = float(process.cpu_percent(interval=0.0))
        return memory, cpu
    except Exception:
        return 0, 0.0


class HeartbeatScheduler:
    """心跳 / 状态上报定时器"""

    def __init__(
        self,
        *,
        builder: EnvelopeBuilder,
        publish_func: Callable[[bytes], bool],
        manager: Any,
        app_state: Any,
        get_run_state: Optional[Callable[[], int]] = None,
    ) -> None:
        """
        :param builder: AgentMessage 构建器
        :param publish_func: 上行发布函数
        :param manager: BluetoothManager（读取扫描 / 连接状态）
        :param app_state: app_info.info（会话代数、心跳间隔）
        :param get_run_state: 可选，动态计算 run_state
        """
        self.builder = builder
        self.publish = publish_func
        self.manager = manager
        self.app_state = app_state
        self.get_run_state = get_run_state

        self._timer: Optional[threading.Timer] = None
        self._stopped = False
        self._heartbeat_count = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def start(self) -> None:
        """启动心跳调度（立即发一次，再按间隔循环）"""
        self._stopped = False
        self._schedule(delay=0.0)

    def stop(self) -> None:
        """停止心跳调度"""
        self._stopped = True
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def update_interval(self, seconds: int) -> None:
        """服务端下发新心跳间隔后，下一轮生效"""
        if seconds > 0:
            self.app_state.heartbeat_interval_seconds = int(seconds)

    # ------------------------------------------------------------------
    # 调度
    # ------------------------------------------------------------------

    def _schedule(self, delay: float) -> None:
        """安排下一次心跳"""
        if self._stopped:
            return

        interval = float(self.app_state.heartbeat_interval_seconds or 30)
        timer = threading.Timer(delay if delay > 0 else interval, self._tick)
        timer.daemon = True

        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = timer
        timer.start()

    def _tick(self) -> None:
        """定时器触发：发送心跳（必要时附带状态报告），再排下一轮"""
        if self._stopped:
            return

        try:
            self._send_heartbeat()
            self._heartbeat_count += 1

            every = max(1, int(self.app_state.status_report_every or 1))
            if self._heartbeat_count % every == 0:
                self._send_status_report()
        except Exception:
            logger.exception("心跳发送失败")
        finally:
            self._schedule(delay=0.0)

    # ------------------------------------------------------------------
    # 消息组装
    # ------------------------------------------------------------------

    def _current_run_state(self) -> int:
        """计算当前运行状态"""
        if self.get_run_state is not None:
            return int(self.get_run_state())
        return int(self.app_state.run_state)

    def _send_heartbeat(self) -> None:
        """发送 AgentHeartbeat"""
        state = self._current_run_state()
        active_scans = self.manager.get_active_scan_ids()
        connected = self.manager.list_connected()
        memory, cpu = collect_process_metrics()

        heartbeat = converters.build_heartbeat(
            run_state=state,
            active_scan_count=len(active_scans),
            connected_device_count=len(connected),
            memory_usage_bytes=memory,
            cpu_usage_percent=cpu,
        )
        payload = self.builder.build_heartbeat(heartbeat).SerializeToString()
        self.publish(payload)
        logger.debug(
            "心跳已发送 state=%s scans=%s connected=%s",
            state,
            len(active_scans),
            len(connected),
        )

    def _send_status_report(self) -> None:
        """发送 AgentStatusReport（完整状态）"""
        state = self._current_run_state()
        report = converters.build_status_report(
            run_state=state,
            active_scan_ids=self.manager.get_active_scan_ids(),
            connected_devices=self.manager.list_connected(),
            adapters=self.manager.get_adapters(),
            started_at=self.app_state.started_at,
        )
        payload = self.builder.build_status_report(report).SerializeToString()
        self.publish(payload)
        logger.info("状态报告已发送 state=%s", state)
