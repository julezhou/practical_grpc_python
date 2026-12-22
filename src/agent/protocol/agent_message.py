# =====================================================================
# agent_message.py —— AgentMessage 协议信封构造
# ---------------------------------------------------------------------
# 职责：
#   统一构造 Agent 上行消息的公共字段（协议版本、身份、会话代数、
#   时间戳、关联 ID），避免各业务模块重复拼装导致字段不一致。
# =====================================================================

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import agent.config.app_info as app_info
from proto.agent_pb2 import AgentMessage


def build_base(correlation_id: str = "") -> AgentMessage:
    """构造一条 AgentMessage 信封（尚未设置 body oneof）。

    Args:
        correlation_id: 关联消息 ID，例如命令 ACK / 结果对应的 command_id。
                        留空时默认为 "1"，保持与旧调用兼容。

    Returns:
        填好公共字段的 AgentMessage 实例。
    """
    envelope = AgentMessage()
    envelope.protocol_version = "2"
    envelope.message_id = str(uuid.uuid4())
    envelope.tenant_id = app_info.info.tenant_id
    envelope.agent_id = app_info.info.agent_id
    # 会话代数由 Welcome 分配：握手前为 0，握手后取全局运行状态
    envelope.session_generation = app_info.info.session_generation
    envelope.sent_at = datetime.now(timezone.utc)
    envelope.correlation_id = correlation_id or "1"
    return envelope
