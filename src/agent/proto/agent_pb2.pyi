import datetime

from google.protobuf import empty_pb2 as _empty_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AgentRunState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    AGENT_RUN_STATE_UNSPECIFIED: _ClassVar[AgentRunState]
    AGENT_RUN_STATE_STARTING: _ClassVar[AgentRunState]
    AGENT_RUN_STATE_RUNNING: _ClassVar[AgentRunState]
    AGENT_RUN_STATE_BUSY: _ClassVar[AgentRunState]
    AGENT_RUN_STATE_STOPPING: _ClassVar[AgentRunState]
    AGENT_RUN_STATE_ERROR: _ClassVar[AgentRunState]

class DeviceAddressType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DEVICE_ADDRESS_TYPE_UNSPECIFIED: _ClassVar[DeviceAddressType]
    DEVICE_ADDRESS_TYPE_PUBLIC: _ClassVar[DeviceAddressType]
    DEVICE_ADDRESS_TYPE_RANDOM: _ClassVar[DeviceAddressType]
    DEVICE_ADDRESS_TYPE_UNKNOWN: _ClassVar[DeviceAddressType]

class CommandAckStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMMAND_ACK_STATUS_UNSPECIFIED: _ClassVar[CommandAckStatus]
    COMMAND_ACK_STATUS_RECEIVED: _ClassVar[CommandAckStatus]
    COMMAND_ACK_STATUS_ACCEPTED: _ClassVar[CommandAckStatus]
    COMMAND_ACK_STATUS_REJECTED: _ClassVar[CommandAckStatus]
    COMMAND_ACK_STATUS_DUPLICATE: _ClassVar[CommandAckStatus]

class CommandExecutionStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMMAND_EXECUTION_STATUS_UNSPECIFIED: _ClassVar[CommandExecutionStatus]
    COMMAND_EXECUTION_STATUS_RUNNING: _ClassVar[CommandExecutionStatus]
    COMMAND_EXECUTION_STATUS_SUCCEEDED: _ClassVar[CommandExecutionStatus]
    COMMAND_EXECUTION_STATUS_FAILED: _ClassVar[CommandExecutionStatus]
    COMMAND_EXECUTION_STATUS_CANCELLED: _ClassVar[CommandExecutionStatus]
    COMMAND_EXECUTION_STATUS_TIMEOUT: _ClassVar[CommandExecutionStatus]

class ServerNoticeType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SERVER_NOTICE_TYPE_UNSPECIFIED: _ClassVar[ServerNoticeType]
    SERVER_NOTICE_TYPE_SESSION_REPLACED: _ClassVar[ServerNoticeType]
    SERVER_NOTICE_TYPE_FORCE_DISCONNECT: _ClassVar[ServerNoticeType]
    SERVER_NOTICE_TYPE_CONFIG_CHANGED: _ClassVar[ServerNoticeType]
    SERVER_NOTICE_TYPE_UPGRADE_REQUIRED: _ClassVar[ServerNoticeType]

class ErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ERROR_CODE_UNSPECIFIED: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_ARGUMENT: _ClassVar[ErrorCode]
    ERROR_CODE_UNAUTHENTICATED: _ClassVar[ErrorCode]
    ERROR_CODE_PERMISSION_DENIED: _ClassVar[ErrorCode]
    ERROR_CODE_AGENT_OFFLINE: _ClassVar[ErrorCode]
    ERROR_CODE_SESSION_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_COMMAND_EXPIRED: _ClassVar[ErrorCode]
    ERROR_CODE_COMMAND_DUPLICATE: _ClassVar[ErrorCode]
    ERROR_CODE_DEVICE_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_DEVICE_ALREADY_CONNECTED: _ClassVar[ErrorCode]
    ERROR_CODE_DEVICE_NOT_CONNECTED: _ClassVar[ErrorCode]
    ERROR_CODE_BLUETOOTH_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_BLUETOOTH_DISABLED: _ClassVar[ErrorCode]
    ERROR_CODE_SCAN_ALREADY_RUNNING: _ClassVar[ErrorCode]
    ERROR_CODE_SCAN_NOT_RUNNING: _ClassVar[ErrorCode]
    ERROR_CODE_CONNECTION_TIMEOUT: _ClassVar[ErrorCode]
    ERROR_CODE_GATT_OPERATION_FAILED: _ClassVar[ErrorCode]
    ERROR_CODE_UNSUPPORTED_OPERATION: _ClassVar[ErrorCode]
    ERROR_CODE_INTERNAL_ERROR: _ClassVar[ErrorCode]
    ERROR_CODE_RATE_LIMITED: _ClassVar[ErrorCode]
AGENT_RUN_STATE_UNSPECIFIED: AgentRunState
AGENT_RUN_STATE_STARTING: AgentRunState
AGENT_RUN_STATE_RUNNING: AgentRunState
AGENT_RUN_STATE_BUSY: AgentRunState
AGENT_RUN_STATE_STOPPING: AgentRunState
AGENT_RUN_STATE_ERROR: AgentRunState
DEVICE_ADDRESS_TYPE_UNSPECIFIED: DeviceAddressType
DEVICE_ADDRESS_TYPE_PUBLIC: DeviceAddressType
DEVICE_ADDRESS_TYPE_RANDOM: DeviceAddressType
DEVICE_ADDRESS_TYPE_UNKNOWN: DeviceAddressType
COMMAND_ACK_STATUS_UNSPECIFIED: CommandAckStatus
COMMAND_ACK_STATUS_RECEIVED: CommandAckStatus
COMMAND_ACK_STATUS_ACCEPTED: CommandAckStatus
COMMAND_ACK_STATUS_REJECTED: CommandAckStatus
COMMAND_ACK_STATUS_DUPLICATE: CommandAckStatus
COMMAND_EXECUTION_STATUS_UNSPECIFIED: CommandExecutionStatus
COMMAND_EXECUTION_STATUS_RUNNING: CommandExecutionStatus
COMMAND_EXECUTION_STATUS_SUCCEEDED: CommandExecutionStatus
COMMAND_EXECUTION_STATUS_FAILED: CommandExecutionStatus
COMMAND_EXECUTION_STATUS_CANCELLED: CommandExecutionStatus
COMMAND_EXECUTION_STATUS_TIMEOUT: CommandExecutionStatus
SERVER_NOTICE_TYPE_UNSPECIFIED: ServerNoticeType
SERVER_NOTICE_TYPE_SESSION_REPLACED: ServerNoticeType
SERVER_NOTICE_TYPE_FORCE_DISCONNECT: ServerNoticeType
SERVER_NOTICE_TYPE_CONFIG_CHANGED: ServerNoticeType
SERVER_NOTICE_TYPE_UPGRADE_REQUIRED: ServerNoticeType
ERROR_CODE_UNSPECIFIED: ErrorCode
ERROR_CODE_INVALID_ARGUMENT: ErrorCode
ERROR_CODE_UNAUTHENTICATED: ErrorCode
ERROR_CODE_PERMISSION_DENIED: ErrorCode
ERROR_CODE_AGENT_OFFLINE: ErrorCode
ERROR_CODE_SESSION_INVALID: ErrorCode
ERROR_CODE_COMMAND_EXPIRED: ErrorCode
ERROR_CODE_COMMAND_DUPLICATE: ErrorCode
ERROR_CODE_DEVICE_NOT_FOUND: ErrorCode
ERROR_CODE_DEVICE_ALREADY_CONNECTED: ErrorCode
ERROR_CODE_DEVICE_NOT_CONNECTED: ErrorCode
ERROR_CODE_BLUETOOTH_UNAVAILABLE: ErrorCode
ERROR_CODE_BLUETOOTH_DISABLED: ErrorCode
ERROR_CODE_SCAN_ALREADY_RUNNING: ErrorCode
ERROR_CODE_SCAN_NOT_RUNNING: ErrorCode
ERROR_CODE_CONNECTION_TIMEOUT: ErrorCode
ERROR_CODE_GATT_OPERATION_FAILED: ErrorCode
ERROR_CODE_UNSUPPORTED_OPERATION: ErrorCode
ERROR_CODE_INTERNAL_ERROR: ErrorCode
ERROR_CODE_RATE_LIMITED: ErrorCode

class AgentMessage(_message.Message):
    __slots__ = ("protocol_version", "message_id", "tenant_id", "agent_id", "session_generation", "sent_at", "correlation_id", "hello", "welcome", "heartbeat", "heartbeat_ack", "command", "command_ack", "command_result", "device_event", "scan_event", "status_report", "notice")
    PROTOCOL_VERSION_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_ID_FIELD_NUMBER: _ClassVar[int]
    TENANT_ID_FIELD_NUMBER: _ClassVar[int]
    AGENT_ID_FIELD_NUMBER: _ClassVar[int]
    SESSION_GENERATION_FIELD_NUMBER: _ClassVar[int]
    SENT_AT_FIELD_NUMBER: _ClassVar[int]
    CORRELATION_ID_FIELD_NUMBER: _ClassVar[int]
    HELLO_FIELD_NUMBER: _ClassVar[int]
    WELCOME_FIELD_NUMBER: _ClassVar[int]
    HEARTBEAT_FIELD_NUMBER: _ClassVar[int]
    HEARTBEAT_ACK_FIELD_NUMBER: _ClassVar[int]
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    COMMAND_ACK_FIELD_NUMBER: _ClassVar[int]
    COMMAND_RESULT_FIELD_NUMBER: _ClassVar[int]
    DEVICE_EVENT_FIELD_NUMBER: _ClassVar[int]
    SCAN_EVENT_FIELD_NUMBER: _ClassVar[int]
    STATUS_REPORT_FIELD_NUMBER: _ClassVar[int]
    NOTICE_FIELD_NUMBER: _ClassVar[int]
    protocol_version: str
    message_id: str
    tenant_id: str
    agent_id: str
    session_generation: int
    sent_at: _timestamp_pb2.Timestamp
    correlation_id: str
    hello: AgentHello
    welcome: AgentWelcome
    heartbeat: AgentHeartbeat
    heartbeat_ack: AgentHeartbeatAck
    command: AgentCommand
    command_ack: CommandAck
    command_result: CommandResult
    device_event: DeviceEvent
    scan_event: ScanEvent
    status_report: AgentStatusReport
    notice: ServerNotice
    def __init__(self, protocol_version: _Optional[str] = ..., message_id: _Optional[str] = ..., tenant_id: _Optional[str] = ..., agent_id: _Optional[str] = ..., session_generation: _Optional[int] = ..., sent_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., correlation_id: _Optional[str] = ..., hello: _Optional[_Union[AgentHello, _Mapping]] = ..., welcome: _Optional[_Union[AgentWelcome, _Mapping]] = ..., heartbeat: _Optional[_Union[AgentHeartbeat, _Mapping]] = ..., heartbeat_ack: _Optional[_Union[AgentHeartbeatAck, _Mapping]] = ..., command: _Optional[_Union[AgentCommand, _Mapping]] = ..., command_ack: _Optional[_Union[CommandAck, _Mapping]] = ..., command_result: _Optional[_Union[CommandResult, _Mapping]] = ..., device_event: _Optional[_Union[DeviceEvent, _Mapping]] = ..., scan_event: _Optional[_Union[ScanEvent, _Mapping]] = ..., status_report: _Optional[_Union[AgentStatusReport, _Mapping]] = ..., notice: _Optional[_Union[ServerNotice, _Mapping]] = ...) -> None: ...

class AgentHello(_message.Message):
    __slots__ = ("agent_version", "os_name", "os_version", "cpu_count", "memory_total", "hostname", "python_version", "started_at")
    AGENT_VERSION_FIELD_NUMBER: _ClassVar[int]
    OS_NAME_FIELD_NUMBER: _ClassVar[int]
    OS_VERSION_FIELD_NUMBER: _ClassVar[int]
    CPU_COUNT_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    PYTHON_VERSION_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    agent_version: str
    os_name: str
    os_version: str
    cpu_count: int
    memory_total: int
    hostname: str
    python_version: str
    started_at: _timestamp_pb2.Timestamp
    def __init__(self, agent_version: _Optional[str] = ..., os_name: _Optional[str] = ..., os_version: _Optional[str] = ..., cpu_count: _Optional[int] = ..., memory_total: _Optional[int] = ..., hostname: _Optional[str] = ..., python_version: _Optional[str] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AgentWelcome(_message.Message):
    __slots__ = ("accepted", "session_generation", "server_time", "heartbeat_interval_seconds", "message", "auto_connect_targets")
    ACCEPTED_FIELD_NUMBER: _ClassVar[int]
    SESSION_GENERATION_FIELD_NUMBER: _ClassVar[int]
    SERVER_TIME_FIELD_NUMBER: _ClassVar[int]
    HEARTBEAT_INTERVAL_SECONDS_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    AUTO_CONNECT_TARGETS_FIELD_NUMBER: _ClassVar[int]
    accepted: bool
    session_generation: int
    server_time: _timestamp_pb2.Timestamp
    heartbeat_interval_seconds: int
    message: str
    auto_connect_targets: _containers.RepeatedCompositeFieldContainer[AutoConnectTarget]
    def __init__(self, accepted: _Optional[bool] = ..., session_generation: _Optional[int] = ..., server_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., heartbeat_interval_seconds: _Optional[int] = ..., message: _Optional[str] = ..., auto_connect_targets: _Optional[_Iterable[_Union[AutoConnectTarget, _Mapping]]] = ...) -> None: ...

class AutoConnectTarget(_message.Message):
    __slots__ = ("device_mac", "service_uuid", "auto_subscribe_notifications")
    DEVICE_MAC_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    AUTO_SUBSCRIBE_NOTIFICATIONS_FIELD_NUMBER: _ClassVar[int]
    device_mac: str
    service_uuid: str
    auto_subscribe_notifications: bool
    def __init__(self, device_mac: _Optional[str] = ..., service_uuid: _Optional[str] = ..., auto_subscribe_notifications: _Optional[bool] = ...) -> None: ...

class AgentHeartbeat(_message.Message):
    __slots__ = ("state", "active_scan_count", "connected_device_count", "memory_usage_percent", "cpu_usage_percent")
    STATE_FIELD_NUMBER: _ClassVar[int]
    ACTIVE_SCAN_COUNT_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_DEVICE_COUNT_FIELD_NUMBER: _ClassVar[int]
    MEMORY_USAGE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    CPU_USAGE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    state: AgentRunState
    active_scan_count: int
    connected_device_count: int
    memory_usage_percent: float
    cpu_usage_percent: float
    def __init__(self, state: _Optional[_Union[AgentRunState, str]] = ..., active_scan_count: _Optional[int] = ..., connected_device_count: _Optional[int] = ..., memory_usage_percent: _Optional[float] = ..., cpu_usage_percent: _Optional[float] = ...) -> None: ...

class AgentHeartbeatAck(_message.Message):
    __slots__ = ("server_time", "session_valid", "message")
    SERVER_TIME_FIELD_NUMBER: _ClassVar[int]
    SESSION_VALID_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    server_time: _timestamp_pb2.Timestamp
    session_valid: bool
    message: str
    def __init__(self, server_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., session_valid: _Optional[bool] = ..., message: _Optional[str] = ...) -> None: ...

class AgentStatusReport(_message.Message):
    __slots__ = ("state", "active_scan_ids", "connected_devices", "adapters", "started_at", "reported_at")
    STATE_FIELD_NUMBER: _ClassVar[int]
    ACTIVE_SCAN_IDS_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_DEVICES_FIELD_NUMBER: _ClassVar[int]
    ADAPTERS_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    REPORTED_AT_FIELD_NUMBER: _ClassVar[int]
    state: AgentRunState
    active_scan_ids: _containers.RepeatedScalarFieldContainer[str]
    connected_devices: _containers.RepeatedCompositeFieldContainer[ConnectedDevice]
    adapters: _containers.RepeatedCompositeFieldContainer[BluetoothAdapter]
    started_at: _timestamp_pb2.Timestamp
    reported_at: _timestamp_pb2.Timestamp
    def __init__(self, state: _Optional[_Union[AgentRunState, str]] = ..., active_scan_ids: _Optional[_Iterable[str]] = ..., connected_devices: _Optional[_Iterable[_Union[ConnectedDevice, _Mapping]]] = ..., adapters: _Optional[_Iterable[_Union[BluetoothAdapter, _Mapping]]] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., reported_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class BluetoothAdapter(_message.Message):
    __slots__ = ("adapter_id", "name", "available", "powered", "address")
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    POWERED_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    adapter_id: str
    name: str
    available: bool
    powered: bool
    address: str
    def __init__(self, adapter_id: _Optional[str] = ..., name: _Optional[str] = ..., available: _Optional[bool] = ..., powered: _Optional[bool] = ..., address: _Optional[str] = ...) -> None: ...

class AgeBleDevice(_message.Message):
    __slots__ = ("device_id", "address", "address_type", "name", "rssi", "tx_power", "service_uuids", "local_name", "manufacturer_data", "service_data", "first_seen_at", "last_seen_at", "connecting", "connected")
    class ManufacturerDataEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: int
        value: bytes
        def __init__(self, key: _Optional[int] = ..., value: _Optional[bytes] = ...) -> None: ...
    class ServiceDataEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: bytes
        def __init__(self, key: _Optional[str] = ..., value: _Optional[bytes] = ...) -> None: ...
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_TYPE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    RSSI_FIELD_NUMBER: _ClassVar[int]
    TX_POWER_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUIDS_FIELD_NUMBER: _ClassVar[int]
    LOCAL_NAME_FIELD_NUMBER: _ClassVar[int]
    MANUFACTURER_DATA_FIELD_NUMBER: _ClassVar[int]
    SERVICE_DATA_FIELD_NUMBER: _ClassVar[int]
    FIRST_SEEN_AT_FIELD_NUMBER: _ClassVar[int]
    LAST_SEEN_AT_FIELD_NUMBER: _ClassVar[int]
    CONNECTING_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    address: str
    address_type: DeviceAddressType
    name: str
    rssi: int
    tx_power: int
    service_uuids: _containers.RepeatedScalarFieldContainer[str]
    local_name: str
    manufacturer_data: _containers.ScalarMap[int, bytes]
    service_data: _containers.ScalarMap[str, bytes]
    first_seen_at: _timestamp_pb2.Timestamp
    last_seen_at: _timestamp_pb2.Timestamp
    connecting: bool
    connected: bool
    def __init__(self, device_id: _Optional[str] = ..., address: _Optional[str] = ..., address_type: _Optional[_Union[DeviceAddressType, str]] = ..., name: _Optional[str] = ..., rssi: _Optional[int] = ..., tx_power: _Optional[int] = ..., service_uuids: _Optional[_Iterable[str]] = ..., local_name: _Optional[str] = ..., manufacturer_data: _Optional[_Mapping[int, bytes]] = ..., service_data: _Optional[_Mapping[str, bytes]] = ..., first_seen_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_seen_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., connecting: _Optional[bool] = ..., connected: _Optional[bool] = ...) -> None: ...

class StartScanCommand(_message.Message):
    __slots__ = ("scan_id", "duration_seconds", "service_uuids", "name_prefix", "allow_duplicates", "adapter_id", "target_mac", "auto_connect")
    SCAN_ID_FIELD_NUMBER: _ClassVar[int]
    DURATION_SECONDS_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUIDS_FIELD_NUMBER: _ClassVar[int]
    NAME_PREFIX_FIELD_NUMBER: _ClassVar[int]
    ALLOW_DUPLICATES_FIELD_NUMBER: _ClassVar[int]
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    TARGET_MAC_FIELD_NUMBER: _ClassVar[int]
    AUTO_CONNECT_FIELD_NUMBER: _ClassVar[int]
    scan_id: str
    duration_seconds: int
    service_uuids: _containers.RepeatedScalarFieldContainer[str]
    name_prefix: str
    allow_duplicates: bool
    adapter_id: str
    target_mac: str
    auto_connect: bool
    def __init__(self, scan_id: _Optional[str] = ..., duration_seconds: _Optional[int] = ..., service_uuids: _Optional[_Iterable[str]] = ..., name_prefix: _Optional[str] = ..., allow_duplicates: _Optional[bool] = ..., adapter_id: _Optional[str] = ..., target_mac: _Optional[str] = ..., auto_connect: _Optional[bool] = ...) -> None: ...

class StopScanCommand(_message.Message):
    __slots__ = ("scan_id",)
    SCAN_ID_FIELD_NUMBER: _ClassVar[int]
    scan_id: str
    def __init__(self, scan_id: _Optional[str] = ...) -> None: ...

class ConnectDeviceCommand(_message.Message):
    __slots__ = ("device_id", "timeout_ms", "auto_subscribe_notifications")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    TIMEOUT_MS_FIELD_NUMBER: _ClassVar[int]
    AUTO_SUBSCRIBE_NOTIFICATIONS_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    timeout_ms: int
    auto_subscribe_notifications: bool
    def __init__(self, device_id: _Optional[str] = ..., timeout_ms: _Optional[int] = ..., auto_subscribe_notifications: _Optional[bool] = ...) -> None: ...

class DisconnectDeviceCommand(_message.Message):
    __slots__ = ("device_id",)
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    def __init__(self, device_id: _Optional[str] = ...) -> None: ...

class ReadCharacteristicCommand(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid", "timeout_ms")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    TIMEOUT_MS_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    timeout_ms: int
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ..., timeout_ms: _Optional[int] = ...) -> None: ...

class WriteCharacteristicCommand(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid", "data", "with_response", "timeout_ms")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    WITH_RESPONSE_FIELD_NUMBER: _ClassVar[int]
    TIMEOUT_MS_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    data: bytes
    with_response: bool
    timeout_ms: int
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ..., data: _Optional[bytes] = ..., with_response: _Optional[bool] = ..., timeout_ms: _Optional[int] = ...) -> None: ...

class StartNotifyCommand(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ...) -> None: ...

class StopNotifyCommand(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ...) -> None: ...

class AgentCommand(_message.Message):
    __slots__ = ("command_id", "expires_at", "priority", "start_scan", "stop_scan", "connect_device", "disconnect_device", "read_characteristic", "write_characteristic", "start_notify", "stop_notify")
    COMMAND_ID_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    PRIORITY_FIELD_NUMBER: _ClassVar[int]
    START_SCAN_FIELD_NUMBER: _ClassVar[int]
    STOP_SCAN_FIELD_NUMBER: _ClassVar[int]
    CONNECT_DEVICE_FIELD_NUMBER: _ClassVar[int]
    DISCONNECT_DEVICE_FIELD_NUMBER: _ClassVar[int]
    READ_CHARACTERISTIC_FIELD_NUMBER: _ClassVar[int]
    WRITE_CHARACTERISTIC_FIELD_NUMBER: _ClassVar[int]
    START_NOTIFY_FIELD_NUMBER: _ClassVar[int]
    STOP_NOTIFY_FIELD_NUMBER: _ClassVar[int]
    command_id: str
    expires_at: _timestamp_pb2.Timestamp
    priority: int
    start_scan: StartScanCommand
    stop_scan: StopScanCommand
    connect_device: ConnectDeviceCommand
    disconnect_device: DisconnectDeviceCommand
    read_characteristic: ReadCharacteristicCommand
    write_characteristic: WriteCharacteristicCommand
    start_notify: StartNotifyCommand
    stop_notify: StopNotifyCommand
    def __init__(self, command_id: _Optional[str] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., priority: _Optional[int] = ..., start_scan: _Optional[_Union[StartScanCommand, _Mapping]] = ..., stop_scan: _Optional[_Union[StopScanCommand, _Mapping]] = ..., connect_device: _Optional[_Union[ConnectDeviceCommand, _Mapping]] = ..., disconnect_device: _Optional[_Union[DisconnectDeviceCommand, _Mapping]] = ..., read_characteristic: _Optional[_Union[ReadCharacteristicCommand, _Mapping]] = ..., write_characteristic: _Optional[_Union[WriteCharacteristicCommand, _Mapping]] = ..., start_notify: _Optional[_Union[StartNotifyCommand, _Mapping]] = ..., stop_notify: _Optional[_Union[StopNotifyCommand, _Mapping]] = ...) -> None: ...

class CommandAck(_message.Message):
    __slots__ = ("command_id", "status", "error", "received_at")
    COMMAND_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    RECEIVED_AT_FIELD_NUMBER: _ClassVar[int]
    command_id: str
    status: CommandAckStatus
    error: ErrorInfo
    received_at: _timestamp_pb2.Timestamp
    def __init__(self, command_id: _Optional[str] = ..., status: _Optional[_Union[CommandAckStatus, str]] = ..., error: _Optional[_Union[ErrorInfo, _Mapping]] = ..., received_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CommandResult(_message.Message):
    __slots__ = ("command_id", "status", "started_at", "finished_at", "error", "device_operation", "characteristic_read", "characteristic_write")
    COMMAND_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    DEVICE_OPERATION_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_READ_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_WRITE_FIELD_NUMBER: _ClassVar[int]
    command_id: str
    status: CommandExecutionStatus
    started_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    error: ErrorInfo
    device_operation: DeviceOperationResult
    characteristic_read: CharacteristicReadResult
    characteristic_write: CharacteristicWriteResult
    def __init__(self, command_id: _Optional[str] = ..., status: _Optional[_Union[CommandExecutionStatus, str]] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., error: _Optional[_Union[ErrorInfo, _Mapping]] = ..., device_operation: _Optional[_Union[DeviceOperationResult, _Mapping]] = ..., characteristic_read: _Optional[_Union[CharacteristicReadResult, _Mapping]] = ..., characteristic_write: _Optional[_Union[CharacteristicWriteResult, _Mapping]] = ...) -> None: ...

class DeviceOperationResult(_message.Message):
    __slots__ = ("device_id", "connected", "message")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    connected: bool
    message: str
    def __init__(self, device_id: _Optional[str] = ..., connected: _Optional[bool] = ..., message: _Optional[str] = ...) -> None: ...

class CharacteristicReadResult(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid", "data")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    data: bytes
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ..., data: _Optional[bytes] = ...) -> None: ...

class CharacteristicWriteResult(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid", "bytes_written")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    BYTES_WRITTEN_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    bytes_written: int
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ..., bytes_written: _Optional[int] = ...) -> None: ...

class ScanEvent(_message.Message):
    __slots__ = ("scan_id", "started", "progress", "completed", "failed")
    SCAN_ID_FIELD_NUMBER: _ClassVar[int]
    STARTED_FIELD_NUMBER: _ClassVar[int]
    PROGRESS_FIELD_NUMBER: _ClassVar[int]
    COMPLETED_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    scan_id: str
    started: ScanStartedEvent
    progress: ScanProgressEvent
    completed: ScanCompletedEvent
    failed: ScanFailedEvent
    def __init__(self, scan_id: _Optional[str] = ..., started: _Optional[_Union[ScanStartedEvent, _Mapping]] = ..., progress: _Optional[_Union[ScanProgressEvent, _Mapping]] = ..., completed: _Optional[_Union[ScanCompletedEvent, _Mapping]] = ..., failed: _Optional[_Union[ScanFailedEvent, _Mapping]] = ...) -> None: ...

class ScanStartedEvent(_message.Message):
    __slots__ = ("started_at", "adapter_id")
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    ADAPTER_ID_FIELD_NUMBER: _ClassVar[int]
    started_at: _timestamp_pb2.Timestamp
    adapter_id: str
    def __init__(self, started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., adapter_id: _Optional[str] = ...) -> None: ...

class ScanProgressEvent(_message.Message):
    __slots__ = ("discovered_count", "reported_at")
    DISCOVERED_COUNT_FIELD_NUMBER: _ClassVar[int]
    REPORTED_AT_FIELD_NUMBER: _ClassVar[int]
    discovered_count: int
    reported_at: _timestamp_pb2.Timestamp
    def __init__(self, discovered_count: _Optional[int] = ..., reported_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ScanCompletedEvent(_message.Message):
    __slots__ = ("discovered_count", "started_at", "finished_at")
    DISCOVERED_COUNT_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    discovered_count: int
    started_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    def __init__(self, discovered_count: _Optional[int] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ScanFailedEvent(_message.Message):
    __slots__ = ("error", "failed_at")
    ERROR_FIELD_NUMBER: _ClassVar[int]
    FAILED_AT_FIELD_NUMBER: _ClassVar[int]
    error: ErrorInfo
    failed_at: _timestamp_pb2.Timestamp
    def __init__(self, error: _Optional[_Union[ErrorInfo, _Mapping]] = ..., failed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class DeviceEvent(_message.Message):
    __slots__ = ("scan_id", "discovered", "updated", "connected", "disconnected", "notification")
    SCAN_ID_FIELD_NUMBER: _ClassVar[int]
    DISCOVERED_FIELD_NUMBER: _ClassVar[int]
    UPDATED_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_FIELD_NUMBER: _ClassVar[int]
    DISCONNECTED_FIELD_NUMBER: _ClassVar[int]
    NOTIFICATION_FIELD_NUMBER: _ClassVar[int]
    scan_id: str
    discovered: DeviceDiscoveredEvent
    updated: DeviceUpdatedEvent
    connected: DeviceConnectedEvent
    disconnected: DeviceDisconnectedEvent
    notification: DeviceNotificationEvent
    def __init__(self, scan_id: _Optional[str] = ..., discovered: _Optional[_Union[DeviceDiscoveredEvent, _Mapping]] = ..., updated: _Optional[_Union[DeviceUpdatedEvent, _Mapping]] = ..., connected: _Optional[_Union[DeviceConnectedEvent, _Mapping]] = ..., disconnected: _Optional[_Union[DeviceDisconnectedEvent, _Mapping]] = ..., notification: _Optional[_Union[DeviceNotificationEvent, _Mapping]] = ...) -> None: ...

class DeviceDiscoveredEvent(_message.Message):
    __slots__ = ("device",)
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    device: AgeBleDevice
    def __init__(self, device: _Optional[_Union[AgeBleDevice, _Mapping]] = ...) -> None: ...

class DeviceUpdatedEvent(_message.Message):
    __slots__ = ("device", "changed_fields")
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    CHANGED_FIELDS_FIELD_NUMBER: _ClassVar[int]
    device: AgeBleDevice
    changed_fields: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, device: _Optional[_Union[AgeBleDevice, _Mapping]] = ..., changed_fields: _Optional[_Iterable[str]] = ...) -> None: ...

class DeviceConnectedEvent(_message.Message):
    __slots__ = ("device_id", "connected_at")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_AT_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    connected_at: _timestamp_pb2.Timestamp
    def __init__(self, device_id: _Optional[str] = ..., connected_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class DeviceDisconnectedEvent(_message.Message):
    __slots__ = ("device_id", "disconnected_at", "reason")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    DISCONNECTED_AT_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    disconnected_at: _timestamp_pb2.Timestamp
    reason: str
    def __init__(self, device_id: _Optional[str] = ..., disconnected_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., reason: _Optional[str] = ...) -> None: ...

class DeviceNotificationEvent(_message.Message):
    __slots__ = ("device_id", "service_uuid", "characteristic_uuid", "data", "received_at")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    SERVICE_UUID_FIELD_NUMBER: _ClassVar[int]
    CHARACTERISTIC_UUID_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    RECEIVED_AT_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    service_uuid: str
    characteristic_uuid: str
    data: bytes
    received_at: _timestamp_pb2.Timestamp
    def __init__(self, device_id: _Optional[str] = ..., service_uuid: _Optional[str] = ..., characteristic_uuid: _Optional[str] = ..., data: _Optional[bytes] = ..., received_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ConnectedDevice(_message.Message):
    __slots__ = ("device_id", "address", "name", "connected_at")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_AT_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    address: str
    name: str
    connected_at: _timestamp_pb2.Timestamp
    def __init__(self, device_id: _Optional[str] = ..., address: _Optional[str] = ..., name: _Optional[str] = ..., connected_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ServerNotice(_message.Message):
    __slots__ = ("type", "message", "expires_at")
    TYPE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    type: ServerNoticeType
    message: str
    expires_at: _timestamp_pb2.Timestamp
    def __init__(self, type: _Optional[_Union[ServerNoticeType, str]] = ..., message: _Optional[str] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ErrorInfo(_message.Message):
    __slots__ = ("code", "message", "retryable", "details")
    class DetailsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    CODE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    RETRYABLE_FIELD_NUMBER: _ClassVar[int]
    DETAILS_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    message: str
    retryable: bool
    details: _containers.ScalarMap[str, str]
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ..., message: _Optional[str] = ..., retryable: _Optional[bool] = ..., details: _Optional[_Mapping[str, str]] = ...) -> None: ...
