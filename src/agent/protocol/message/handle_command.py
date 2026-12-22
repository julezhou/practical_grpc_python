# =====================================================================
# handle_command.py —— 下行命令统一分发入口
# ---------------------------------------------------------------------
# 职责：
#   1. 校验命令是否过期（expires_at），过期直接拒绝；
#   2. 发送 CommandAck（ACCEPTED / REJECTED）；
#   3. 按 AgentCommand.action oneof 分发给具体处理器；
#   4. 统一发送 CommandResult（SUCCEEDED / FAILED），保证每条命令
#      都有完整生命周期回执，便于 Java 端跟踪与 Web 端展示。
# =====================================================================

from __future__ import annotations

import logging
from datetime import datetime, timezone

from proto.agent_pb2 import (
    AgentMessage,
    CommandAckStatus,
    CommandExecutionStatus,
    ErrorCode,
)

from agent.protocol.message.command.handle_command_scan import handle as scan_handle
from agent.protocol.message.command.handle_command_connect import handle as connect_handle
from agent.protocol.message.command.handle_command_characteristic import (
    handle as characteristic_handle,
)
from agent.protocol.message.command.handle_command_notify import handle as notify_handle
from agent.protocol.message.command_reply import make_error, send_ack, send_result

logger = logging.getLogger(__name__)


class CommandHandler:
    """AgentCommand 分发器。"""

    async def command(self, message: AgentMessage) -> None:
        """处理一条 AgentCommand 并回执 ACK / RESULT。"""
        cmd = message.command
        command_id = cmd.command_id

        expires_at = cmd.expires_at.ToDatetime(tzinfo=timezone.utc)
        logger.info(
            "[MQTT已收到指令] command_id=%s expires_at=%s priority=%s",
            command_id,
            expires_at,
            cmd.priority,
        )

        # 命令已设置过期时间且已过期时，拒绝执行（未设置时为 1970-01-01，跳过校验）
        has_expiry = cmd.expires_at.seconds != 0 or cmd.expires_at.nanos != 0
        if has_expiry and expires_at <= datetime.now(timezone.utc):
            error = make_error(
                f"命令 {command_id} 已过期",
                ErrorCode.ERROR_CODE_COMMAND_EXPIRED,
            )
            send_ack(command_id, CommandAckStatus.COMMAND_ACK_STATUS_REJECTED, error)
            send_result(command_id, CommandExecutionStatus.COMMAND_EXECUTION_STATUS_FAILED, error)
            logger.warning("命令已过期，拒绝执行：%s", command_id)
            return

        # 命令已接收，先回 ACK，再执行
        send_ack(command_id, CommandAckStatus.COMMAND_ACK_STATUS_ACCEPTED)
        started_at = datetime.now(timezone.utc)

        action_type = cmd.WhichOneof("action")
        # 处理器可返回 (result_field, result_body) 携带具体执行结果
        result_field = None
        result_body = None
        try:
            if action_type == "start_scan":
                await scan_handle.start_scan(cmd.start_scan)
            elif action_type == "stop_scan":
                # 修正：停止扫描必须路由到 stop_scan，不能误调 start_scan
                await scan_handle.stop_scan(cmd.stop_scan)
            elif action_type == "connect_device":
                result_field, result_body = await connect_handle.connect_device(cmd.connect_device)
            elif action_type == "disconnect_device":
                result_field, result_body = await connect_handle.disconnect_device(cmd.disconnect_device)
            elif action_type == "read_characteristic":
                result_field, result_body = await characteristic_handle.read_characteristic(cmd.read_characteristic)
            elif action_type == "write_characteristic":
                result_field, result_body = await characteristic_handle.write_characteristic(cmd.write_characteristic)
            elif action_type == "start_notify":
                await notify_handle.start_notify(cmd.start_notify)
            elif action_type == "stop_notify":
                await notify_handle.stop_notify(cmd.stop_notify)
            else:
                error = make_error(
                    f"未知指令类型：{action_type}",
                    ErrorCode.ERROR_CODE_UNSUPPORTED_OPERATION,
                )
                send_result(
                    command_id,
                    CommandExecutionStatus.COMMAND_EXECUTION_STATUS_FAILED,
                    error,
                    started_at=started_at,
                )
                logger.warning("未知指令: %s", action_type)
                return
        except Exception as exc:
            error = make_error(str(exc), ErrorCode.ERROR_CODE_INTERNAL_ERROR)
            send_result(
                command_id,
                CommandExecutionStatus.COMMAND_EXECUTION_STATUS_FAILED,
                error,
                started_at=started_at,
            )
            logger.exception("命令执行失败：command_id=%s action=%s", command_id, action_type)
            return

        send_result(
            command_id,
            CommandExecutionStatus.COMMAND_EXECUTION_STATUS_SUCCEEDED,
            result_field=result_field,
            result_body=result_body,
            started_at=started_at,
        )


handle = CommandHandler()
