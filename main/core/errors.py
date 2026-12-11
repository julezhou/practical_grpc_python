# =====================================================================
# 统一错误模型
# ---------------------------------------------------------------------
# 职责：
#   1. 定义 Agent 内部业务异常（带 ErrorCode）
#   2. 把任意异常转换为 agent.proto 中的 ErrorInfo 消息
#   3. 蓝牙层 / 协议层 / 业务层共用，避免各处手写错误映射
# =====================================================================

from __future__ import annotations

from typing import Any, Optional

from proto.generated import agent_pb2


class AgentError(Exception):
    """
    Agent 业务异常基类。

    携带 proto 的 ErrorCode，上层在组装 CommandAck / CommandResult / ScanFailed
    时统一通过 to_error_info() 转换为 ErrorInfo。
    """

    def __init__(
        self,
        code: "agent_pb2.ErrorCode.ValueType",
        message: str,
        retryable: bool = False,
        details: Optional[dict[str, str]] = None,
    ) -> None:
        super().__init__(message)
        # proto 错误码，对应 agent.proto 中的 ErrorCode 枚举
        self.code = code
        # 人类可读的错误描述
        self.message = message
        # 是否允许上层重试
        self.retryable = retryable
        # 扩展信息（键值对），写入 ErrorInfo.details
        self.details = details or {}

    def to_error_info(self) -> "agent_pb2.ErrorInfo":
        """转换为 proto 的 ErrorInfo 消息"""
        info = agent_pb2.ErrorInfo(
            code=self.code,
            message=self.message,
            retryable=self.retryable,
        )
        for key, value in self.details.items():
            info.details[key] = str(value)
        return info


# =====================================================================
# 常用错误构造快捷函数（保持调用侧代码简洁）
# =====================================================================

def invalid_argument(message: str, **details: str) -> AgentError:
    """参数无效"""
    return AgentError(
        agent_pb2.ERROR_CODE_INVALID_ARGUMENT, message, retryable=False, details=details
    )


def device_not_found(device_id: str) -> AgentError:
    """设备未找到（未扫描到 / 未注册）"""
    return AgentError(
        agent_pb2.ERROR_CODE_DEVICE_NOT_FOUND,
        f"设备不存在: {device_id}",
        retryable=False,
        details={"device_id": device_id},
    )


def device_not_connected(device_id: str) -> AgentError:
    """设备未连接"""
    return AgentError(
        agent_pb2.ERROR_CODE_DEVICE_NOT_CONNECTED,
        f"设备尚未连接: {device_id}",
        retryable=True,
        details={"device_id": device_id},
    )


def device_already_connected(device_id: str) -> AgentError:
    """设备已连接"""
    return AgentError(
        agent_pb2.ERROR_CODE_DEVICE_ALREADY_CONNECTED,
        f"设备已连接: {device_id}",
        retryable=False,
        details={"device_id": device_id},
    )


def command_expired(command_id: str) -> AgentError:
    """命令已过期"""
    return AgentError(
        agent_pb2.ERROR_CODE_COMMAND_EXPIRED,
        f"命令已过期: {command_id}",
        retryable=False,
        details={"command_id": command_id},
    )


def command_duplicate(command_id: str) -> AgentError:
    """命令重复"""
    return AgentError(
        agent_pb2.ERROR_CODE_COMMAND_DUPLICATE,
        f"命令重复: {command_id}",
        retryable=False,
        details={"command_id": command_id},
    )


def scan_already_running(scan_id: str = "") -> AgentError:
    """扫描已在运行"""
    return AgentError(
        agent_pb2.ERROR_CODE_SCAN_ALREADY_RUNNING,
        f"扫描正在运行: {scan_id or '(未指定)'}",
        retryable=True,
        details={"scan_id": scan_id},
    )


def scan_not_running(scan_id: str = "") -> AgentError:
    """扫描未运行"""
    return AgentError(
        agent_pb2.ERROR_CODE_SCAN_NOT_RUNNING,
        f"扫描未运行: {scan_id or '(未指定)'}",
        retryable=False,
        details={"scan_id": scan_id},
    )


def connection_timeout(device_id: str) -> AgentError:
    """连接超时"""
    return AgentError(
        agent_pb2.ERROR_CODE_CONNECTION_TIMEOUT,
        f"连接超时: {device_id}",
        retryable=True,
        details={"device_id": device_id},
    )


def gatt_failed(message: str, **details: str) -> AgentError:
    """GATT 操作失败"""
    return AgentError(
        agent_pb2.ERROR_CODE_GATT_OPERATION_FAILED, message, retryable=True, details=details
    )


def unsupported(message: str) -> AgentError:
    """不支持的操作"""
    return AgentError(agent_pb2.ERROR_CODE_UNSUPPORTED_OPERATION, message, retryable=False)


def internal_error(message: str, **details: str) -> AgentError:
    """内部错误"""
    return AgentError(
        agent_pb2.ERROR_CODE_INTERNAL_ERROR, message, retryable=True, details=details
    )


def bluetooth_unavailable(message: str = "蓝牙适配器不可用") -> AgentError:
    """蓝牙不可用"""
    return AgentError(agent_pb2.ERROR_CODE_BLUETOOTH_UNAVAILABLE, message, retryable=True)


def to_error_info(exc: Any) -> "agent_pb2.ErrorInfo":
    """
    把任意异常转换为 proto ErrorInfo。

    - AgentError：按自身 code / message / retryable 映射
    - 其它异常：统一 INTERNAL_ERROR，retryable=True（瞬时故障可重试）
    """
    if isinstance(exc, AgentError):
        return exc.to_error_info()

    return agent_pb2.ErrorInfo(
        code=agent_pb2.ERROR_CODE_INTERNAL_ERROR,
        message=str(exc) or exc.__class__.__name__,
        retryable=True,
        details={"exception_type": exc.__class__.__name__},
    )


def error_code_of(exc: Any) -> "agent_pb2.ErrorCode.ValueType":
    """提取异常对应的 ErrorCode（非 AgentError 返回 INTERNAL_ERROR）"""
    if isinstance(exc, AgentError):
        return exc.code
    return agent_pb2.ERROR_CODE_INTERNAL_ERROR
