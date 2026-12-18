# 命令-扫描处理模块
import logging

from agent.proto.agent_pb2 import StartNotifyCommand, StopNotifyCommand

logger = logging.getLogger(__name__)


class CommandNotifyHandler:
    def __init__(self):
        pass

    def start_notify(self, message: StartNotifyCommand):
        logger.info("Starting notify...")

    def stop_notify(self, message: StopNotifyCommand):
        logger.info("Stopping notify...")


handle = CommandNotifyHandler()
