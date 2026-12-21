# 处理欢迎消息
import logging
from agent.proto.agent_pb2 import AgentMessage

logger = logging.getLogger(__name__)


class WelcomeHandler:
    def __init__(self):
        pass

    def welcome(self, message: AgentMessage):
        welcome = message.welcome
        logger.info(f"\n{'=' * 50}\n收到欢迎信息\n: {welcome}\n{'=' * 50}")


handle = WelcomeHandler()
