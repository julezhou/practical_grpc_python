# 处理心跳
import logging
from agent.proto.agent_pb2 import AgentMessage

logger = logging.getLogger(__name__)


class HeartbeatHandler:
    def __init__(self):
        pass

    def heartbeat(self, message: AgentMessage):
        heartbeat_ack = message.heartbeat_ack
        logger.info("Received heartbeat")


handle = HeartbeatHandler()
