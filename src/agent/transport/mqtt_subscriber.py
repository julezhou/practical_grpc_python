# =====================================================================
# mqtt_subscriber.py —— MQTT 下行消息订阅与协议分发
# ---------------------------------------------------------------------
# 职责：
#   1. 订阅 Java 网关下发的下行主题（QoS 1）；
#   2. 接收 paho 投递的二进制报文，转交协议层 handle_message 解析处理。
#
# 消息契约：
#   下行 payload 是 agent.proto 定义的 AgentMessage 二进制数据，
#   并非 JSON 文本，因此不做 JSON 解码，直接交给协议层 ParseFromString。
# =====================================================================

from __future__ import annotations

import logging

from paho.mqtt.client import MQTTMessage

from agent.protocol.handle_message import handle as handle_message

logger = logging.getLogger(__name__)


class MqttSubscriber:
    """MQTT 订阅器：负责主题订阅与下行消息分发。"""

    def __init__(self, client, topic: str) -> None:
        # paho MQTT 客户端实例
        self.client = client
        # 需要订阅的下行主题：agent/{tenant_id}/{agent_id}/down
        self.topic = topic

    def subscribe(self) -> None:
        """订阅 Java -> Python 的下行命令主题（QoS 1，至少送达一次）。"""
        result, mid = self.client.subscribe(self.topic, qos=1)

        logger.info(
            "[MQTT订阅请求]: topic=%s, result=%s, mid=%s",
            self.topic,
            result,
            mid,
        )

    async def on_message(self, msg: MQTTMessage) -> None:
        """处理 Java 下发的消息（运行于 asyncio 主事件循环）。

        Args:
            msg: paho 收到的 MQTT 报文，payload 为 AgentMessage 二进制。
        """
        try:
            logger.info(
                "[收到Java消息]: topic=%s, bytes=%d",
                msg.topic,
                len(msg.payload),
            )

            # 协议层负责 Protobuf 反序列化与按 body 类型分发处理
            await handle_message.message(msg.payload)
        except Exception:
            logger.exception("MQTT消息处理异常")
