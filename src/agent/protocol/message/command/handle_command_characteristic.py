# 命令-扫描处理模块
import logging

from agent.proto.agent_pb2 import ReadCharacteristicCommand, WriteCharacteristicCommand

logger = logging.getLogger(__name__)


class CommandCharacteristicHandler:
    def __init__(self):
        pass

    def read_characteristic(self, message: ReadCharacteristicCommand):
        logger.info("Reading characteristic...")

    def write_characteristic(self, message: WriteCharacteristicCommand):
        logger.info("Writing characteristic...")


handle = CommandCharacteristicHandler()
