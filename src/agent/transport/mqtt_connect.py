# mqtt 连接模块
import logging

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

import agent.config.app_info as app_info

from agent.transport.mqtt_subscriber import MqttSubscriber
from agent.transport.mqtt_publisher import MqttPublisher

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

        self.tenant_id = app_info.info.tenant_id

        # MQTT Topic
        self.up_topic = (
            f"agent/{self.tenant_id}/{self.client_id}/up"
        )

        self.down_topic = (
            f"agent/{self.tenant_id}/{self.client_id}/down"
        )

        self.client = None
        self.mqtt_push = None
        self.mqtt_sub = None

    def _build_client(self):
        """创建并配置 MQTT 客户端（注册回调、认证、发布/订阅器）。"""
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

    def start(self):
        """以非阻塞方式建立 MQTT 连接并启动网络循环。

        使用 loop_start() 由 paho 后台线程维护网络 IO，
        不阻塞调用方，便于与蓝牙服务编排在统一的异步生命周期中。

        Returns:
            创建好的 MQTT 客户端实例。
        """
        self._build_client()

        logger.info(
            f"正在连接 MQTT Broker: {self.host}:{self.port}"
        )

        # 连接 MQTT Broker（阻塞到 TCP 连接建立完成，随后立即返回）
        self.client.connect(
            host=self.host,
            port=self.port,
            keepalive=self.keepalive
        )

        # 启动后台网络循环线程，持续监听 MQTT 消息
        self.client.loop_start()

        return self.client

    def stop(self):
        """停止 MQTT 网络循环并断开连接，释放资源。"""
        if self.client is None:
            return

        try:
            # 断开连接（loop_stop 前断开，保证订阅状态正常清理）
            self.client.disconnect()
        except Exception:
            logger.exception("MQTT 断开连接异常")
        finally:
            # 停止后台网络循环线程
            self.client.loop_stop()
            logger.info("MQTT 网络循环已停止")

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
