# 命令-扫描处理模块
import logging

from agent.proto.agent_pb2 import StartScanCommand, StopScanCommand

logger = logging.getLogger(__name__)


class CommandScanHandler:
    def __init__(self):
        pass

    def start_scan(self, message: StartScanCommand):
        logger.info("Starting scan...")

    def stop_scan(self, message: StopScanCommand):
        logger.info("Stopping scan...")


handle = CommandScanHandler()
