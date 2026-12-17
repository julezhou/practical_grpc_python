# mqtt 发布模块
import logging

import paho.mqtt.client as mqtt
import main.config.app_info as app_info

logger = logging.getLogger(__name__)


class MqttPublisher:
    def __init__(self, client, topic):
        self.client = client
        self.topic = topic

    def publish(self, message):
        """
        Python -> Java
        发布消息到 agent/up
        """
        if isinstance(message, dict):
            message = json.dumps(
                message,
                ensure_ascii=False
            )

        result = self.client.publish(
            self.topic,
            message,
            qos=1
        )

        if result.rc == 0:
            logger.info(
                f"MQTT消息发布成功: {self.topic}"
            )
        else:
            logger.error(
                f"MQTT消息发布失败: {result.rc}"
            )

        return result
