# mqtt 连接模块
import logging

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

import main.config.app_info as app_info
import main.config.user_info as user_info

from .mqtt_subscriber import MqttSubscriber
from .mqtt_publisher import MqttPublisher

logger = logging.getLogger(__name__)


class MqttConnect:

    def __init__(self):
        # MQTT 配置信息
        self.host = app_info.info.mqtt_host
        self.port = app_info.info.mqtt_port
        self.client_id = app_info.info.mqtt_client_id
        self.username = app_info.info.mqtt_username
        self.password = app_info.info.mqtt_password
        self.keepalive = app_info.info.mqtt_keepalive

        self.user_id = user_info.user_info.user_id

        # MQTT Topic
        self.up_topic = (
            f"agent/{self.user_id}/{self.client_id}/up"
        )

        self.down_topic = (
            f"agent/{self.user_id}/{self.client_id}/down"
        )

        self.client = None
        self.mqtt_push = None
        self.mqtt_sub = None

    def connect(self):

        # 创建 MQTT 客户端
        self.client = mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION2,
            client_id=self.client_id
        )

        # 用户认证
        self.client.username_pw_set(
            self.username,
            self.password
        )

        # 注册回调
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

        # 初始化 Publisher 和 Subscriber
        self.mqtt_push = MqttPublisher(
            self.client,
            self.up_topic
        )

        self.mqtt_sub = MqttSubscriber(
            self.client,
            self.down_topic
        )

        logger.info(
            f"正在连接 MQTT Broker: {self.host}:{self.port}"
        )

        # 连接 MQTT Broker
        self.client.connect(
            host=self.host,
            port=self.port,
            keepalive=self.keepalive
        )

        # 持续监听 MQTT 消息
        self.client.loop_forever()

        return self.client

    def on_connect(
            self,
            client,
            userdata,
            flags,
            reason_code,
            properties
    ):
        """MQTT 连接成功回调"""

        if reason_code.is_failure:
            logger.error(
                f"MQTT连接失败: {reason_code}"
            )
            return

        logger.info(
            f"MQTT连接成功: {self.host}:{self.port}"
        )

        logger.info(
            f"订阅Topic: {self.down_topic}"
        )

        # Python订阅 Java -> Python 的消息
        self.mqtt_sub.subscribe()

    def on_message(self, client, userdata, msg):
        """MQTT消息接收回调"""

        logger.info(
            f"收到MQTT消息: "
            f"topic={msg.topic}, "
            f"payload={msg.payload.decode('utf-8', errors='replace')}"
        )

        # 将消息交给 Subscriber 处理
        self.mqtt_sub.on_message(msg)

    def on_disconnect(
            self,
            client,
            userdata,
            disconnect_flags,
            reason_code,
            properties
    ):
        """MQTT断开连接回调"""

        logger.warning(
            f"MQTT连接断开: {reason_code}"
        )
