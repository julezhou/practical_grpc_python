# =====================================================================
# 蓝牙领域模型
# ---------------------------------------------------------------------
# 纯数据结构，描述扫描到的设备、连接摘要、适配器信息。
# 不依赖 bleak / proto，方便单元测试与跨层传递。
# =====================================================================

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


def utc_now() -> datetime:
    """统一使用带时区的 UTC 当前时间"""
    return datetime.now(timezone.utc)


@dataclass
class ScannedDevice:
    """
    扫描发现的 BLE 设备记录。

    device_id 在 Agent 范围内唯一，当前实现直接使用 BLE 地址
    （proto 注释不建议把 MAC 当作全局 ID，但在单 Agent 内地址足够）。
    """

    # Agent 范围内设备标识（= BLE 地址）
    device_id: str
    # BLE 地址
    address: str
    # 地址类型：public / random / unknown
    address_type: str = "unknown"
    # 广播名称（可能为空）
    name: str = ""
    # 信号强度 dBm
    rssi: int = 0
    # 广播 TX Power（设备可能不提供）
    tx_power: Optional[int] = None
    # 广播中的 Service UUID 列表
    service_uuids: list[str] = field(default_factory=list)
    # 厂商数据：Company ID → bytes
    manufacturer_data: dict[int, bytes] = field(default_factory=dict)
    # Service Data：Service UUID → bytes
    service_data: dict[str, bytes] = field(default_factory=dict)
    # 首次发现时间
    first_seen_at: datetime = field(default_factory=utc_now)
    # 最近发现时间
    last_seen_at: datetime = field(default_factory=utc_now)
    # 是否正在建立连接
    connecting: bool = False
    # 是否已连接
    connected: bool = False

    def to_dict(self) -> dict[str, Any]:
        """转换为普通 dict，供协议层 converters 使用"""
        return {
            "device_id": self.device_id,
            "address": self.address,
            "address_type": self.address_type,
            "name": self.name,
            "rssi": self.rssi,
            "tx_power": self.tx_power,
            "service_uuids": list(self.service_uuids),
            "manufacturer_data": dict(self.manufacturer_data),
            "service_data": dict(self.service_data),
            "first_seen_at": self.first_seen_at,
            "last_seen_at": self.last_seen_at,
            "connecting": self.connecting,
            "connected": self.connected,
        }

    def diff_fields(self, other: "ScannedDevice") -> list[str]:
        """
        比较两个记录，返回发生变化的字段名列表。
        用于 DeviceUpdatedEvent.changed_fields。
        """
        changed: list[str] = []
        for key in ("name", "rssi", "tx_power", "address_type", "connecting", "connected"):
            if getattr(self, key) != getattr(other, key):
                changed.append(key)

        if list(self.service_uuids) != list(other.service_uuids):
            changed.append("service_uuids")
        if self.manufacturer_data != other.manufacturer_data:
            changed.append("manufacturer_data")
        if self.service_data != other.service_data:
            changed.append("service_data")

        return changed


@dataclass
class ConnectedDeviceSummary:
    """已连接设备摘要（用于状态上报）"""

    device_id: str
    address: str
    name: str
    connected_at: datetime = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "address": self.address,
            "name": self.name,
            "connected_at": self.connected_at,
        }


@dataclass
class AdapterInfo:
    """蓝牙适配器信息"""

    adapter_id: str = "default"
    name: str = "default"
    available: bool = True
    powered: bool = True
    address: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter_id": self.adapter_id,
            "name": self.name,
            "available": self.available,
            "powered": self.powered,
            "address": self.address,
        }


@dataclass
class ConnectionStatus:
    """单设备连接状态快照"""

    device_id: str
    address: str
    name: str
    connected: bool
    state: str
    reconnect_attempts: int = 0
    last_error: Optional[str] = None
    services: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "address": self.address,
            "name": self.name,
            "connected": self.connected,
            "state": self.state,
            "reconnect_attempts": self.reconnect_attempts,
            "last_error": self.last_error,
            "services": self.services,
        }
