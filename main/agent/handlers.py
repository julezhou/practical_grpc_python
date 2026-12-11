# =====================================================================
# 命令处理器：实现 agent.proto 中 AgentCommand.action 的全部 8 种操作
# ---------------------------------------------------------------------
# 约定：
#   - 每个 handler 是 async 函数，签名为 (ctx, action) -> CommandResult
#   - ctx 是 CommandContext，持有 runtime / manager / builder 等
#   - handler 抛出的异常由 CommandDispatcher 统一转成 FAILED 结果
#   - handler 内部通过 runtime.submit 调用时，本体已在蓝牙事件循环执行，
#     因此直接 await manager 即可，无需再 submit
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from proto.generated import agent_pb2

from main.core.errors import (
    AgentError,
    command_expired,
    device_not_connected,
    device_not_found,
    gatt_failed,
    invalid_argument,
    scan_already_running,
    scan_not_running,
    to_error_info,
)
from main.protocol import converters
from main.protocol.envelope import EnvelopeBuilder

logger = logging.getLogger(__name__)


@dataclass
class CommandContext:
    """命令执行上下文（由 CommandDispatcher 构造并传入 handler）"""

    # 蓝牙管理器（已绑定到蓝牙事件循环）
    manager: Any
    # AgentMessage 信封构建器
    builder: EnvelopeBuilder
    # 上行发布函数
    publish: Callable[[bytes], bool]
    # 命令 ID
    command_id: str
    # 命令过期时间（datetime 或 None）
    expires_at: Any = None


# handler 类型：异步函数 (ctx, action_message) -> CommandResult
Handler = Callable[[CommandContext, Any], Awaitable[agent_pb2.CommandResult]]


# =====================================================================
# 内部工具
# =====================================================================

def _ok_device_result(
    ctx: CommandContext,
    device_id: str,
    connected: bool,
    message: str = "",
    started_at=None,
) -> agent_pb2.CommandResult:
    """构造成功的设备操作结果"""
    return converters.build_device_operation_result(
        ctx.command_id,
        agent_pb2.COMMAND_EXECUTION_STATUS_SUCCEEDED,
        device_id=device_id,
        connected=connected,
        message=message,
        started_at=started_at,
    )


def _fail_result(ctx: CommandContext, exc: Exception, device_id: str = "") -> agent_pb2.CommandResult:
    """构造失败的命令结果（统一错误映射）"""
    error = to_error_info(exc)
    result = agent_pb2.CommandResult(
        command_id=ctx.command_id,
        status=agent_pb2.COMMAND_EXECUTION_STATUS_FAILED,
    )
    result.finished_at.CopyFrom(converters.ts_now())
    result.error.CopyFrom(error)

    # 填充一个空的 device_operation，便于 Java 侧统一解析
    result.device_operation.device_id = device_id
    result.device_operation.connected = False
    result.device_operation.message = error.message
    return result


# =====================================================================
# 1. 开始扫描
# =====================================================================

async def handle_start_scan(ctx: CommandContext, action: agent_pb2.StartScanCommand) -> agent_pb2.CommandResult:
    """
    开始扫描。

    流程：
      1. 启动扫描任务（立即返回）
      2. 扫描过程中的发现/进度/完成由 EventBridge 自动上行
      3. 本 handler 等待扫描结束后返回 CommandResult
      4. 若开启 auto_connect，扫描结束后自动连接信号强度（RSSI）最高的设备
    """
    scan_id = action.scan_id or ctx.command_id
    started_at = converters.ts_now()

    target_mac = action.target_mac or ""
    auto_connect = bool(action.auto_connect)

    try:
        await ctx.manager.start_scan(
            scan_id,
            duration_seconds=action.duration_seconds or None,
            service_uuids=list(action.service_uuids),
            name_prefix=action.name_prefix,
            allow_duplicates=bool(action.allow_duplicates),
            adapter_id=action.adapter_id or "default",
            target_mac=target_mac,
            auto_connect=auto_connect,
        )
    except AgentError:
        raise
    except Exception as exc:
        # 已有扫描在运行 → 映射为 SCAN_ALREADY_RUNNING
        if "正在运行" in str(exc):
            raise scan_already_running(scan_id) from exc
        raise

    # 等待扫描自然结束（stop_scan 会提前结束任务）
    # manager.start_scan 内部已创建后台任务，这里轮询直到扫描结束
    while scan_id in ctx.manager.get_active_scan_ids():
        await asyncio.sleep(0.5)

    # ---------- 自动连接信号最强的设备 ----------
    auto_connected_mac = ""
    if auto_connect:
        devices = ctx.manager.get_scan_result(scan_id)
        if devices:
            # 按 RSSI 降序取信号最强的设备（RSSI 越大信号越强）
            strongest = max(devices, key=lambda d: d.rssi)
            auto_connected_mac = strongest.address or strongest.device_id
            logger.info(
                "扫描结束，自动连接信号最强设备 mac=%s rssi=%s",
                auto_connected_mac,
                strongest.rssi,
            )
            try:
                await ctx.manager.connect_device(
                    auto_connected_mac,
                    auto_subscribe_notifications=False,
                )
            except Exception as exc:
                logger.warning(
                    "自动连接最强设备失败 mac=%s reason=%s", auto_connected_mac, exc
                )
        else:
            logger.info("扫描未发现设备，跳过自动连接 scan_id=%s", scan_id)

    return _ok_device_result(
        ctx,
        device_id=auto_connected_mac,
        connected=bool(auto_connected_mac),
        message=f"扫描完成: {scan_id}",
    )


# =====================================================================
# 2. 停止扫描
# =====================================================================

async def handle_stop_scan(ctx: CommandContext, action: agent_pb2.StopScanCommand) -> agent_pb2.CommandResult:
    """停止指定扫描任务"""
    scan_id = action.scan_id
    if not scan_id:
        raise invalid_argument("stop_scan 缺少 scan_id")

    try:
        await ctx.manager.stop_scan(scan_id)
    except Exception as exc:
        if "未运行" in str(exc):
            raise scan_not_running(scan_id) from exc
        raise

    return _ok_device_result(ctx, device_id="", connected=False, message=f"扫描已停止: {scan_id}")


# =====================================================================
# 3. 连接设备
# =====================================================================

async def handle_connect_device(
    ctx: CommandContext, action: agent_pb2.ConnectDeviceCommand
) -> agent_pb2.CommandResult:
    """连接指定设备"""
    device_id = action.device_id
    if not device_id:
        raise invalid_argument("connect_device 缺少 device_id")

    status = await ctx.manager.connect_device(
        device_id,
        timeout_ms=int(action.timeout_ms or 0),
        auto_subscribe_notifications=bool(action.auto_subscribe_notifications),
    )

    return _ok_device_result(
        ctx,
        device_id=device_id,
        connected=bool(status.get("connected")),
        message="连接成功",
    )


# =====================================================================
# 4. 断开设备
# =====================================================================

async def handle_disconnect_device(
    ctx: CommandContext, action: agent_pb2.DisconnectDeviceCommand
) -> agent_pb2.CommandResult:
    """断开指定设备"""
    device_id = action.device_id
    if not device_id:
        raise invalid_argument("disconnect_device 缺少 device_id")

    status = await ctx.manager.disconnect_device(device_id)
    return _ok_device_result(
        ctx,
        device_id=device_id,
        connected=bool(status.get("connected")),
        message="已断开连接",
    )


# =====================================================================
# 5. 读取特征值
# =====================================================================

async def handle_read_characteristic(
    ctx: CommandContext, action: agent_pb2.ReadCharacteristicCommand
) -> agent_pb2.CommandResult:
    """读取 GATT 特征值"""
    device_id = action.device_id
    service_uuid = action.service_uuid
    char_uuid = action.characteristic_uuid

    if not device_id or not char_uuid:
        raise invalid_argument("read_characteristic 缺少 device_id 或 characteristic_uuid")

    if not ctx.manager.is_connected(device_id):
        raise device_not_connected(device_id)

    try:
        data = await ctx.manager.read_characteristic(
            device_id,
            char_uuid,
            service_uuid=service_uuid,
        )
    except AgentError:
        raise
    except Exception as exc:
        raise gatt_failed(f"读取特征值失败: {exc}", device_id=device_id) from exc

    return converters.build_characteristic_read_result(
        ctx.command_id,
        agent_pb2.COMMAND_EXECUTION_STATUS_SUCCEEDED,
        device_id=device_id,
        service_uuid=service_uuid,
        characteristic_uuid=char_uuid,
        data=data,
    )


# =====================================================================
# 6. 写入特征值
# =====================================================================

async def handle_write_characteristic(
    ctx: CommandContext, action: agent_pb2.WriteCharacteristicCommand
) -> agent_pb2.CommandResult:
    """写入 GATT 特征值"""
    device_id = action.device_id
    service_uuid = action.service_uuid
    char_uuid = action.characteristic_uuid
    data = bytes(action.data)

    if not device_id or not char_uuid:
        raise invalid_argument("write_characteristic 缺少 device_id 或 characteristic_uuid")

    if not ctx.manager.is_connected(device_id):
        raise device_not_connected(device_id)

    try:
        written = await ctx.manager.write_characteristic(
            device_id,
            char_uuid,
            data,
            with_response=bool(action.with_response),
            service_uuid=service_uuid,
        )
    except AgentError:
        raise
    except Exception as exc:
        raise gatt_failed(f"写入特征值失败: {exc}", device_id=device_id) from exc

    return converters.build_characteristic_write_result(
        ctx.command_id,
        agent_pb2.COMMAND_EXECUTION_STATUS_SUCCEEDED,
        device_id=device_id,
        service_uuid=service_uuid,
        characteristic_uuid=char_uuid,
        bytes_written=written,
    )


# =====================================================================
# 7. 开启通知
# =====================================================================

async def handle_start_notify(
    ctx: CommandContext, action: agent_pb2.StartNotifyCommand
) -> agent_pb2.CommandResult:
    """订阅特征值通知；后续数据经 DeviceNotificationEvent 上行"""
    device_id = action.device_id
    service_uuid = action.service_uuid
    char_uuid = action.characteristic_uuid

    if not device_id or not char_uuid:
        raise invalid_argument("start_notify 缺少 device_id 或 characteristic_uuid")

    if not ctx.manager.is_connected(device_id):
        raise device_not_connected(device_id)

    # 通知回调：转成 notification 事件上行（由 EventBridge 处理）
    def on_notify(sender, data: bytes) -> None:
        ctx.manager.events.publish(
            _make_notification_event(device_id, service_uuid, char_uuid, data)
        )

    try:
        await ctx.manager.start_notify(
            device_id,
            char_uuid,
            on_notify,
            service_uuid=service_uuid,
        )
    except AgentError:
        raise
    except Exception as exc:
        raise gatt_failed(f"订阅通知失败: {exc}", device_id=device_id) from exc

    return _ok_device_result(ctx, device_id=device_id, connected=True, message="已开启通知")


# =====================================================================
# 8. 停止通知
# =====================================================================

async def handle_stop_notify(
    ctx: CommandContext, action: agent_pb2.StopNotifyCommand
) -> agent_pb2.CommandResult:
    """取消订阅特征值通知"""
    device_id = action.device_id
    char_uuid = action.characteristic_uuid

    if not device_id or not char_uuid:
        raise invalid_argument("stop_notify 缺少 device_id 或 characteristic_uuid")

    if not ctx.manager.is_connected(device_id):
        raise device_not_connected(device_id)

    try:
        await ctx.manager.stop_notify(device_id, char_uuid)
    except AgentError:
        raise
    except Exception as exc:
        raise gatt_failed(f"取消通知失败: {exc}", device_id=device_id) from exc

    return _ok_device_result(ctx, device_id=device_id, connected=True, message="已停止通知")


# =====================================================================
# 内部：构造 notification 领域事件
# =====================================================================

def _make_notification_event(
    device_id: str,
    service_uuid: str,
    characteristic_uuid: str,
    data: bytes,
):
    """创建 BluetoothEvent(notification)，供 EventBridge 转成 DeviceEvent"""
    from main.bluetooth.events import BluetoothEvent
    from main.bluetooth.models import utc_now

    return BluetoothEvent(
        event="notification",
        address=device_id,
        data={
            "device_id": device_id,
            "service_uuid": service_uuid,
            "characteristic_uuid": characteristic_uuid,
            "data": bytes(data),
        },
        message="收到设备通知",
        timestamp=utc_now(),
    )


# =====================================================================
# handler 注册表（action 字段名 → 处理函数）
# =====================================================================

HANDLERS: dict[str, Handler] = {
    "start_scan": handle_start_scan,
    "stop_scan": handle_stop_scan,
    "connect_device": handle_connect_device,
    "disconnect_device": handle_disconnect_device,
    "read_characteristic": handle_read_characteristic,
    "write_characteristic": handle_write_characteristic,
    "start_notify": handle_start_notify,
    "stop_notify": handle_stop_notify,
}
