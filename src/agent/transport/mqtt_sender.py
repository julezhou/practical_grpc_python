# =====================================================================
# mqtt_sender.py —— 统一的 Agent 上行消息发送入口
# ---------------------------------------------------------------------
# 职责：
#   1. 由 MqttConnect 在建立客户端时绑定 MqttPublisher；
#   2. 为协议层 / 业务层提供统一方法，把 protobuf 载荷封装进
#      AgentMessage 信封并经 MQTT 上行发送到 Java 网关。
#
# 设计说明：
#   协议层不直接持有 paho 客户端，避免各模块重复获取 publisher；
#   未绑定（离线 / 测试场景）时仅记录告警并返回 None，不中断业务。
# =====================================================================

from __future__ import annotations

import logging
from typing import Optional

from google.protobuf.message import Message as ProtobufMessage
from proto.agent_pb2 import AgentMessage

from agent.protocol.agent_message import build_base

logger = logging.getLogger(__name__)


class AgentSender:
    """Agent 上行发送器单例。"""

    def __init__(self) -> None:
        # 由 MqttConnect._build_client 绑定的发布器
        self._publisher = None

    def bind(self, publisher) -> None:
        """绑定 MQTT 发布器（MQTT 客户端建立后调用）。"""
        self._publisher = publisher

    def unbind(self) -> None:
        """解绑发布器（MQTT 停止后调用）。"""
        self._publisher = None

    @property
    def is_ready(self) -> bool:
        """上行通道是否就绪。"""
        return self._publisher is not None

    def send(self, envelope: AgentMessage) -> Optional[AgentMessage]:
        """直接发送一条完整的 AgentMessage 信封。

        Args:
            envelope: 已填好公共字段与 body 的 AgentMessage。

        Returns:
            发送成功返回该信封；通道未就绪或发送失败返回 None。
        """
        if self._publisher is None:
            logger.warning("MQTT 上行通道未就绪，丢弃消息：%s",
                           envelope.WhichOneof("body"))
            return None

        try:
            self._publisher.publish(envelope)
            return envelope
        except Exception:
            logger.exception("MQTT 上行消息发送失败")
            return None

    def send_body(
        self,
        body_name: str,
        body: ProtobufMessage,
        correlation_id: str = "",
    ) -> Optional[AgentMessage]:
        """把业务载荷封装进 AgentMessage 后发送。

        Args:
            body_name: AgentMessage.body oneof 中的字段名，
                       例如 "hello" / "heartbeat" / "command_ack" /
                       "device_event" / "scan_event" / "command_result"。
            body:      对应的 protobuf 消息对象。
            correlation_id: 关联 ID（通常是 command_id）。

        Returns:
            发送成功返回封装后的信封；否则返回 None。
        """
        envelope = build_base(correlation_id=correlation_id)
        try:
            field = getattr(envelope, body_name)
            field.CopyFrom(body)
        except (AttributeError, TypeError):
            logger.exception("无效的 AgentMessage body 字段：%s", body_name)
            return None

        return self.send(envelope)


# 模块级全局实例（协议层 / 应用层共用）
sender = AgentSender()
