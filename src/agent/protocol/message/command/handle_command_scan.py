# =====================================================================
# handle_command_scan.py —— 扫描命令处理与设备发现上报
# ---------------------------------------------------------------------
# 职责：
#   1. start_scan：发起 BLE 扫描，按条件过滤后经 MQTT 上报发现设备；
#   2. stop_scan ：取消运行中的扫描任务；
#   3. scan_ack  ：构造 DeviceEvent 并封装为 AgentMessage 上行发布；
#   4. 发送 ScanEvent 生命周期事件（started / completed / failed）。
#
# 数据结构约定（与 manager_ble 保持一致）：
#   - manager_ble.devices        : dict[str, BLEDevice]
#   - manager_ble.advertisements : dict[str, AdvertisementData]
#   - discover_scan 返回本次扫描的 dict[str, tuple[BLEDevice, AdvertisementData]]
#
# 协议结构（agent.proto）：
#   AgentMessage.device_event（body oneof）= DeviceEvent
#   DeviceEvent.devices（event oneof）     = DeviceDiscoveredEvent
#   DeviceDiscoveredEvent.devices          = repeated AgeBleDevice
#   注意：protobuf repeated 字段不可直接赋值，只能 append / extend；
#   CopyFrom 要求两侧为同一消息类型，必须逐层 CopyFrom。
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from proto.agent_pb2 import (
    AgeBleDevice,
    AgentMessage,
    DeviceDiscoveredEvent,
    DeviceEvent,
    ScanCompletedEvent,
    ScanEvent,
    ScanFailedEvent,
    ScanStartedEvent,
    StartScanCommand,
    StopScanCommand,
)

from agent.bluetooth.mac_utils import format_mac
from agent.bluetooth.manager_ble import manager_ble
from agent.protocol.agent_message import build_base
from agent.protocol.message.command_reply import make_error
from agent.transport.mqtt_sender import sender

logger = logging.getLogger(__name__)

ScanResult = dict[str, tuple[BLEDevice, Optional[AdvertisementData]]]


def _normalize_mac(mac: str) -> str:
    """标准化 MAC 地址（忽略大小写与分隔符），用于精准匹配。"""
    return (mac or "").replace(":", "").replace("-", "").upper()


class CommandScanHandler:
    """扫描类命令处理器。"""

    def __init__(self) -> None:
        # 正在运行的扫描任务：scan_id -> asyncio.Task
        self._active_scans: dict[str, asyncio.Task] = {}

    # ------------------------------------------------------------------
    # 命令入口
    # ------------------------------------------------------------------

    async def start_scan(self, message: StartScanCommand) -> None:
        """启动一次蓝牙扫描，并上报扫描事件与发现设备。"""
        scan_id = message.scan_id
        started_at = datetime.now(timezone.utc)

        logger.info(
            "Starting scan... scan_id=%s duration=%s service_uuids=%s "
            "target_mac=%s name_prefix=%s",
            scan_id,
            message.duration_seconds,
            list(message.service_uuids),
            message.target_mac,
            message.name_prefix,
        )

        # 1. 上报扫描开始事件
        self._send_scan_started(scan_id, started_at)

        # 注册当前任务，供 stop_scan 取消
        task = asyncio.current_task()
        if task is not None:
            self._active_scans[scan_id] = task

        try:
            # 2. 执行扫描（duration_seconds 为 0 时使用默认 10 秒）
            duration = message.duration_seconds or 10
            scan_result = await manager_ble.discover_scan(
                duration,
                list(message.service_uuids) or None,
            )

            # 3. 按 target_mac / name_prefix 过滤
            filtered = self._filter_devices(
                scan_result,
                target_mac=message.target_mac,
                name_prefix=message.name_prefix,
            )

            # 4. 构造并上报发现设备事件（scan_ack 内部完成 MQTT 发布）
            self.scan_ack(scan_id, filtered)

            # 5. 上报扫描完成事件
            self._send_scan_completed(scan_id, len(filtered), started_at)
            logger.info(
                "扫描完成 scan_id=%s 发现=%d 上报=%d",
                scan_id,
                len(scan_result),
                len(filtered),
            )
        except asyncio.CancelledError:
            logger.info("扫描已被取消 scan_id=%s", scan_id)
            self._send_scan_completed(scan_id, 0, started_at)
            raise
        except Exception as exc:
            self._send_scan_failed(scan_id, str(exc))
            raise
        finally:
            self._active_scans.pop(scan_id, None)

    async def stop_scan(self, message: StopScanCommand) -> None:
        """停止指定扫描任务。"""
        scan_id = message.scan_id
        logger.info("Stopping scan... scan_id=%s", scan_id)

        task = self._active_scans.get(scan_id)
        if task is not None and not task.done():
            task.cancel()
            return

        # 扫描已结束或不存在时，仍回一条完成事件，避免前端一直等待
        self._send_scan_completed(scan_id, 0, datetime.now(timezone.utc))

    # ------------------------------------------------------------------
    # 设备过滤与事件构造
    # ------------------------------------------------------------------

    @staticmethod
    def _filter_devices(
        scan_result: ScanResult,
        target_mac: str = "",
        name_prefix: str = "",
    ) -> ScanResult:
        """按目标 MAC 与名称前缀过滤本次扫描结果。"""
        if not target_mac and not name_prefix:
            return scan_result

        expected_mac = _normalize_mac(target_mac)
        prefix = (name_prefix or "").lower()

        filtered: ScanResult = {}
        for address, (device, adv) in scan_result.items():
            if expected_mac and _normalize_mac(address) != expected_mac:
                continue

            if prefix:
                names = (
                    (device.name or ""),
                    ((adv.local_name or "") if adv is not None else ""),
                )
                if not any(name.lower().startswith(prefix) for name in names):
                    continue

            filtered[address] = (device, adv)

        return filtered

    def scan_ack(
        self,
        scan_id: str,
        scan_devices: Optional[ScanResult] = None,
    ) -> AgentMessage:
        """构造发现设备事件，封装进 AgentMessage 并发布到 MQTT。

        Args:
            scan_id: 扫描任务 ID，来自 StartScanCommand.scan_id。
            scan_devices: 本次扫描结果；留空时回退到 manager_ble 已登记设备。

        Returns:
            已发布的 AgentMessage 信封；上行通道不可用时返回未发送的信封。
        """
        logger.info("Scan ACK for scan ID: %s", scan_id)

        # 兼容两种来源：本次扫描结果 / manager_ble 历史登记
        if scan_devices is None:
            items = (
                (address, device, manager_ble.advertisements.get(address))
                for address, device in manager_ble.devices.items()
            )
        else:
            items = (
                (address, device, adv)
                for address, (device, adv) in scan_devices.items()
            )

        now = datetime.now(timezone.utc)
        # repeated 字段创建后即为空，直接 append，不可赋值
        device_discovered_event = DeviceDiscoveredEvent()

        for address, device, adv in items:
            mac = format_mac(address)
            device_ack = AgeBleDevice()
            # 按项目约定：device_id 在 Agent 范围内等于 BLE 地址（统一格式避免去重分裂）
            device_ack.device_id = mac
            device_ack.address = mac
            device_ack.name = device.name or ""
            # 实时查询连接池与系统已连接集合，保证已连接设备状态准确
            device_ack.connected = manager_ble.is_connected(mac)
            device_ack.first_seen_at = now
            device_ack.last_seen_at = now

            if adv is not None:
                # RSSI / 广播字段均来自 AdvertisementData，BLEDevice 上不存在
                device_ack.rssi = adv.rssi or 0

                # optional 字段仅在有值时赋值，避免写入 None 触发 protobuf 异常
                if adv.tx_power is not None:
                    device_ack.tx_power = adv.tx_power
                if adv.local_name is not None:
                    device_ack.local_name = adv.local_name

                device_ack.service_uuids.extend(adv.service_uuids or [])
                device_ack.manufacturer_data.update(adv.manufacturer_data or {})
                device_ack.service_data.update(adv.service_data or {})

            logger.info("设备信息 %s", getattr(device, "details", None))
            device_discovered_event.devices.append(device_ack)

        device_event = DeviceEvent()
        device_event.scan_id = scan_id
        device_event.devices.CopyFrom(device_discovered_event)

        # 逐层 CopyFrom：AgentMessage.device_event 是 body oneof 的消息字段
        envelope = build_base(correlation_id=scan_id)
        envelope.device_event.CopyFrom(device_event)

        logger.info("[设备回执] %s", envelope.device_event)
        sender.send(envelope)
        return envelope

    # ------------------------------------------------------------------
    # ScanEvent 生命周期上报
    # ------------------------------------------------------------------

    @staticmethod
    def _send_scan_started(scan_id: str, started_at: datetime) -> None:
        started = ScanStartedEvent()
        started.started_at = started_at
        event = ScanEvent()
        event.scan_id = scan_id
        event.started.CopyFrom(started)
        sender.send_body("scan_event", event, correlation_id=scan_id)

    @staticmethod
    def _send_scan_completed(
        scan_id: str,
        discovered_count: int,
        started_at: datetime,
    ) -> None:
        completed = ScanCompletedEvent()
        completed.discovered_count = discovered_count
        completed.started_at = started_at
        completed.finished_at = datetime.now(timezone.utc)
        event = ScanEvent()
        event.scan_id = scan_id
        event.completed.CopyFrom(completed)
        sender.send_body("scan_event", event, correlation_id=scan_id)

    @staticmethod
    def _send_scan_failed(scan_id: str, reason: str) -> None:
        failed = ScanFailedEvent()
        failed.error.CopyFrom(make_error(reason))
        failed.failed_at = datetime.now(timezone.utc)
        event = ScanEvent()
        event.scan_id = scan_id
        event.failed.CopyFrom(failed)
        sender.send_body("scan_event", event, correlation_id=scan_id)


handle = CommandScanHandler()
