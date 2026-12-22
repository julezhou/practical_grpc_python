# =====================================================================
# handle_heartbeat.py —— 服务端 HeartbeatAck 处理
# ---------------------------------------------------------------------
# 职责：
#   1. 会话有效时同步服务端回带的会话代数；
#   2. 会话失效时清除会话状态并立即重新发送 AgentHello 握手。
# =====================================================================

from __future__ import annotations

import logging

from proto.agent_pb2 import AgentMessage

import agent.config.app_info as app_info
from agent.config.system_info import SystemInfo
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


class HeartbeatHandler:
    """心跳响应处理器。"""

    def heartbeat(self, message: AgentMessage) -> None:
        """处理 HeartbeatAck。"""
        ack = message.heartbeat_ack
        if ack.session_valid:
            app_info.info.update_session(message.session_generation)
            logger.debug(
                "心跳已确认 session_generation=%s",
                message.session_generation,
            )
            return

        # 会话失效（例如服务端重启或会话被替换）：重新握手
        app_info.info.invalidate_session()
        logger.warning("心跳会话无效：%s，重新发送 AgentHello", ack.message)
        sender.send(SystemInfo().system_info)


handle = HeartbeatHandler()
