# =====================================================================
# 蓝牙领域事件
# ---------------------------------------------------------------------
# 蓝牙层通过 EventBus 发布这些事件，上层（agent.event_bridge）
# 负责转换为 agent.proto 的 ScanEvent / DeviceEvent 后发送。
#
# 事件名约定（BluetoothEvent.event）：
#   scan_started / scan_progress / scan_completed / scan_failed
#   device_discovered / device_updated
#   device_connected / device_disconnected / notification
#   data_written（仅本地审计，proto 无对应设备事件，不强制上报）
# =====================================================================

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


@dataclass
class BluetoothEvent:
    """蓝牙领域事件（蓝牙层 → 业务层 的唯一载体）"""

    # 事件名称（见模块注释表格）
    event: str
    # 相关设备地址（与扫描无关的事件传空串）
    address: str = ""
    # 关联扫描 ID（仅扫描/发现类事件有值）
    scan_id: str = ""
    # 结构化负载（dict / dataclass / 任意对象），由上层按事件类型解释
    data: Any = None
    # 人类可读描述
    message: str = ""
    # 事件发生时间
    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class BluetoothEventType(Enum):
    """事件名常量（与 BluetoothEvent.event 字段取值一致）"""

    SCAN_STARTED = "scan_started"
    SCAN_PROGRESS = "scan_progress"
    SCAN_COMPLETED = "scan_completed"
    SCAN_FAILED = "scan_failed"
    DEVICE_DISCOVERED = "device_discovered"
    DEVICE_UPDATED = "device_updated"
    DEVICE_CONNECTED = "device_connected"
    DEVICE_DISCONNECTED = "device_disconnected"
    NOTIFICATION = "notification"
    DATA_WRITTEN = "data_written"
