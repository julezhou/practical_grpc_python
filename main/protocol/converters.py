# =====================================================================
# 领域对象 ↔ agent.proto 消息 转换器
# ---------------------------------------------------------------------
# 职责：
#   1. 蓝牙层的扫描结果 / 连接状态 / 适配器信息 → proto 消息
#   2. Agent 运行指标（心跳、状态报告）→ proto 消息
#   3. 统一处理 Timestamp、bytes、枚举等字段映射
#
# 设计原则：
#   - bluetooth 层的 dict / dataclass 不依赖 proto.generated
#   - 本层是唯一知道“领域字段名 → proto 字段名”对应关系的地方
# =====================================================================

from __future__ import annotations

import platform
import sys
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from proto.generated import agent_pb2

from main.protocol.envelope import datetime_to_timestamp, now_timestamp

# =====================================================================
# 平台 / 运行状态
# =====================================================================

_PLATFORM_MAP = {
    "windows": agent_pb2.AGENT_PLATFORM_WINDOWS,
    "linux": agent_pb2.AGENT_PLATFORM_LINUX,
    "darwin": agent_pb2.AGENT_PLATFORM_MACOS,
    "android": agent_pb2.AGENT_PLATFORM_ANDROID,
}


def detect_platform() -> "agent_pb2.AgentPlatform.ValueType":
    """根据当前操作系统推断 AgentPlatform 枚举"""
    system = platform.system().lower()
    return _PLATFORM_MAP.get(system, agent_pb2.AGENT_PLATFORM_OTHER)


# =====================================================================
# 时间
# =====================================================================

def ts_now():
    """当前时间的 protobuf Timestamp"""
    return now_timestamp()


def ts(value: Optional[datetime]):
    """datetime → Timestamp；None 返回 None（proto optional 字段用）"""
    return datetime_to_timestamp(value)


# =====================================================================
# 适配器
# =====================================================================

def to_bluetooth_adapter(info: dict[str, Any]) -> agent_pb2.BluetoothAdapter:
    """
    蓝牙适配器信息 → BluetoothAdapter。

    info 约定字段：adapter_id / name / available / powered / address
    """
    return agent_pb2.BluetoothAdapter(
        adapter_id=str(info.get("adapter_id", "default")),
        name=str(info.get("name", "")),
        available=bool(info.get("available", True)),
        powered=bool(info.get("powered", True)),
        address=str(info.get("address", "")),
    )


# =====================================================================
# 蓝牙设备
# =====================================================================

def to_bluetooth_device(record: dict[str, Any]) -> agent_pb2.BluetoothDevice:
    """
    扫描 / 连接层的设备记录 → BluetoothDevice。

    record 约定字段（与 bluetooth.models.ScannedDevice 对齐）：
      device_id / address / address_type / name / rssi / tx_power
      service_uuids / manufacturer_data / service_data
      first_seen_at / last_seen_at / connecting / connected
    """
    device = agent_pb2.BluetoothDevice(
        device_id=str(record.get("device_id") or record.get("address", "")),
        address=str(record.get("address", "")),
        address_type=_address_type(record.get("address_type")),
        name=str(record.get("name") or ""),
        rssi=int(record.get("rssi") if record.get("rssi") is not None else 0),
        connecting=bool(record.get("connecting", False)),
        connected=bool(record.get("connected", False)),
    )

    # tx_power 是 optional 字段，仅在有值时设置
    if record.get("tx_power") is not None:
        device.tx_power = int(record["tx_power"])

    for uuid_value in record.get("service_uuids") or []:
        device.service_uuids.append(str(uuid_value))

    # 厂商数据：key = Bluetooth Company ID（uint32），value = bytes
    for company_id, raw in (record.get("manufacturer_data") or {}).items():
        device.manufacturer_data[int(company_id)] = bytes(raw)

    # 服务数据：key = Service UUID 字符串，value = bytes
    for service_uuid, raw in (record.get("service_data") or {}).items():
        device.service_data[str(service_uuid)] = bytes(raw)

    first_seen = record.get("first_seen_at")
    last_seen = record.get("last_seen_at")
    if first_seen is not None:
        device.first_seen_at.CopyFrom(ts(first_seen) or now_timestamp())
    if last_seen is not None:
        device.last_seen_at.CopyFrom(ts(last_seen) or now_timestamp())

    return device


def _address_type(value: Any) -> "agent_pb2.DeviceAddressType.ValueType":
    """地址类型字符串 / 枚举 → DeviceAddressType"""
    if value is None:
        return agent_pb2.DEVICE_ADDRESS_TYPE_UNSPECIFIED
    text = str(value).lower()
    if text in ("public", "1"):
        return agent_pb2.DEVICE_ADDRESS_TYPE_PUBLIC
    if text in ("random", "2"):
        return agent_pb2.DEVICE_ADDRESS_TYPE_RANDOM
    return agent_pb2.DEVICE_ADDRESS_TYPE_UNKNOWN


# =====================================================================
# 已连接设备
# =====================================================================

def to_connected_device(record: dict[str, Any]) -> agent_pb2.ConnectedDevice:
    """已连接设备摘要（用于 AgentStatusReport）"""
    connected_at = record.get("connected_at")
    if connected_at is not None:
        connected_at_msg = ts(connected_at)
    else:
        connected_at_msg = now_timestamp()

    message = agent_pb2.ConnectedDevice(
        device_id=str(record.get("device_id") or record.get("address", "")),
        address=str(record.get("address", "")),
        name=str(record.get("name") or ""),
    )
    if connected_at_msg is not None:
        message.connected_at.CopyFrom(connected_at_msg)
    return message


# =====================================================================
# 扫描事件
# =====================================================================

def build_scan_event(
    scan_id: str,
    *,
    started_at: Optional[datetime] = None,
    adapter_id: str = "default",
    discovered_count: int = 0,
    finished_at: Optional[datetime] = None,
    failed_error: Optional[agent_pb2.ErrorInfo] = None,
    kind: str = "started",
) -> agent_pb2.ScanEvent:
    """
    组装 ScanEvent。

    :param kind: started / progress / completed / failed
    """
    event = agent_pb2.ScanEvent(scan_id=scan_id)

    if kind == "started":
        started = agent_pb2.ScanStartedEvent(adapter_id=adapter_id)
        if started_at is not None:
            started.started_at.CopyFrom(ts(started_at) or now_timestamp())
        else:
            started.started_at.CopyFrom(now_timestamp())
        event.started.CopyFrom(started)

    elif kind == "progress":
        progress = agent_pb2.ScanProgressEvent(discovered_count=discovered_count)
        progress.reported_at.CopyFrom(now_timestamp())
        event.progress.CopyFrom(progress)

    elif kind == "completed":
        completed = agent_pb2.ScanCompletedEvent(discovered_count=discovered_count)
        if started_at is not None:
            completed.started_at.CopyFrom(ts(started_at) or now_timestamp())
        if finished_at is not None:
            completed.finished_at.CopyFrom(ts(finished_at) or now_timestamp())
        else:
            completed.finished_at.CopyFrom(now_timestamp())
        event.completed.CopyFrom(completed)

    elif kind == "failed":
        failed = agent_pb2.ScanFailedEvent()
        if failed_error is not None:
            failed.error.CopyFrom(failed_error)
        failed.failed_at.CopyFrom(now_timestamp())
        event.failed.CopyFrom(failed)

    else:
        raise ValueError(f"未知的 ScanEvent 类型: {kind}")

    return event


# =====================================================================
# 设备事件
# =====================================================================

def build_device_discovered(scan_id: str, record: dict[str, Any]) -> agent_pb2.DeviceEvent:
    """发现新设备"""
    event = agent_pb2.DeviceEvent(scan_id=scan_id)
    event.discovered.device.CopyFrom(to_bluetooth_device(record))
    return event


def build_device_updated(
    scan_id: str,
    record: dict[str, Any],
    changed_fields: Iterable[str],
) -> agent_pb2.DeviceEvent:
    """设备信息更新（重复发现且字段变化）"""
    event = agent_pb2.DeviceEvent(scan_id=scan_id)
    event.updated.device.CopyFrom(to_bluetooth_device(record))
    for field_name in changed_fields:
        event.updated.changed_fields.append(str(field_name))
    return event


def build_device_connected(
    scan_id: str,
    device_id: str,
    connected_at: Optional[datetime] = None,
) -> agent_pb2.DeviceEvent:
    """设备连接成功"""
    event = agent_pb2.DeviceEvent(scan_id=scan_id)
    connected = agent_pb2.DeviceConnectedEvent(device_id=device_id)
    if connected_at is not None:
        connected.connected_at.CopyFrom(ts(connected_at) or now_timestamp())
    else:
        connected.connected_at.CopyFrom(now_timestamp())
    event.connected.CopyFrom(connected)
    return event


def build_device_disconnected(
    scan_id: str,
    device_id: str,
    reason: str = "",
    disconnected_at: Optional[datetime] = None,
) -> agent_pb2.DeviceEvent:
    """设备断开"""
    event = agent_pb2.DeviceEvent(scan_id=scan_id)
    disconnected = agent_pb2.DeviceDisconnectedEvent(device_id=device_id, reason=reason)
    if disconnected_at is not None:
        disconnected.disconnected_at.CopyFrom(ts(disconnected_at) or now_timestamp())
    else:
        disconnected.disconnected_at.CopyFrom(now_timestamp())
    event.disconnected.CopyFrom(disconnected)
    return event


def build_device_notification(
    scan_id: str,
    device_id: str,
    service_uuid: str,
    characteristic_uuid: str,
    data: bytes,
) -> agent_pb2.DeviceEvent:
    """收到设备通知 / Indication"""
    event = agent_pb2.DeviceEvent(scan_id=scan_id)
    notification = agent_pb2.DeviceNotificationEvent(
        device_id=device_id,
        service_uuid=service_uuid,
        characteristic_uuid=characteristic_uuid,
        data=bytes(data),
    )
    notification.received_at.CopyFrom(now_timestamp())
    event.notification.CopyFrom(notification)
    return event


# =====================================================================
# 命令结果
# =====================================================================

def build_device_operation_result(
    command_id: str,
    status: "agent_pb2.CommandExecutionStatus.ValueType",
    device_id: str,
    connected: bool,
    message: str = "",
    error: Optional[agent_pb2.ErrorInfo] = None,
    started_at: Optional[datetime] = None,
    finished_at: Optional[datetime] = None,
) -> agent_pb2.CommandResult:
    """设备类操作结果（扫描 / 连接 / 断开 / 通知订阅）"""
    result = agent_pb2.CommandResult(command_id=command_id, status=status)
    if started_at is not None:
        result.started_at.CopyFrom(ts(started_at) or now_timestamp())
    if finished_at is not None:
        result.finished_at.CopyFrom(ts(finished_at) or now_timestamp())
    else:
        result.finished_at.CopyFrom(now_timestamp())
    if error is not None:
        result.error.CopyFrom(error)
    result.device_operation.device_id = device_id
    result.device_operation.connected = connected
    result.device_operation.message = message
    return result


def build_characteristic_read_result(
    command_id: str,
    status: "agent_pb2.CommandExecutionStatus.ValueType",
    device_id: str,
    service_uuid: str,
    characteristic_uuid: str,
    data: bytes,
    error: Optional[agent_pb2.ErrorInfo] = None,
) -> agent_pb2.CommandResult:
    """读特征值结果"""
    result = agent_pb2.CommandResult(command_id=command_id, status=status)
    result.finished_at.CopyFrom(now_timestamp())
    if error is not None:
        result.error.CopyFrom(error)
    result.characteristic_read.device_id = device_id
    result.characteristic_read.service_uuid = service_uuid
    result.characteristic_read.characteristic_uuid = characteristic_uuid
    result.characteristic_read.data = bytes(data)
    return result


def build_characteristic_write_result(
    command_id: str,
    status: "agent_pb2.CommandExecutionStatus.ValueType",
    device_id: str,
    service_uuid: str,
    characteristic_uuid: str,
    bytes_written: int,
    error: Optional[agent_pb2.ErrorInfo] = None,
) -> agent_pb2.CommandResult:
    """写特征值结果"""
    result = agent_pb2.CommandResult(command_id=command_id, status=status)
    result.finished_at.CopyFrom(now_timestamp())
    if error is not None:
        result.error.CopyFrom(error)
    result.characteristic_write.device_id = device_id
    result.characteristic_write.service_uuid = service_uuid
    result.characteristic_write.characteristic_uuid = characteristic_uuid
    result.characteristic_write.bytes_written = int(bytes_written)
    return result


# =====================================================================
# 心跳 / 状态报告
# =====================================================================

def build_heartbeat(
    run_state: "agent_pb2.AgentRunState.ValueType",
    active_scan_count: int,
    connected_device_count: int,
    memory_usage_bytes: int,
    cpu_usage_percent: float,
) -> agent_pb2.AgentHeartbeat:
    """组装心跳正文"""
    return agent_pb2.AgentHeartbeat(
        state=run_state,
        active_scan_count=active_scan_count,
        connected_device_count=connected_device_count,
        memory_usage_bytes=memory_usage_bytes,
        cpu_usage_percent=cpu_usage_percent,
    )


def build_status_report(
    run_state: "agent_pb2.AgentRunState.ValueType",
    active_scan_ids: Iterable[str],
    connected_devices: Iterable[dict[str, Any]],
    adapters: Iterable[dict[str, Any]],
    started_at: Optional[datetime] = None,
) -> agent_pb2.AgentStatusReport:
    """组装状态报告正文"""
    report = agent_pb2.AgentStatusReport(state=run_state, reported_at=now_timestamp())

    for scan_id in active_scan_ids:
        report.active_scan_ids.append(str(scan_id))

    for record in connected_devices:
        report.connected_devices.append(to_connected_device(record))

    for info in adapters:
        report.adapters.append(to_bluetooth_adapter(info))

    if started_at is not None:
        report.started_at.CopyFrom(ts(started_at) or now_timestamp())

    return report


# =====================================================================
# AgentHello
# =====================================================================

def build_agent_hello(
    agent_version: str,
    adapters: Iterable[dict[str, Any]],
    started_at: Optional[datetime] = None,
    capabilities: Optional[Iterable[str]] = None,
) -> agent_pb2.AgentHello:
    """
    组装 AgentHello：上线握手时发送给 Java 服务。

    capabilities 列出本 Agent 支持的命令能力，便于服务端做能力协商。
    """
    if capabilities is None:
        capabilities = [
            "start_scan",
            "stop_scan",
            "connect_device",
            "disconnect_device",
            "read_characteristic",
            "write_characteristic",
            "start_notify",
            "stop_notify",
            "heartbeat",
            "status_report",
        ]

    hello = agent_pb2.AgentHello(
        agent_version=agent_version,
        platform=detect_platform(),
        os_version=platform.platform(),
        architecture=platform.machine(),
        hostname=platform.node(),
        python_version=sys.version.split()[0],
    )

    for item in capabilities:
        hello.capabilities.append(str(item))

    for info in adapters:
        hello.adapters.append(to_bluetooth_adapter(info))

    if started_at is not None:
        hello.started_at.CopyFrom(ts(started_at) or now_timestamp())
    else:
        hello.started_at.CopyFrom(now_timestamp())

    return hello
