# =====================================================================
# handle_command_scan.py —— 扫描命令处理模块
# ---------------------------------------------------------------------
# 职责：
#   1. start_scan：按 StartScanCommand 发起 BLE 扫描，扫描完成后输出回执；
#   2. stop_scan ：停止指定的扫描任务；
#   3. scan_ack  ：输出扫描回执日志，并构造已发现设备的 protobuf 列表。
#
# 关键说明（为什么 scan_ack 不能带 yield）：
#   函数中只要出现 yield，就会被 Python 编译为「生成器函数」。
#   此时 self.scan_ack(...) 仅创建一个尚未启动的生成器对象，函数体
#   一行都不会执行，logger.info 自然不会打印，且不会产生任何警告。
#   若要调用即执行，scan_ack 必须是普通函数（用 list 收集结果返回）。
# =====================================================================

from __future__ import annotations

import logging

from proto.agent_pb2 import AgeBleDevice, StartScanCommand, StopScanCommand
from agent.bluetooth.manager_ble import manager_ble

logger = logging.getLogger(__name__)


class CommandScanHandler:
    """扫描类命令处理器。"""

    def __init__(self):
        pass

    async def start_scan(self, message: StartScanCommand) -> None:
        """启动一次蓝牙扫描，扫描结束后输出回执。

        Args:
            message: 服务端下发的 StartScanCommand，
                     包含 scan_id、duration_seconds、service_uuids 等字段。
        """
        logger.info("Starting scan... scan_id=%s", message.scan_id)

        # 未指定服务 UUID 时执行全量扫描；否则按服务 UUID 过滤
        if not message.service_uuids:
            await manager_ble.discover_scan(message.duration_seconds)
        else:
            await manager_ble.discover_scan(
                message.duration_seconds,
                message.service_uuids,
            )

        # 扫描结束后输出回执，传入命令中携带的真实 scan_id
        self.scan_ack(message.scan_id)

    def stop_scan(self, message: StopScanCommand) -> None:
        """停止指定扫描任务。"""
        logger.info("Stopping scan... scan_id=%s", message.scan_id)

    def scan_ack(self, scan_id: str) -> list[AgeBleDevice]:
        """输出扫描回执日志，并构造已发现设备的 protobuf 列表。

        注意：本方法必须保持为普通函数，不可出现 yield，
        否则调用时只会得到未启动的生成器对象，日志不会打印。

        Args:
            scan_id: 扫描任务 ID，来自 StartScanCommand.scan_id。

        Returns:
            由 manager_ble.devices 转换得到的 AgeBleDevice 列表。
        """
        logger.info("Scan ACK for scan ID: %s", scan_id)

        device_acks: list[AgeBleDevice] = []

        # manager_ble.devices 是以 MAC 地址为 key、BLEDevice 为 value 的字典，
        # 必须遍历 values() 才能拿到设备对象（直接遍历字典只会得到地址字符串）
        for address, (device, adv) in manager_ble.devices.items():
            device_ack = AgeBleDevice()
            device_ack.device_id = ""
            device_ack.address = address
            device_ack.name = device.name or ""
            device_ack.rssi = device.rssi or 0

            device_ack.tx_power = adv.tx_power or 0
            for uuid in adv.service_uuids:
                device_ack.service_uuids.append(uuid)

            device_ack.local_name = adv.local_name

            for company_id, data in adv.manufacturer_data.items():
                device_ack.manufacturer_data[company_id] = data

            for uuid, data in adv.service_data.items():
                device_ack.service_data[uuid] = data

            logger.info("设备信息 %s", getattr(device, "details", None))
            device_acks.append(device_ack)

        return device_acks


handle = CommandScanHandler()
