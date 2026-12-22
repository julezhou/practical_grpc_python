# =====================================================================
# mqtt_connect.py —— MQTT 连接与回调桥接层
# ---------------------------------------------------------------------
# 职责：
#   1. 依据配置创建 paho MQTT 客户端，完成认证、连接与网络循环管理；
#   2. 装配发布器（MqttPublisher）与订阅器（MqttSubscriber）；
#   3. 将 paho 后台线程触发的同步回调，安全桥接到 asyncio 主事件循环。
#
# 关键设计（为什么需要回调桥接）：
#   paho-mqtt 的 loop_start() 会启动独立后台线程，并以「同步」方式
#   调用 on_message 等回调，它不会 await 协程。若把 on_message 写成
#   async def，返回的协程对象将永远不会被调度，从而出现：
#       RuntimeWarning: coroutine 'MqttConnect.on_message' was never awaited
#   并且 Java 下发的指令会被全部丢弃。
#   因此这里将 on_message 保持为同步方法，通过
#   asyncio.run_coroutine_threadsafe() 把异步消息处理投递回主事件循环：
#   既不阻塞 paho 网络线程，又能让蓝牙等异步 API 正常执行。
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion

import agent.config.app_info as app_info

from agent.transport.mqtt_subscriber import MqttSubscriber
from agent.transport.mqtt_publisher import MqttPublisher
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


class MqttConnect:
    """MQTT 连接管理器：负责 Broker 连接、主题装配与回调桥接。"""

    def __init__(self) -> None:
        # ---------------- MQTT 连接配置（来自应用配置） ----------------
        self.host = app_info.info.mqtt_host
        self.port = app_info.info.mqtt_port
        self.client_id = app_info.info.mqtt_client_id
        self.username = app_info.info.mqtt_username
        self.password = app_info.info.mqtt_password
        self.keepalive = app_info.info.mqtt_keepalive

        self.tenant_id = app_info.info.tenant_id

        # ---------------- MQTT 主题约定 ----------------
        # 上行：Python Agent -> Java 网关
        self.up_topic = f"agent/{self.tenant_id}/{self.client_id}/up"
        # 下行：Java 网关 -> Python Agent
        self.down_topic = f"agent/{self.tenant_id}/{self.client_id}/down"

        # ---------------- 运行时组件 ----------------
        # paho 客户端实例（由 _build_client 创建）
        self.client: Optional[mqtt.Client] = None
        # 消息发布器 / 订阅器
        self.mqtt_push: Optional[MqttPublisher] = None
        self.mqtt_sub: Optional[MqttSubscriber] = None

        # asyncio 主事件循环引用：由 start() 在异步上下文中捕获，
        # 用于把 paho 后台线程收到的消息转交主循环执行
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        # 用于通知应用层「Broker 连接已就绪」的事件（发 Hello 前等待）
        self._connected_event: Optional[asyncio.Event] = None

    def _build_client(self) -> None:
        """创建并配置 MQTT 客户端（注册回调、认证、发布/订阅器）。"""
        # 使用 paho v2 回调 API，on_connect/on_disconnect 签名包含 properties
        self.client = mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION2,
            client_id=self.client_id,
        )

        # 用户认证
        self.client.username_pw_set(self.username, self.password)

        # 注册回调：注意 paho 以同步方式调用这些函数
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect

        # 初始化发布器（上行）与订阅器（下行）
        self.mqtt_push = MqttPublisher(self.client, self.up_topic)
        self.mqtt_sub = MqttSubscriber(self.client, self.down_topic)

        # 绑定统一上行发送器，供协议层发布 Hello / 心跳 / 事件 / 回执
        sender.bind(self.mqtt_push)

    def start(self) -> mqtt.Client:
        """以非阻塞方式建立 MQTT 连接并启动网络循环。

        使用 loop_start() 由 paho 后台线程维护网络 IO，不阻塞调用方；
        同时捕获当前 asyncio 主事件循环，供 on_message 回调桥接使用。

        Returns:
            创建好的 paho MQTT 客户端实例。
        """
        # 记录主事件循环：AgentApplication 在 async 上下文中调用本方法
        try:
            self._loop = asyncio.get_running_loop()
            self._connected_event = asyncio.Event()
        except RuntimeError:
            # 纯同步代码直接调用时不存在运行中的循环，走临时循环兜底
            self._loop = None
            self._connected_event = None

        self._build_client()

        logger.info("正在连接 MQTT Broker: %s:%s", self.host, self.port)

        # 建立 TCP 连接（阻塞至连接完成，随后立即返回）
        self.client.connect(
            host=self.host,
            port=self.port,
            keepalive=self.keepalive,
        )

        # 启动后台网络循环线程，持续收发 MQTT 报文
        self.client.loop_start()

        return self.client

    def stop(self) -> None:
        """停止 MQTT 网络循环并断开连接，释放资源。"""
        if self.client is None:
            return

        try:
            # 先断开连接，再停止循环，保证订阅状态正常清理
            self.client.disconnect()
        except Exception:
            logger.exception("MQTT 断开连接异常")
        finally:
            self.client.loop_stop()
            # 解绑发送器并清理主循环引用，避免停机后继续投递任务
            sender.unbind()
            self._loop = None
            self._connected_event = None
            logger.info("MQTT 网络循环已停止")

    async def wait_connected(self, timeout: float = 10) -> bool:
        """等待 Broker 连接成功（供握手流程使用）。

        Args:
            timeout: 最长等待秒数。

        Returns:
            超时前完成连接返回 True，否则返回 False。
        """
        if self._connected_event is None:
            return False
        try:
            await asyncio.wait_for(self._connected_event.wait(), timeout=timeout)
            return True
        except asyncio.TimeoutError:
            logger.warning("等待 MQTT Broker 连接超时（%.1fs）", timeout)
            return False

    def _set_connected_state(self, connected: bool) -> None:
        """在 asyncio 主循环中更新连接状态事件（跨线程安全）。"""
        if self._connected_event is None:
            return
        if self._loop is not None and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(
                self._connected_event.set if connected else self._connected_event.clear
            )
        elif connected:
            self._connected_event.set()
        else:
            self._connected_event.clear()

    # ------------------------------------------------------------------
    # paho 回调（由 paho 后台网络线程同步调用，必须是普通 def）
    # ------------------------------------------------------------------

    def on_connect(
        self,
        client,
        userdata,
        flags,
        reason_code,
        properties,
    ) -> None:
        """MQTT 连接成功回调：连接成功后订阅下行主题。"""
        if reason_code.is_failure:
            logger.error("[MQTT连接失败]: %s", reason_code)
            return

        logger.info("[MQTT连接成功]: %s:%s", self.host, self.port)
        logger.info("[订阅Topic]: %s", self.down_topic)

        # Python 订阅 Java -> Python 的下行指令
        self.mqtt_sub.subscribe()

        # 通知主循环：Broker 已就绪，可以发送 AgentHello 握手
        self._set_connected_state(True)

    def on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        """MQTT 消息接收回调（同步方法，由 paho 后台线程调用）。

        回调只允许做轻量日志与任务投递，不能在此处直接 await 协程，
        否则会产生 "coroutine was never awaited" 警告并丢失消息。
        """
        logger.info("[收到MQTT消息]: topic=%s", msg.topic)
        self._dispatch_message(msg)

    def on_disconnect(
        self,
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties,
    ) -> None:
        """MQTT 断开连接回调。"""
        logger.warning("[MQTT连接断开]: %s", reason_code)
        self._set_connected_state(False)

    # ------------------------------------------------------------------
    # 回调桥接：paho 同步线程 -> asyncio 主事件循环
    # ------------------------------------------------------------------

    def _dispatch_message(self, msg: mqtt.MQTTMessage) -> None:
        """把收到的 MQTT 消息派发给订阅器的异步处理方法。

        分两种路径执行：
          1. 已捕获主事件循环（正常运行路径）：
             使用 run_coroutine_threadsafe 非阻塞投递到主循环，
             不占用 paho 网络线程；
          2. 无主事件循环（同步调用 start 的兜底路径）：
             使用 asyncio.run 创建临时事件循环同步执行，避免消息丢失。
        """
        try:
            if self._loop is not None and not self._loop.is_closed():
                future = asyncio.run_coroutine_threadsafe(
                    self.mqtt_sub.on_message(msg),
                    self._loop,
                )
                # 附加完成回调，消费潜在异常，避免后台静默失败
                future.add_done_callback(self._on_dispatch_done)
            else:
                asyncio.run(self.mqtt_sub.on_message(msg))
        except Exception:
            logger.exception("派发 MQTT 消息失败：topic=%s", msg.topic)

    @staticmethod
    def _on_dispatch_done(future) -> None:
        """协程派发结束后的回调：记录业务代码未捕获的异常。"""
        try:
            future.result()
        except asyncio.CancelledError:
            logger.warning("MQTT 消息处理任务被取消")
        except Exception:
            logger.exception("MQTT 消息处理协程执行异常")


mqtt_connect = MqttConnect()
