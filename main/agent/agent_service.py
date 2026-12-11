# =====================================================================
# Agent 服务编排（进程业务入口）
# ---------------------------------------------------------------------
# 职责：
#   1. 组装各模块：EnvelopeBuilder / MqttTransport / BluetoothManager
#      / EventBridge / CommandDispatcher / HeartbeatScheduler
#   2. 会话生命周期：上线 Hello → 等 Welcome → 心跳循环
#   3. 下行消息路由：welcome / heartbeat_ack / command / notice
#   4. 优雅停机
#
# 数据流总览（详见 docs/架构与数据流.md）：
#   Java --MQTT down--> MqttTransport --> AgentService
#         --> CommandDispatcher --> handlers --> BluetoothManager --> bleak
#   bleak --> BluetoothManager.events --> EventBridge --> MQTT up --> Java
# =====================================================================

from __future__ import annotations

import logging
import threading
from typing import Any, Optional

from proto.generated import agent_pb2

from main.agent.command_dispatcher import CommandDispatcher
from main.agent.event_bridge import EventBridge
from main.agent.heartbeat import HeartbeatScheduler
from main.core.events import bus as event_bus
from main.protocol import converters
from main.protocol.envelope import EnvelopeBuilder, body_type_name, parse_downlink
from main.transport.mqtt_transport import MqttTransport

logger = logging.getLogger(__name__)


class AgentService:
    """Agent 业务编排：把传输、协议、蓝牙拼成完整闭环"""

    def __init__(
        self,
        *,
        app_state: Any,
        transport: MqttTransport,
        runtime,
        manager,
    ) -> None:
        self.app_state = app_state
        self.transport = transport
        self.runtime = runtime
        self.manager = manager

        # ---------- 协议 ----------
        self.builder = EnvelopeBuilder(
            tenant_id=app_state.tenant_id,
            agent_id=app_state.agent_id,
        )

        # ---------- 事件桥：蓝牙事件 → 协议 → MQTT ----------
        self.event_bridge = EventBridge(
            builder=self.builder,
            publish_func=self._publish,
        )

        # ---------- 命令调度 ----------
        self.dispatcher = CommandDispatcher(
            builder=self.builder,
            publish_func=self._publish,
            runtime=runtime,
            manager=manager,
        )

        # ---------- 心跳 ----------
        self.heartbeat = HeartbeatScheduler(
            builder=self.builder,
            publish_func=self._publish,
            manager=manager,
            app_state=app_state,
            get_run_state=lambda: app_state.run_state,
        )

        # ---------- 运行控制 ----------
        self._stop_event = threading.Event()
        self._started = False

    # ==================================================================
    # 生命周期
    # ==================================================================

    def start(self) -> None:
        """
        启动 Agent：
          1. 订阅蓝牙事件
          2. 连接 MQTT（触发 on_connect → 发送 Hello）
          3. 阻塞等待停止信号
        """
        if self._started:
            return
        self._started = True

        self.app_state.set_run_state(agent_pb2.AGENT_RUN_STATE_STARTING)

        # 订阅蓝牙领域事件 → 自动上行
        event_bus.subscribe(self.event_bridge.on_bluetooth_event)
        logger.info("蓝牙事件桥已注册")

        # 注册 MQTT 回调
        self.transport.set_downlink_handler(self._on_downlink)
        self.transport.set_connection_handler(self._on_connection_change)

        # 连接 MQTT；成功后 on_connect 会调用 _send_hello
        self.transport.connect()
        self.app_state.set_run_state(agent_pb2.AGENT_RUN_STATE_RUNNING)
        logger.info("Agent 已启动，等待服务端 Welcome")

        # 主线程阻塞，直到 stop() 被调用（Ctrl+C 信号处理器里调用）
        self._stop_event.wait()

    def stop(self) -> None:
        """优雅停机：停心跳 → 退订事件 → 断 MQTT → 关蓝牙"""
        if self._stop_event.is_set():
            return

        logger.info("Agent 正在停止...")
        self.app_state.set_run_state(agent_pb2.AGENT_RUN_STATE_STOPPING)

        self.heartbeat.stop()
        event_bus.unsubscribe(self.event_bridge.on_bluetooth_event)
        self.transport.disconnect()

        self._stop_event.set()
        logger.info("Agent 已停止")

    # ==================================================================
    # 发布
    # ==================================================================

    def _publish(self, payload: bytes) -> bool:
        """统一上行入口（EventBridge / Dispatcher / Heartbeat 共用）"""
        return self.transport.publish_message(payload)

    # ==================================================================
    # MQTT 连接状态
    # ==================================================================

    def _on_connection_change(self, connected: bool) -> None:
        """MQTT 上线 / 掉线回调"""
        if connected:
            logger.info("MQTT 上线，发送 AgentHello")
            self._send_hello()
        else:
            logger.warning("MQTT 掉线，心跳暂停，等待自动重连")
            # paho 自动重连成功后会再次触发 on_connect → 重新 Hello
            self.app_state.invalidate_session()

    # ==================================================================
    # 上行：Hello / Welcome
    # ==================================================================

    def _send_hello(self) -> None:
        """发送 AgentHello（上线握手）"""
        hello = converters.build_agent_hello(
            agent_version=self.app_state.agent_version,
            adapters=self.manager.get_adapters(),
            started_at=self.app_state.started_at,
        )
        message = self.builder.build_hello(hello)
        self._publish(message.SerializeToString())
        logger.info(
            "AgentHello 已发送 agent_id=%s tenant=%s version=%s",
            self.app_state.agent_id,
            self.app_state.tenant_id,
            self.app_state.agent_version,
        )

    def _handle_welcome(self, welcome: agent_pb2.AgentWelcome) -> None:
        """处理服务端 AgentWelcome"""
        if not welcome.accepted:
            self.app_state.set_run_state(agent_pb2.AGENT_RUN_STATE_ERROR)
            logger.error("服务端拒绝接入: %s", welcome.message)
            return

        # 更新会话代数与心跳间隔
        self.builder.session_generation = int(welcome.session_generation)
        self.app_state.update_session(
            generation=int(welcome.session_generation),
            heartbeat_interval=welcome.heartbeat_interval_seconds or None,
        )

        logger.info(
            "Welcome 已接受 session_generation=%s heartbeat=%ss message=%s",
            welcome.session_generation,
            self.app_state.heartbeat_interval_seconds,
            welcome.message,
        )

        # 启动心跳 / 状态上报
        self.heartbeat.start()

    # ==================================================================
    # 下行消息路由
    # ==================================================================

    def _on_downlink(self, topic: str, payload: bytes) -> None:
        """
        MQTT 下行入口（paho 回调线程）。

        解析 AgentMessage 后按 oneof body 分发：
          welcome       → 握手
          heartbeat_ack → 会话保活
          command       → 命令调度
          notice        → 服务端通知
        """
        try:
            message = parse_downlink(payload)
        except Exception:
            logger.exception("下行 AgentMessage 解析失败 topic=%s bytes=%s", topic, len(payload))
            return

        body = body_type_name(message)
        logger.debug("收到下行消息 topic=%s body=%s id=%s", topic, body, message.message_id)

        # 同步会话代数（服务端可能在任意消息里带上）
        if message.session_generation:
            self.builder.session_generation = int(message.session_generation)

        if body == "welcome":
            self._handle_welcome(message.welcome)

        elif body == "heartbeat_ack":
            self._handle_heartbeat_ack(message.heartbeat_ack)

        elif body == "command":
            self.dispatcher.dispatch(message.command)

        elif body == "notice":
            self._handle_notice(message.notice)

        else:
            logger.warning("未处理的下行消息类型: %s", body or "(空)")

    # ==================================================================
    # 心跳 ACK / 服务端通知
    # ==================================================================

    def _handle_heartbeat_ack(self, ack: agent_pb2.AgentHeartbeatAck) -> None:
        """处理心跳响应；session_valid=False 时要求重新握手"""
        if ack.server_time.seconds or ack.server_time.nanos:
            logger.debug("心跳 ACK server_time=%s", ack.server_time)

        if not ack.session_valid:
            logger.warning("会话已失效，准备重新握手: %s", ack.message)
            self.app_state.invalidate_session()
            self.builder.session_generation = 0
            # 重新 Hello
            self._send_hello()
        else:
            logger.debug("心跳 ACK 正常: %s", ack.message)

    def _handle_notice(self, notice: agent_pb2.ServerNotice) -> None:
        """处理服务端通知"""
        notice_type = notice.type
        type_name = agent_pb2.ServerNoticeType.Name(notice_type)
        logger.info("收到服务端通知 type=%s message=%s", type_name, notice.message)

        if notice_type == agent_pb2.SERVER_NOTICE_TYPE_SESSION_REPLACED:
            # 会话被新实例替换：本进程应退出，避免双活
            logger.error("会话已被替换，Agent 即将退出")
            self.app_state.invalidate_session()
            self.stop()

        elif notice_type == agent_pb2.SERVER_NOTICE_TYPE_FORCE_DISCONNECT:
            logger.error("服务端要求强制断开，Agent 即将退出")
            self.stop()

        elif notice_type == agent_pb2.SERVER_NOTICE_TYPE_CONFIG_CHANGED:
            # 配置变更：当前实现仅记录；可扩展为热更新
            logger.info("服务端配置已变更: %s", notice.message)

        elif notice_type == agent_pb2.SERVER_NOTICE_TYPE_UPGRADE_REQUIRED:
            logger.warning("服务端要求升级 Agent: %s", notice.message)

        else:
            logger.debug("未识别的通知类型: %s", notice_type)
