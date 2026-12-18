# 命令-扫描处理模块
import logging

from agent.proto.agent_pb2 import ConnectDeviceCommand, DisconnectDeviceCommand

logger = logging.getLogger(__name__)


class CommandConnectHandler:
    def __init__(self):
        pass

    def connect_device(self, message: ConnectDeviceCommand):
        logger.info("Connecting device...")

    def disconnect_device(self, message: DisconnectDeviceCommand):
        logger.info("Disconnecting device...")


handle = CommandConnectHandler()
