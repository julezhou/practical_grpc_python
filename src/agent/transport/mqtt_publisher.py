# =====================================================================
# mqtt_publisher.py —— MQTT 上行发布器
# ---------------------------------------------------------------------
# 职责：
#   将 Python Agent 的消息发布到上行主题 agent/{tenant}/{agent}/up。
#   支持 protobuf 消息（AgentMessage，项目主要契约）、bytes、str 与 dict。
# =====================================================================

from __future__ import annotations

import json
import logging

from google.protobuf.message import Message as ProtobufMessage

import agent.config.app_info as app_info

logger = logging.getLogger(__name__)


class MqttPublisher:
    """MQTT 上行发布器。"""

    def __init__(self, client, topic: str) -> None:
        # paho MQTT 客户端实例
        self.client = client
        # 上行主题：agent/{tenant_id}/{agent_id}/up
        self.topic = topic
        # 上行 QoS（默认 1，与 Java 网关订阅 QoS 对齐）
        self.qos = int(app_info.info.mqtt_qos_up)

    def _to_payload(self, message):
        """把待发送消息统一转换为 paho 接受的 bytes / str 载荷。"""
        # Protobuf 消息必须先序列化为二进制，否则 paho 会抛 TypeError
        if isinstance(message, ProtobufMessage):
            return message.SerializeToString()

        if isinstance(message, (bytes, bytearray, str)):
            return message

        if isinstance(message, dict):
            return json.dumps(message, ensure_ascii=False)

        raise TypeError(
            f"不支持的 MQTT 消息类型：{type(message).__name__}，"
            "请传入 protobuf 消息、bytes、str 或 dict"
        )

    def publish(self, message):
        """发布一条消息到上行主题。

        Args:
            message: protobuf 消息 / bytes / str / dict。

        Returns:
            paho 的 MQTTMessageInfo（含 rc / mid），失败时返回 None。
        """
        payload = self._to_payload(message)
        result = self.client.publish(self.topic, payload, qos=self.qos)

        if result.rc == 0:
            logger.info("MQTT消息发布成功: %s", self.topic)
        else:
            logger.error("MQTT消息发布失败: %s, rc=%s", self.topic, result.rc)

        return result
