# mqtt 订阅模块
import logging
import json

from paho.mqtt.client import MQTTMessage

from agent.protocol.handle_message import handle as handle_message

logger = logging.getLogger(__name__)


class MqttSubscriber:
    def __init__(self, client, topic):
        self.client = client
        self.topic = topic

    def subscribe(self):
        """
        订阅 Java -> Python 的消息
        """

        result, mid = self.client.subscribe(
            self.topic,
            qos=1
        )

        logger.info(
            f"[MQTT订阅请求]: topic={self.topic}, "
            f"result={result}, mid={mid}"
        )

    async def on_message(self, msg: MQTTMessage):
        """
        处理 Java 下发的消息
        """

        try:
            try:
                payload = msg.payload.decode("utf-8")
                data = json.loads(payload)

                logger.info(
                    f"[收到Java消息]: {data}"
                )
            except Exception:
                pass
            await handle_message.message(msg.payload)

        except Exception:
            logger.exception("MQTT消息处理异常")
