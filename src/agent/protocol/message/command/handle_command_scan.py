# =====================================================================
# handle_command_scan.py —— 扫描命令处理模块
# ---------------------------------------------------------------------
# 职责：
#   1. start_scan：按 StartScanCommand 发起 BLE 扫描，扫描完成后输出回执；
#   2. stop_scan ：停止指定的扫描任务；
#   3. scan_ack  ：输出扫描回执日志，并构造已发现设备的 protobuf 列表。
#
# 数据结构约定（与 manager_ble 保持一致）：
#   - manager_ble.devices        : dict[str, BLEDevice]
#     （connect_ble 直接取 BLEDevice 创建 BleakClient，因此不能改成元组）
#   - manager_ble.advertisements : dict[str, AdvertisementData]
#     （bleak 3.x 中 rssi / service_uuids / tx_power / manufacturer_data
#      等广播信息都在 AdvertisementData 上，BLEDevice 仅有 address/name/details）
#
# 关键说明（为什么 scan_ack 不能带 yield）：
#   函数中只要出现 yield，就会被 Python 编译为「生成器函数」。
#   此时 self.scan_ack(...) 仅创建一个尚未启动的生成器对象，函数体
#   一行都不会执行，logger.info 自然不会打印，且不会产生任何警告。
# =====================================================================

from __future__ import annotations

import logging

from proto.agent_pb2 import AgeBleDevice, StartScanCommand, StopScanCommand, DeviceDiscoveredEvent, DeviceEvent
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

    def scan_ack(self, scan_id: str) -> DeviceEvent:
        """输出扫描回执日志，并构造已发现设备的 protobuf 列表。

        从 manager_ble.devices 取 BLEDevice，从 manager_ble.advertisements
        按同一 MAC 地址取对应的 AdvertisementData，不存在广播数据时安全降级。

        Args:
            scan_id: 扫描任务 ID，来自 StartScanCommand.scan_id。

        Returns:
            由已发现设备转换得到的 AgeBleDevice 列表。
        """
        logger.info("Scan ACK for scan ID: %s", scan_id)

        device_discovered_event = DeviceDiscoveredEvent()
        device_discovered_event.devices: list[AgeBleDevice] = []

        # devices 的值是 BLEDevice（不是 (device, adv) 元组），
        # 广播数据需通过同一地址从 advertisements 中单独获取
        for address, device in manager_ble.devices.items():
            adv = manager_ble.advertisements.get(address)

            device_ack = AgeBleDevice()
            # 按项目约定：device_id 在 Agent 范围内等于 BLE 地址
            device_ack.device_id = address
            device_ack.address = address
            device_ack.name = device.name or ""
            device_ack.connected = address in manager_ble.connected_addresses

            if adv is not None:
                # RSSI / 广播字段均来自 AdvertisementData，BLEDevice 上不存在
                device_ack.rssi = adv.rssi or 0

                # optional 字段仅在有值时赋值，避免写入 None 触发 protobuf 异常
                if adv.tx_power is not None:
                    device_ack.tx_power = adv.tx_power
                if adv.local_name is not None:
                    device_ack.local_name = adv.local_name

                device_ack.service_uuids.extend(adv.service_uuids or [])
                device_ack.manufacturer_data.update(
                    adv.manufacturer_data or {}
                )
                device_ack.service_data.update(adv.service_data or {})

            device_discovered_event.devices.append(device_ack)

        device_event = DeviceEvent()
        device_event.scan_id = scan_id
        device_event.devices.CopyFrom(device_discovered_event)

        return device_event


handle = CommandScanHandler()
