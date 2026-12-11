# =====================================================================
# 蓝牙领域事件 → 协议消息 → MQTT 上行 的桥接器
# ---------------------------------------------------------------------
# 调用链：
#   BluetoothManager.events (EventBus)
#       → EventBridge.on_bluetooth_event
#           → protocol.converters 组装 ScanEvent / DeviceEvent
#               → EnvelopeBuilder.build_* 封装 AgentMessage
#                   → MqttTransport.publish_message
#
# 该模块是“蓝牙层事件”与“协议上行消息”之间唯一的翻译点，
# 蓝牙层不认识 proto，协议层不认识 bleak。
# =====================================================================

from __future__ import annotations

import logging
from typing import Any, Optional

from proto.generated import agent_pb2

from main.core.errors import to_error_info
from main.protocol import converters
from main.protocol.envelope import EnvelopeBuilder

logger = logging.getLogger(__name__)


class EventBridge:
    """把 BluetoothEvent 转换为 AgentMessage 并经 MQTT 发出"""

    def __init__(self, builder: EnvelopeBuilder, publish_func) -> None:
        """
        :param builder: AgentMessage 信封构建器
        :param publish_func: 发布函数，签名为 (payload: bytes) -> bool
        """
        self.builder = builder
        self.publish = publish_func

    # ------------------------------------------------------------------
    # 总线入口
    # ------------------------------------------------------------------

    def on_bluetooth_event(self, event: Any) -> None:
        """
        EventBus 订阅回调（可能来自蓝牙事件循环线程）。
        只做“转换 + 发布”，不做耗时 IO。
        """
        try:
            message = self._convert(event)
            if message is None:
                return
            self.publish(message.SerializeToString())
        except Exception:
            logger.exception("蓝牙事件上行失败: %s", getattr(event, "event", "?"))

    # ------------------------------------------------------------------
    # 事件路由
    # ------------------------------------------------------------------

    def _convert(self, event: Any):
        """按事件名分发到具体转换逻辑；无需上行的事件返回 None"""
        name = getattr(event, "event", "")
        scan_id = getattr(event, "scan_id", "") or ""
        data = getattr(event, "data", None)

        # ---------- 扫描生命周期 ----------
        if name == "scan_started":
            adapter_id = "default"
            started_at = None
            if isinstance(data, dict):
                adapter_id = data.get("adapter_id", "default")
                started_at = data.get("started_at")
            body = converters.build_scan_event(
                scan_id,
                kind="started",
                adapter_id=adapter_id,
                started_at=started_at,
            )
            return self.builder.build_scan_event(body)

        if name == "scan_progress":
            count = 0
            if isinstance(data, dict):
                count = int(data.get("discovered_count", 0))
            body = converters.build_scan_event(scan_id, kind="progress", discovered_count=count)
            return self.builder.build_scan_event(body)

        if name == "scan_completed":
            count = 0
            started_at = None
            finished_at = None
            if isinstance(data, dict):
                count = int(data.get("discovered_count", 0))
                started_at = data.get("started_at")
                finished_at = data.get("finished_at")
            body = converters.build_scan_event(
                scan_id,
                kind="completed",
                discovered_count=count,
                started_at=started_at,
                finished_at=finished_at,
            )
            return self.builder.build_scan_event(body)

        if name == "scan_failed":
            error_info = None
            failed_at = None
            if isinstance(data, dict):
                raw = data.get("error")
                if raw is not None:
                    error_info = to_error_info(raw)
                failed_at = data.get("failed_at")
            body = converters.build_scan_event(
                scan_id,
                kind="failed",
                failed_error=error_info,
                finished_at=failed_at,
            )
            return self.builder.build_scan_event(body)

        # ---------- 设备发现 / 更新 ----------
        if name == "device_discovered":
            if not isinstance(data, dict):
                return None
            body = converters.build_device_discovered(scan_id, data)
            return self.builder.build_device_event(body)

        if name == "device_updated":
            if not isinstance(data, dict):
                return None
            device_record = data.get("device") or {}
            changed = data.get("changed_fields") or []
            body = converters.build_device_updated(scan_id, device_record, changed)
            return self.builder.build_device_event(body)

        # ---------- 连接 / 断开 ----------
        if name in ("device_connected", "reconnect_succeeded"):
            device_id = event.address or ""
            connected_at = None
            if isinstance(data, dict):
                device_id = data.get("device_id") or device_id
            body = converters.build_device_connected(scan_id, device_id, connected_at)
            return self.builder.build_device_event(body)

        if name in ("device_disconnected", "reconnect_exhausted"):
            device_id = event.address or ""
            reason = event.message or ""
            if isinstance(data, dict):
                device_id = data.get("device_id") or device_id
                reason = data.get("last_error") or reason
            body = converters.build_device_disconnected(scan_id, device_id, reason=reason)
            return self.builder.build_device_event(body)

        # ---------- 通知 ----------
        if name == "notification":
            if not isinstance(data, dict):
                return None
            body = converters.build_device_notification(
                scan_id,
                device_id=data.get("device_id") or event.address or "",
                service_uuid=str(data.get("service_uuid", "")),
                characteristic_uuid=str(data.get("characteristic_uuid", "")),
                data=bytes(data.get("data") or b""),
            )
            return self.builder.build_device_event(body)

        # ---------- 其它（data_written / reconnect_started 等）不强制上行 ----------
        logger.debug("事件无需上行: %s", name)
        return None
