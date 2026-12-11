# =====================================================================
# 命令调度器
# ---------------------------------------------------------------------
# 职责：
#   1. 接收 AgentCommand（来自 AgentService 下行入口）
#   2. 校验过期 / 去重，发送 CommandAck
#   3. 把具体 action 路由到 handlers.HANDLERS
#   4. 执行完成后发送 CommandResult（成功或失败）
#
# 执行模型：
#   - 校验与 ACK 在 MQTT 回调线程同步完成（必须快）
#   - 实际业务提交到 BluetoothRuntime 事件循环异步执行
#   - 结果通过 publish 回调发送（paho publish 线程安全）
# =====================================================================

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Any, Optional

from proto.generated import agent_pb2

from main.agent.handlers import HANDLERS, CommandContext
from main.core.errors import (
    command_duplicate,
    command_expired,
    to_error_info,
    unsupported,
)
from main.protocol import converters
from main.protocol.envelope import EnvelopeBuilder, timestamp_to_datetime

logger = logging.getLogger(__name__)

# 命令 ID 去重窗口大小（超过后淘汰最旧的）
_MAX_SEEN_COMMANDS = 512


class CommandDispatcher:
    """AgentCommand → CommandAck / CommandResult 的完整调度"""

    def __init__(
        self,
        *,
        builder: EnvelopeBuilder,
        publish_func,
        runtime,
        manager,
    ) -> None:
        """
        :param builder: AgentMessage 信封构建器
        :param publish_func: 上行发布 (payload: bytes) -> bool
        :param runtime: BluetoothRuntime（submit 协程到蓝牙事件循环）
        :param manager: BluetoothManager
        """
        self.builder = builder
        self.publish = publish_func
        self.runtime = runtime
        self.manager = manager

        # 已处理命令 ID 集合（按插入顺序淘汰）
        self._seen_command_ids: list[str] = []
        self._seen_set: set[str] = set()
        self._lock = threading.Lock()

    # ==================================================================
    # 主入口
    # ==================================================================

    def dispatch(self, command: agent_pb2.AgentCommand) -> None:
        """
        处理一条 AgentCommand。

        流程：
          1. 去重 / 过期校验 → 不通过则 REJECTED ACK 后返回
          2. 发送 ACCEPTED ACK
          3. 提交 handler 到蓝牙事件循环
          4. handler 结束后发送 CommandResult
        """
        command_id = command.command_id or ""

        # ---------- 重复命令 ----------
        if command_id and self._is_duplicate(command_id):
            logger.warning("忽略重复命令: %s", command_id)
            self._send_ack(
                command_id,
                agent_pb2.COMMAND_ACK_STATUS_DUPLICATE,
                error=command_duplicate(command_id).to_error_info(),
            )
            return

        # ---------- 过期命令 ----------
        expires_at = timestamp_to_datetime(command.expires_at)
        if expires_at is not None and expires_at < datetime.now(timezone.utc):
            logger.warning("拒绝过期命令: %s expires_at=%s", command_id, expires_at)
            self._send_ack(
                command_id,
                agent_pb2.COMMAND_ACK_STATUS_REJECTED,
                error=command_expired(command_id).to_error_info(),
            )
            return

        # ---------- 解析 action ----------
        action_name = command.WhichOneof("action") or ""
        handler = HANDLERS.get(action_name)

        if handler is None:
            logger.error("不支持的命令类型: %s", action_name or "(空)")
            self._send_ack(
                command_id,
                agent_pb2.COMMAND_ACK_STATUS_REJECTED,
                error=unsupported(f"不支持的命令类型: {action_name or '(空)'}").to_error_info(),
            )
            return

        # 标记已接收
        self._remember(command_id)

        # ---------- 接收确认 ----------
        self._send_ack(command_id, agent_pb2.COMMAND_ACK_STATUS_ACCEPTED)

        # ---------- 异步执行 ----------
        action_msg = getattr(command, action_name)
        ctx = CommandContext(
            manager=self.manager,
            builder=self.builder,
            publish=self.publish,
            command_id=command_id,
            expires_at=expires_at,
        )

        self._submit_handler(handler, ctx, action_msg, action_name)

    # ==================================================================
    # 执行与结果
    # ==================================================================

    def _submit_handler(self, handler, ctx: CommandContext, action_msg, action_name: str) -> None:
        """把 handler 提交到蓝牙事件循环执行"""

        async def _run() -> None:
            started_at = converters.ts_now()
            try:
                result = await handler(ctx, action_msg)
                if result.started_at.seconds == 0:
                    result.started_at.CopyFrom(started_at)
                if result.finished_at.seconds == 0:
                    result.finished_at.CopyFrom(converters.ts_now())
            except Exception as exc:
                from main.agent.handlers import _fail_result
                from main.core.errors import AgentError

                # 业务可预期错误（如扫描未运行）只记 WARNING，不打堆栈
                if isinstance(exc, AgentError):
                    logger.warning(
                        "命令业务失败 command_id=%s action=%s reason=%s",
                        ctx.command_id,
                        action_name,
                        exc.message,
                    )
                else:
                    logger.exception(
                        "命令执行失败: %s action=%s", ctx.command_id, action_name
                    )
                result = _fail_result(ctx, exc)

            self.publish(self.builder.build_command_result(result).SerializeToString())
            logger.info(
                "命令已完成 command_id=%s action=%s status=%s",
                ctx.command_id,
                action_name,
                result.status,
            )

        try:
            self.runtime.submit_soon(_run())
        except Exception:
            logger.exception("提交命令任务失败: %s", ctx.command_id)

    def _send_ack(
        self,
        command_id: str,
        status: "agent_pb2.CommandAckStatus.ValueType",
        error: Optional[agent_pb2.ErrorInfo] = None,
    ) -> None:
        """发送 CommandAck"""
        ack = agent_pb2.CommandAck(command_id=command_id, status=status)
        ack.received_at.CopyFrom(converters.ts_now())
        if error is not None:
            ack.error.CopyFrom(error)

        self.publish(self.builder.build_command_ack(ack).SerializeToString())

    # ==================================================================
    # 去重
    # ==================================================================

    def _is_duplicate(self, command_id: str) -> bool:
        with self._lock:
            return command_id in self._seen_set

    def _remember(self, command_id: str) -> None:
        if not command_id:
            return
        with self._lock:
            if command_id in self._seen_set:
                return
            self._seen_set.add(command_id)
            self._seen_command_ids.append(command_id)
            # 淘汰最旧的
            while len(self._seen_command_ids) > _MAX_SEEN_COMMANDS:
                old = self._seen_command_ids.pop(0)
                self._seen_set.discard(old)
