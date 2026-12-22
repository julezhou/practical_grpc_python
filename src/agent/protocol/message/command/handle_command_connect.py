# =====================================================================
# handle_command_connect.py —— 蓝牙连接 / 断开命令处理
# ---------------------------------------------------------------------
# 职责：
#   1. connect_device：必要时先扫描定位设备，建立连接并上报
#      DeviceEvent(connected)，返回 DeviceOperationResult；
#   2. disconnect_device：断开连接并上报 DeviceEvent(disconnected)。
#
# 约定：
#   ConnectDeviceCommand.device_id 在 Agent 范围内等于 BLE MAC 地址。
# =====================================================================

from __future__ import annotations

import logging
from datetime import datetime, timezone

from proto.agent_pb2 import (
    ConnectDeviceCommand,
    DeviceConnectedEvent,
    DeviceDisconnectedEvent,
    DeviceEvent,
    DeviceOperationResult,
    DisconnectDeviceCommand,
)

from agent.bluetooth.connect_ble import connect_ble
from agent.bluetooth.mac_utils import format_mac, normalize_mac
from agent.bluetooth.manager_ble import manager_ble
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)


class CommandConnectHandler:
    """连接类命令处理器。"""

    async def connect_device(self, message: ConnectDeviceCommand):
        """连接指定设备，返回 (result_field, result_body) 供上层回执。"""
        raw_address = message.device_id
        if not normalize_mac(raw_address):
            raise ValueError(
                f"device_id 必须是 BLE MAC 地址，当前收到：{raw_address}"
                "（若来自预设设备请先在设备管理中绑定 MAC）"
            )
        address = format_mac(raw_address)

        # 若设备尚未在扫描池中，先做一次扫描定位
        known = {normalize_mac(a) for a in manager_ble.devices}
        if normalize_mac(address) not in known:
            logger.info("设备 %s 不在扫描池，先发起定位扫描", address)
            await manager_ble.discover_scan(timeout=5)

        ok, detail = await connect_ble.connect_device(address)
        if not ok:
            raise RuntimeError(detail)

        # 上报连接事件（Java 端将其转为 WebSocket device_connected）
        connected = DeviceConnectedEvent()
        connected.device_id = address
        connected.connected_at = datetime.now(timezone.utc)
        event = DeviceEvent()
        event.connected.CopyFrom(connected)
        sender.send_body("device_event", event, correlation_id=address)

        if message.auto_subscribe_notifications:
            # 具体通知订阅由 start_notify 命令完成，此处仅记录意图
            logger.info("设备 %s 请求连接后自动订阅通知", address)

        result = DeviceOperationResult()
        result.device_id = address
        result.connected = True
        result.message = detail
        return "device_operation", result

    async def disconnect_device(self, message: DisconnectDeviceCommand):
        """断开指定设备，返回 (result_field, result_body) 供上层回执。"""
        raw_address = message.device_id
        if not normalize_mac(raw_address):
            raise ValueError(f"device_id 必须是 BLE MAC 地址，当前收到：{raw_address}")
        address = format_mac(raw_address)

        ok, detail = await connect_ble.disconnect_device(address)
        if not ok:
            raise RuntimeError(detail)

        # 上报断开事件
        disconnected = DeviceDisconnectedEvent()
        disconnected.device_id = address
        disconnected.disconnected_at = datetime.now(timezone.utc)
        event = DeviceEvent()
        event.disconnected.CopyFrom(disconnected)
        sender.send_body("device_event", event, correlation_id=address)

        result = DeviceOperationResult()
        result.device_id = address
        result.connected = False
        result.message = detail
        return "device_operation", result


handle = CommandConnectHandler()
