# 处理设备事件
import logging
from agent.proto.agent_pb2 import AgentMessage

logger = logging.getLogger(__name__)


class DeviceEventHandler:
    def __init__(self):
        pass

    def device_event(self, message: AgentMessage):
        device_event = message.device_event
        logger.info(f"Received device event: {device_event}")


handle = DeviceEventHandler()
