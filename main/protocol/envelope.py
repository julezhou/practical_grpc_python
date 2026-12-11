# =====================================================================
# AgentMessage 信封构建 / 解析
# ---------------------------------------------------------------------
# 职责：
#   1. 按 agent.proto 的 AgentMessage 统一信封封装上行消息
#   2. 解析下行 AgentMessage 二进制负载
#   3. 维护协议版本、消息 ID、会话代数等公共字段
#
# 与 Java 的约定：
#   - MQTT Payload = AgentMessage.SerializeToString() 的二进制
#   - 上行主题 agent/{tenant_id}/{agent_id}/up
#   - 下行主题 agent/{tenant_id}/{agent_id}/down
# =====================================================================

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from google.protobuf.timestamp_pb2 import Timestamp

from proto.generated import agent_pb2


# 当前协议版本，与 agent.proto 注释保持一致
PROTOCOL_VERSION = "1.0"


def now_timestamp() -> Timestamp:
    """生成当前 UTC 时间的 protobuf Timestamp"""
    ts = Timestamp()
    ts.FromDatetime(datetime.now(timezone.utc))
    return ts


def datetime_to_timestamp(value: Optional[datetime]) -> Optional[Timestamp]:
    """datetime → protobuf Timestamp；None 原样返回"""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    ts = Timestamp()
    ts.FromDatetime(value)
    return ts


def timestamp_to_datetime(value: Optional[Timestamp]) -> Optional[datetime]:
    """protobuf Timestamp → datetime；None / 未设置返回 None"""
    if value is None:
        return None
    seconds = getattr(value, "seconds", 0)
    nanos = getattr(value, "nanos", 0)
    if seconds == 0 and nanos == 0:
        return None
    return datetime.fromtimestamp(seconds + nanos / 1e9, tz=timezone.utc)


class EnvelopeBuilder:
    """
    AgentMessage 信封构建器。

    所有上行消息（hello / heartbeat / command_ack / command_result /
    device_event / scan_event / status_report）统一走 build()，
    保证 protocol_version / message_id / tenant_id / agent_id / sent_at
    等公共字段格式一致。
    """

    def __init__(self, tenant_id: str, agent_id: str) -> None:
        self.tenant_id = tenant_id
        self.agent_id = agent_id
        # 会话代数：收到 Welcome / HeartbeatAck 后由业务层更新
        self.session_generation: int = 0

    # ------------------------------------------------------------------
    # 公共信封
    # ------------------------------------------------------------------

    def build(
        self,
        *,
        correlation_id: str = "",
        session_generation: Optional[int] = None,
        **body_kwargs,
    ) -> agent_pb2.AgentMessage:
        """
        构建一条完整的 AgentMessage。

        :param correlation_id: 关联消息 ID（命令 ACK / 结果填 command_id）
        :param session_generation: 覆盖当前会话代数（默认用 self.session_generation）
        :param body_kwargs: oneof body，例如 hello=... / heartbeat=...，只能传一个
        """
        if len(body_kwargs) != 1:
            raise ValueError(f"AgentMessage.body 必须且只能设置一种类型，收到: {list(body_kwargs)}")

        message = agent_pb2.AgentMessage(
            protocol_version=PROTOCOL_VERSION,
            message_id=str(uuid.uuid4()),
            tenant_id=self.tenant_id,
            agent_id=self.agent_id,
            session_generation=(
                self.session_generation if session_generation is None else session_generation
            ),
            sent_at=now_timestamp(),
            correlation_id=correlation_id,
        )

        # 动态设置 oneof 字段（hello= / heartbeat= / command_ack= ...）
        field_name, field_value = next(iter(body_kwargs.items()))
        getattr(message, field_name).CopyFrom(field_value)
        return message

    # ------------------------------------------------------------------
    # 各类上行消息
    # ------------------------------------------------------------------

    def build_hello(self, hello: agent_pb2.AgentHello) -> agent_pb2.AgentMessage:
        """Agent 上线握手"""
        return self.build(hello=hello)

    def build_heartbeat(self, heartbeat: agent_pb2.AgentHeartbeat) -> agent_pb2.AgentMessage:
        """Agent 心跳"""
        return self.build(heartbeat=heartbeat)

    def build_command_ack(self, ack: agent_pb2.CommandAck) -> agent_pb2.AgentMessage:
        """命令接收确认；correlation_id = command_id"""
        return self.build(correlation_id=ack.command_id, command_ack=ack)

    def build_command_result(self, result: agent_pb2.CommandResult) -> agent_pb2.AgentMessage:
        """命令执行结果；correlation_id = command_id"""
        return self.build(correlation_id=result.command_id, command_result=result)

    def build_device_event(self, event: agent_pb2.DeviceEvent) -> agent_pb2.AgentMessage:
        """蓝牙设备事件（发现 / 更新 / 连接 / 断开 / 通知）"""
        return self.build(device_event=event)

    def build_scan_event(self, event: agent_pb2.ScanEvent) -> agent_pb2.AgentMessage:
        """扫描生命周期事件"""
        return self.build(scan_event=event)

    def build_status_report(self, report: agent_pb2.AgentStatusReport) -> agent_pb2.AgentMessage:
        """Agent 状态报告"""
        return self.build(status_report=report)


# =====================================================================
# 下行解析
# =====================================================================

def parse_downlink(payload: bytes) -> agent_pb2.AgentMessage:
    """
    解析下行 MQTT 负载为 AgentMessage。

    :param payload: MQTT 消息体（AgentMessage 二进制）
    :raises agent_pb2.ErrorInfo 语义: 解析失败抛 ValueError，由上层记日志丢弃
    """
    if not payload:
        raise ValueError("MQTT 负载为空，无法解析 AgentMessage")

    message = agent_pb2.AgentMessage()
    message.ParseFromString(payload)
    return message


def body_type_name(message: agent_pb2.AgentMessage) -> str:
    """返回 oneof body 的字段名（hello / command / notice ...），未设置返回空串"""
    return message.WhichOneof("body") or ""
