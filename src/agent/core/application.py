# =====================================================================
# application.py —— Agent 应用门面
# ---------------------------------------------------------------------
# 职责：
#   1. 装配各模块实例（蓝牙管理器、MQTT 传输等）；
#   2. 将各模块的生命周期委托给 ServiceManager 统一编排；
#   3. 提供 start() / stop() / run() 作为进程级唯一入口；
#   4. 负责优雅停机：按逆序停止服务、释放资源。
#
# 定位：
#   本模块属于 core 层（核心业务协调），是 main.py 与各服务之间的
#   唯一组装点。业务编排的具体流程（握手、命令、心跳）后续可在
#   agent 层扩展，本门面只负责“装配 + 生命周期”。
# =====================================================================

from __future__ import annotations

import asyncio
import logging

import psutil
from proto.agent_pb2 import AgentHeartbeat, AgentRunState

import agent.config.app_info as app_info
from agent.bluetooth.manager_ble import ManagerBle
from agent.bluetooth.connect_ble import ConnectBle
from agent.core.service_manager import ServiceManager
from agent.protocol.agent_message import build_base
from agent.protocol.message.command.handle_command_scan import handle as scan_handle
from agent.config.system_info import SystemInfo
from agent.transport.mqtt_connect import MqttConnect
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


class AgentApplication:
    """蓝牙 Agent 应用门面。

    统一装配蓝牙管理器、蓝牙连接器、MQTT 传输等服务，
    并通过 ServiceManager 管理它们的启动与停止顺序。
    """

    def __init__(self) -> None:
        # 服务生命周期管理器：负责按依赖顺序启停各服务
        self._service_manager = ServiceManager()

        # ----- 蓝牙能力 -----
        # 扫描 / 设备管理（ManagerBle 内部为独立实例，见 manager_ble 模块）
        self.manager_ble: ManagerBle = ManagerBle()
        # 连接 / GATT 读写 / 通知
        self.connect_ble: ConnectBle = ConnectBle()

        # ----- MQTT 传输 -----
        self.mqtt_connect: MqttConnect = MqttConnect()

        # 心跳后台任务（会话服务启动后创建，停机时取消）
        self._heartbeat_task: asyncio.Task | None = None

        # 标记应用是否处于运行状态
        self._running = False

        # 完成装配后立即注册各服务
        self._register_services()

    # ------------------------------------------------------------------
    # 装配
    # ------------------------------------------------------------------

    def _register_services(self) -> None:
        """注册各服务及其启停回调到 ServiceManager。

        依赖关系：MQTT 依赖蓝牙（先就绪蓝牙能力，再建立上行通道）。
        实际启动顺序由 ServiceManager 的拓扑排序保证。
        """
        # 蓝牙服务：负责扫描 / 连接能力就绪
        self._service_manager.register(
            "bluetooth",
            start=self._start_bluetooth,
            stop=self._stop_bluetooth,
        )

        # MQTT 服务：负责与 Java 网关建立连接（依赖蓝牙服务）
        self._service_manager.register(
            "mqtt",
            start=self._start_mqtt,
            stop=self._stop_mqtt,
            depends_on=("bluetooth",),
        )

        # 会话服务：Broker 就绪后发送 AgentHello 并维持心跳（依赖 MQTT）
        self._service_manager.register(
            "session",
            start=self._start_session,
            stop=self._stop_session,
            depends_on=("mqtt",),
        )

    # ------------------------------------------------------------------
    # 各服务启停回调
    # ------------------------------------------------------------------

    async def _start_bluetooth(self) -> None:
        """启动蓝牙服务：探测适配器可用性（不做耗时扫描）。"""
        logger.info("蓝牙服务初始化中…")
        # 探测适配器状态，失败不阻断启动（无硬件时服务仍可运行）
        ok = await self.manager_ble.status()
        if not ok:
            logger.warning("蓝牙适配器不可用，扫描 / 连接类命令将返回失败")
        logger.info("蓝牙服务就绪，适配器可用：%s", ok)

    async def _stop_bluetooth(self) -> None:
        """停止蓝牙服务：断开所有已连接设备，释放连接资源。"""
        logger.info("蓝牙服务停止中，断开已连接设备…")
        # 逐台断开，避免留下悬空连接
        for address in list(self.manager_ble.connected_devices.keys()):
            try:
                await self.connect_ble.disconnect_device(address)
            except Exception:
                logger.exception("断开设备失败：%s", address)
        logger.info("蓝牙服务已停止")

    def _start_mqtt(self) -> None:
        """启动 MQTT 服务：建立与 Broker 的连接并启动网络循环。

        采用非阻塞方式（loop_start），由 paho 后台线程维护网络 IO。
        """
        logger.info("MQTT 服务初始化中…")
        self.mqtt_connect.start()

    def _stop_mqtt(self) -> None:
        """停止 MQTT 服务：断开连接并停止网络循环。"""
        logger.info("MQTT 服务停止中…")
        self.mqtt_connect.stop()

    # ------------------------------------------------------------------
    # 会话服务：握手 + 心跳
    # ------------------------------------------------------------------

    async def _start_session(self) -> None:
        """等待 Broker 就绪后发送 AgentHello，并启动周期心跳。"""
        logger.info("会话服务初始化中，等待 MQTT 连接…")
        if not await self.mqtt_connect.wait_connected(timeout=10):
            logger.warning("MQTT 尚未连接，跳过本次握手；连接恢复后需重新握手")
            return

        app_info.info.set_run_state(AgentRunState.AGENT_RUN_STATE_RUNNING)
        hello = SystemInfo().system_info
        sender.send(hello)
        logger.info("已发送 AgentHello，等待 Java 网关 Welcome")

        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def _stop_session(self) -> None:
        """停止心跳任务并更新运行状态。"""
        app_info.info.set_run_state(AgentRunState.AGENT_RUN_STATE_STOPPING)
        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass
            self._heartbeat_task = None
        logger.info("会话服务已停止")

    async def _heartbeat_loop(self) -> None:
        """按服务端下发的间隔周期发送 AgentHeartbeat。"""
        while True:
            interval = max(1, int(app_info.info.heartbeat_interval_seconds))
            await asyncio.sleep(interval)

            if not sender.is_ready:
                continue

            heartbeat = AgentHeartbeat()
            heartbeat.state = app_info.info.run_state
            heartbeat.active_scan_count = len(scan_handle._active_scans)
            heartbeat.connected_device_count = len(self.manager_ble.connected_devices)
            heartbeat.memory_usage_percent = psutil.virtual_memory().percent
            heartbeat.cpu_usage_percent = psutil.cpu_percent(interval=None)

            envelope = build_base()
            envelope.heartbeat.CopyFrom(heartbeat)
            sender.send(envelope)
            logger.debug("已发送心跳 generation=%s", envelope.session_generation)

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """启动应用：按依赖顺序启动全部服务。"""
        if self._running:
            logger.warning("应用已处于运行状态，忽略重复启动")
            return

        logger.info("Agent 应用启动中…")
        await self._service_manager.start_all()
        self._running = True
        logger.info("Agent 应用启动完成")

    async def stop(self) -> None:
        """停止应用：按逆序停止全部服务，优雅释放资源。"""
        if not self._running:
            logger.warning("应用未处于运行状态，忽略重复停止")
            return

        logger.info("Agent 应用停止中…")
        await self._service_manager.stop_all()
        self._running = False
        logger.info("Agent 应用已停止")

    async def run(self) -> None:
        """运行应用主循环：启动后阻塞等待停止信号。

        由 main.py 负责在收到中断信号后调用 stop()，
        本方法内部持续等待，直到被取消。
        """
        await self.start()

        # 阻塞等待，直到外部调用 stop() 或收到取消信号
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            logger.info("收到取消信号，准备停机")
            raise
        finally:
            await self.stop()


# 模块级门面实例（供 main.py 直接引用）
application = AgentApplication()
