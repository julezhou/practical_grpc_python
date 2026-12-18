# 处理命令
import logging

from agent.proto.agent_pb2 import AgentMessage

logger = logging.getLogger(__name__)


class CommandHandler:
    def __init__(self):
        pass

    def command(self, message: AgentMessage):
        command = message.command
        logger.info(f"Received command: {command}")


handle = CommandHandler()
