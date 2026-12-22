# 处理扫描事件
import logging
from proto.agent_pb2 import AgentMessage

logger = logging.getLogger(__name__)


class ScanEventHandler:
    def __init__(self):
        pass

    def scan_event(self, message: AgentMessage):
        scan_event = message.scan_event
        logger.info("Received scan event: %s", scan_event)


handle = ScanEventHandler()
