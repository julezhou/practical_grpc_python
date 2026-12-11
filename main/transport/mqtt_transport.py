# =====================================================================
# MQTT 传输封装
# ---------------------------------------------------------------------
# 职责：
#   1. 管理与 Broker 的连接（含 TLS、自动重连）
#   2. 订阅下行主题，把 payload（AgentMessage 二进制）交给业务回调
#   3. 发布上行 AgentMessage 二进制
#
# 依赖：
#   paho-mqtt（同时兼容 1.x 与 2.x 回调 API）
#
# 线程模型：
#   paho 的 network loop 跑在独立线程；publish 线程安全，
#   业务侧可在任意线程调用 publish_message()。
# =====================================================================

from __future__ import annotations

import logging
import ssl
import threading
from pathlib import Path
from typing import Callable, Optional

import paho.mqtt.client as mqtt

from main.transport import topics as topic_builder

logger = logging.getLogger(__name__)

# 下行消息回调：参数为 MQTT 主题字符串 + AgentMessage 二进制
DownlinkHandler = Callable[[str, bytes], None]
# 连接状态回调：参数为是否已连接
ConnectionHandler = Callable[[bool], None]


class MqttTransport:
    """MQTT 传输层：只搬运字节，不理解 protobuf 语义"""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        tenant_id: str,
        agent_id: str,
        username: str = "",
        password: str = "",
        client_id: str = "",
        keepalive: int = 60,
        qos_up: int = 1,
        qos_down: int = 1,
        tls_enabled: bool = False,
        tls_ca_certs: str = "",
        tls_certfile: str = "",
        tls_keyfile: str = "",
        tls_insecure: bool = False,
        reconnect_enabled: bool = True,
        reconnect_delay: int = 5,
        reconnect_delay_max: int = 60,
        project_root: Optional[Path] = None,
    ) -> None:
        # ---------- 连接参数 ----------
        self.host = host
        self.port = port
        self.tenant_id = tenant_id
        self.agent_id = agent_id
        self.username = username
        self.password = password
        self.keepalive = keepalive
        self.qos_up = qos_up
        self.qos_down = qos_down

        # ---------- TLS ----------
        self.tls_enabled = tls_enabled
        self.tls_ca_certs = tls_ca_certs
        self.tls_certfile = tls_certfile
        self.tls_keyfile = tls_keyfile
        self.tls_insecure = tls_insecure

        # ---------- 重连 ----------
        self.reconnect_enabled = reconnect_enabled
        self.reconnect_delay = reconnect_delay
        self.reconnect_delay_max = reconnect_delay_max

        # 相对路径基于项目根目录解析证书
        self.project_root = project_root or Path.cwd()

        # ---------- 主题 ----------
        self.topic_up = topic_builder.up_topic(tenant_id, agent_id)
        self.topic_down = topic_builder.down_topic(tenant_id, agent_id)

        # ---------- 回调 ----------
        self._downlink_handler: Optional[DownlinkHandler] = None
        self._connection_handler: Optional[ConnectionHandler] = None

        # ---------- 运行状态 ----------
        self._connected = threading.Event()
        self._client: Optional[mqtt.Client] = None
        self._client_id = client_id or agent_id or f"agent-{tenant_id}"

    # ==================================================================
    # 回调注册
    # ==================================================================

    def set_downlink_handler(self, handler: DownlinkHandler) -> None:
        """注册下行消息处理器（收到 AgentMessage 二进制时调用）"""
        self._downlink_handler = handler

    def set_connection_handler(self, handler: ConnectionHandler) -> None:
        """注册连接状态处理器（上线 / 掉线时调用）"""
        self._connection_handler = handler

    # ==================================================================
    # 连接生命周期
    # ==================================================================

    def connect(self, wait_timeout: float = 15.0) -> None:
        """
        建立 MQTT 连接并订阅下行主题。

        :param wait_timeout: 等待 CONNACK 的秒数，超时抛 TimeoutError
        """
        client = self._create_client()
        self._client = client

        try:
            client.connect(self.host, self.port, keepalive=self.keepalive)
        except Exception as exc:
            raise ConnectionError(f"MQTT 连接失败 {self.host}:{self.port} → {exc}") from exc

        # network loop 负责收发与自动重连
        client.loop_start()

        if not self._connected.wait(timeout=wait_timeout):
            raise TimeoutError(f"MQTT 连接超时: {self.host}:{self.port}")

        logger.info(
            "MQTT 已连接 %s:%s，上行=%s 下行=%s",
            self.host,
            self.port,
            self.topic_up,
            self.topic_down,
        )

    def disconnect(self) -> None:
        """断开 MQTT 连接并停止 network loop"""
        client = self._client
        if client is None:
            return

        try:
            client.loop_stop()
            client.disconnect()
        except Exception:
            logger.exception("MQTT 断开时发生异常")
        finally:
            self._client = None
            self._connected.clear()
            logger.info("MQTT 已断开")

    @property
    def is_connected(self) -> bool:
        """当前是否与 Broker 保持连接"""
        return self._connected.is_set()

    # ==================================================================
    # 发布
    # ==================================================================

    def publish_message(self, payload: bytes, qos: Optional[int] = None) -> bool:
        """
        发布一条上行 AgentMessage。

        :param payload: AgentMessage.SerializeToString() 结果
        :param qos: 覆盖默认上行 QoS
        :return: paho publish 是否被接受
        """
        client = self._client
        if client is None or not self._connected.is_set():
            logger.warning("MQTT 未连接，丢弃上行消息（长度=%s）", len(payload))
            return False

        use_qos = self.qos_up if qos is None else qos
        info = client.publish(self.topic_up, payload, qos=use_qos)

        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.error("MQTT 发布失败 rc=%s", info.rc)
            return False

        logger.debug("MQTT 上行已发布 topic=%s bytes=%s", self.topic_up, len(payload))
        return True

    # ==================================================================
    # 内部：构造客户端
    # ==================================================================

    def _create_client(self) -> mqtt.Client:
        """按 paho-mqtt 版本创建并配置客户端"""
        client = self._new_paho_client()

        # 认证
        if self.username:
            client.username_pw_set(self.username, self.password or None)

        # TLS
        if self.tls_enabled:
            self._apply_tls(client)

        # 自动重连（paho 的参数名为 min_delay / max_delay）
        if self.reconnect_enabled:
            client.reconnect_delay_set(
                min_delay=self.reconnect_delay,
                max_delay=self.reconnect_delay_max,
            )

        # 回调：统一转成 (client, userdata, flags, reason_code, properties=None) 兼容签名
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        return client

    @staticmethod
    def _new_paho_client() -> mqtt.Client:
        """
        兼容 paho-mqtt 1.x / 2.x 的客户端构造。

        2.x 要求显式指定 CallbackAPIVersion；1.x 不认识该参数。
        """
        try:
            # paho-mqtt >= 2.0
            return mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                clean_session=True,
            )
        except (AttributeError, TypeError):
            # paho-mqtt 1.x
            return mqtt.Client(client_id="", clean_session=True)

    def _apply_tls(self, client: mqtt.Client) -> None:
        """配置 TLS / SSL 上下文"""
        ca_certs = self._resolve_path(self.tls_ca_certs)
        certfile = self._resolve_path(self.tls_certfile)
        keyfile = self._resolve_path(self.tls_keyfile)

        client.tls_set(
            ca_certs=ca_certs or None,
            certfile=certfile or None,
            keyfile=keyfile or None,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )
        # 仅调试时跳过主机名校验
        client.tls_insecure_set(bool(self.tls_insecure))

    def _resolve_path(self, value: str) -> str:
        """相对路径基于项目根目录；空字符串原样返回"""
        if not value:
            return ""
        path = Path(value)
        if not path.is_absolute():
            path = self.project_root / path
        return str(path)

    # ==================================================================
    # paho 回调
    # ==================================================================

    def _on_connect(self, client, userdata, flags, rc, *args) -> None:
        """连接成功：标记状态、订阅下行主题、通知业务层（可发 Hello）"""
        # paho 1.x rc 是 int，2.x 可能是 ReasonCode
        rc_value = int(rc) if not isinstance(rc, int) else rc

        if rc_value != 0:
            logger.error("MQTT 连接被拒绝 rc=%s", rc_value)
            return

        self._connected.set()
        client.subscribe(self.topic_down, qos=self.qos_down)
        logger.info("MQTT 已订阅下行主题: %s", self.topic_down)

        if self._connection_handler is not None:
            try:
                self._connection_handler(True)
            except Exception:
                logger.exception("连接状态回调执行失败")

    def _on_disconnect(self, client, userdata, rc, *args) -> None:
        """断开连接：清除状态并通知业务层"""
        self._connected.clear()
        rc_value = int(rc) if not isinstance(rc, int) else rc
        logger.warning("MQTT 连接断开 rc=%s", rc_value)

        if self._connection_handler is not None:
            try:
                self._connection_handler(False)
            except Exception:
                logger.exception("连接状态回调执行失败")

    def _on_message(self, client, userdata, msg) -> None:
        """收到下行消息：原样交给业务层解析"""
        handler = self._downlink_handler
        if handler is None:
            logger.debug("未注册下行处理器，忽略 topic=%s", msg.topic)
            return

        try:
            handler(msg.topic, bytes(msg.payload))
        except Exception:
            logger.exception("下行消息处理失败 topic=%s", msg.topic)
