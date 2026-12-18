# =====================================================================
# Agent 运行时全局状态
# ---------------------------------------------------------------------
# 只保存“进程级、跨模块共享”的状态：
#   - Agent 身份（名称 / 版本 / 租户 / ID）
#   - 会话状态（session_generation / run_state）
#   - 配置快照（MQTT / 蓝牙 / 心跳参数）
#
# 注意：
#   蓝牙设备列表、连接列表等易变状态由 BluetoothManager 持有，
#   本模块不重复维护，避免双份数据不一致。
# =====================================================================

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import psutil

from agent.config.app_config import config


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AppState:
    """Agent 进程级共享状态（线程安全由调用方保证，关键字段用锁）"""

    # ---------- Agent 身份 ----------
    agent_name: str = config.get("app.name", "Bluetooth Agent")
    agent_version: str = config.get("app.version", "1.0.0")
    agent_debug: bool = bool(config.get("app.debug", False))
    tenant_id: str = config.get("app.tenant_id", "default-tenant")
    agent_id: str = config.get("app.agent_id", "agent-local-001")
    started_at = datetime.fromtimestamp(
        psutil.boot_time(), tz=timezone.utc
    )

    # ---------- MQTT 配置 ----------
    mqtt_host: str = config.get("mqtt.host", "127.0.0.1")
    mqtt_port: int = int(config.get("mqtt.port", 1883))
    mqtt_username: str = config.get("mqtt.username", "")
    mqtt_password: str = config.get("mqtt.password", "")
    mqtt_client_id: str = agent_id
    mqtt_keepalive: int = int(config.get("mqtt.keepalive", 60))
    mqtt_qos_up: int = int(config.get("mqtt.qos_up", 1))
    mqtt_qos_down: int = int(config.get("mqtt.qos_down", 1))
    mqtt_tls_enabled: bool = bool(config.get("mqtt.tls.enabled", False))
    mqtt_tls_ca_certs: str = config.get("mqtt.tls.ca_certs", "")
    mqtt_tls_certfile: str = config.get("mqtt.tls.certfile", "")
    mqtt_tls_keyfile: str = config.get("mqtt.tls.keyfile", "")
    mqtt_tls_insecure: bool = bool(config.get("mqtt.tls.insecure", False))
    mqtt_reconnect_enabled: bool = bool(config.get("mqtt.reconnect.enabled", True))
    mqtt_reconnect_delay: int = int(config.get("mqtt.reconnect.delay", 5))
    mqtt_reconnect_delay_max: int = int(config.get("mqtt.reconnect.delay_max", 60))

    # ---------- 心跳 / 状态上报 ----------
    heartbeat_interval_seconds: int = int(config.get("heartbeat.interval_seconds", 30))
    status_report_every: int = int(config.get("heartbeat.status_report_every", 3))

    # ---------- 蓝牙配置（由 BluetoothManager 读取） ----------
    bluetooth_scan_timeout: float = float(config.get("bluetooth.scan.timeout", 10))
    bluetooth_scan_progress_interval: float = float(
        config.get("bluetooth.scan.progress_interval", 2)
    )
    bluetooth_connect_timeout: float = float(config.get("bluetooth.connect.timeout", 15))
    bluetooth_connect_max_count: int = int(config.get("bluetooth.connect.max_count", 10))
    bluetooth_reconnect_auto: bool = bool(config.get("bluetooth.reconnect.auto", True))
    bluetooth_reconnect_interval: int = int(config.get("bluetooth.reconnect.interval", 5))
    bluetooth_reconnect_interval_max: int = int(
        config.get("bluetooth.reconnect.interval_max", 60)
    )
    bluetooth_reconnect_attempt_max: int = int(
        config.get("bluetooth.reconnect.attempt_max", 10)
    )

    # ---------- 日志配置 ----------
    log_level: Any = config.get("logging.level", "INFO")
    log_file: str = config.get("logging.file", "logs/app.log")
    log_max_bytes: int = int(config.get("logging.max_bytes", 10 * 1024 * 1024))
    log_backup_count: int = int(config.get("logging.backup_count", 5))

    # ---------- 会话 / 运行状态 ----------
    # 运行状态：STARTING / RUNNING / BUSY / STOPPING / ERROR（proto AgentRunState）
    run_state: int = 1  # AGENT_RUN_STATE_STARTING
    # 服务端分配的会话代数
    session_generation: int = 0
    # 是否已通过 Welcome 握手
    session_accepted: bool = False
    # 进程启动时间
    started_at: datetime = field(default_factory=_utc_now)

    # ---------- 动态扩展 ----------
    extra: dict[str, Any] = field(default_factory=dict)

    # ==================================================================
    # 会话
    # ==================================================================

    def update_session(self, generation: int, heartbeat_interval: Optional[int] = None) -> None:
        """收到 Welcome 后更新会话代数与心跳间隔"""
        self.session_generation = int(generation)
        self.session_accepted = True
        if heartbeat_interval is not None and heartbeat_interval > 0:
            self.heartbeat_interval_seconds = int(heartbeat_interval)

    def invalidate_session(self) -> None:
        """会话失效（心跳 ACK 要求重建 / 会话被替换）"""
        self.session_accepted = False

    def set_run_state(self, state: int) -> None:
        """更新运行状态"""
        self.run_state = state


# 全局唯一实例
info = AppState()
