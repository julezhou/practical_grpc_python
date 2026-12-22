# =====================================================================
# command_reply.py —— 命令回执（CommandAck / CommandResult）统一构造
# ---------------------------------------------------------------------
# 职责：
#   为所有命令处理器提供统一的 ACK（已接收/拒绝）与 RESULT（执行结果）
#   上行能力，保证 Java 端 AgentCommandTracker 能正确跟踪命令生命周期。
#
# 协议流程：
#   Java 下发 AgentCommand -> Python 立即回 CommandAck（ACCEPTED/REJECTED）
#   -> 执行蓝牙操作 -> 回 CommandResult（SUCCEEDED/FAILED/...）
# =====================================================================

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from google.protobuf.message import Message as ProtobufMessage
from proto.agent_pb2 import (
    CommandAck,
    CommandAckStatus,
    CommandExecutionStatus,
    CommandResult,
    ErrorCode,
    ErrorInfo,
)

from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    """返回带 UTC 时区的当前时间（可直接赋给 protobuf Timestamp）。"""
    return datetime.now(timezone.utc)


def make_error(
    message: str,
    code: int = ErrorCode.ERROR_CODE_INTERNAL_ERROR,
    retryable: bool = False,
) -> ErrorInfo:
    """构造 protobuf 错误详情。

    Args:
        message: 人类可读的错误描述。
        code:    ErrorCode 枚举值。
        retryable: 是否建议 Java 端重试。

    Returns:
        ErrorInfo 实例。
    """
    error = ErrorInfo()
    error.code = code
    error.message = message or ""
    error.retryable = retryable
    return error


def send_ack(
    command_id: str,
    status: int = CommandAckStatus.COMMAND_ACK_STATUS_ACCEPTED,
    error: Optional[ErrorInfo] = None,
) -> Optional[CommandAck]:
    """发送命令接收确认（CommandAck）。

    Args:
        command_id: 对应的命令 ID（同时作为信封 correlation_id）。
        status:     CommandAckStatus 枚举值。
        error:      拒绝时的错误详情。

    Returns:
        已发送的 CommandAck，通道不可用时返回 None。
    """
    ack = CommandAck()
    ack.command_id = command_id
    ack.status = status
    ack.received_at = _utc_now()
    if error is not None:
        ack.error.CopyFrom(error)

    sender.send_body("command_ack", ack, correlation_id=command_id)
    return ack


def send_result(
    command_id: str,
    status: int = CommandExecutionStatus.COMMAND_EXECUTION_STATUS_SUCCEEDED,
    error: Optional[ErrorInfo] = None,
    result_field: Optional[str] = None,
    result_body: Optional[ProtobufMessage] = None,
    started_at: Optional[datetime] = None,
) -> Optional[CommandResult]:
    """发送命令执行结果（CommandResult）。

    Args:
        command_id:  对应的命令 ID。
        status:      CommandExecutionStatus 枚举值。
        error:       失败时的错误详情。
        result_field: result oneof 字段名（device_operation /
                      characteristic_read / characteristic_write）。
        result_body:  与 result_field 对应的 protobuf 消息。
        started_at:   命令开始执行时间，不传则与结束时间相同。

    Returns:
        已发送的 CommandResult，通道不可用时返回 None。
    """
    finished = _utc_now()
    result = CommandResult()
    result.command_id = command_id
    result.status = status
    result.started_at = started_at or finished
    result.finished_at = finished

    if error is not None:
        result.error.CopyFrom(error)

    if result_field and result_body is not None:
        try:
            getattr(result, result_field).CopyFrom(result_body)
        except (AttributeError, TypeError):
            logger.exception("无效的 CommandResult.result 字段：%s", result_field)

    sender.send_body("command_result", result, correlation_id=command_id)
    return result
