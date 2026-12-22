# 命令-扫描处理模块
import logging

from proto.agent_pb2 import StartScanCommand, StopScanCommand, AgeBleDevice
from agent.bluetooth.connect_ble import connect_ble
from agent.bluetooth.manager_ble import manager_ble

logger = logging.getLogger(__name__)


class CommandScanHandler:
    def __init__(self):
        pass

    async def start_scan(self, message: StartScanCommand):
        logger.info("Starting scan...")
        if message.service_uuids is None or len(message.service_uuids) == 0:
            await manager_ble.discover_scan(message.duration_seconds)
        else:
            await manager_ble.discover_scan(message.duration_seconds, message.service_uuids)
        self.scan_ack("aaa")

    def stop_scan(self, message: StopScanCommand):
        logger.info("Stopping scan...")

    # 扫描回执
    def scan_ack(self, scan_id: str):
        logger.info(f"Scan ACK for scan ID: {scan_id}")

        for device in manager_ble.devices:
            device_ack = AgeBleDevice()
            device_ack.device_id = ""
            device_ack.address = device.address
            device_ack.name = device.name

            logger.info(f"设备信息{device.details}")
            yield device_ack


handle = CommandScanHandler()
