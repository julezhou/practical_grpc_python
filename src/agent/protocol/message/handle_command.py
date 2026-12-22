# 处理命令
import logging
from datetime import timezone

from proto.agent_pb2 import AgentMessage
from google.protobuf.timestamp_pb2 import Timestamp
from agent.protocol.message.command.handle_command_scan import handle as scan_handle
from agent.protocol.message.command.handle_command_connect import handle as connect_handle
from agent.protocol.message.command.handle_command_characteristic import handle as characteristic_handle
from agent.protocol.message.command.handle_command_notify import handle as notify_handle

logger = logging.getLogger(__name__)


class CommandHandler:
    def __init__(self):
        pass

    async def command(self, message: AgentMessage):
        command = message.command
        ts = command.expires_at.ToDatetime(tzinfo=timezone.utc)
        logger.info(f"\n[MQTT已收到指令]: \n"
                    f"\t\t命令唯一：{command.command_id}\n"
                    f"\t\t命令过期时间：{ts}\n"
                    f"\t\t命令优先级：{command.priority}")
        action_type = command.WhichOneof("action")
        if action_type == "start_scan":
            await scan_handle.start_scan(command.start_scan)
        elif action_type == "stop_scan":
            await scan_handle.start_scan(command.stop_scan)
        elif action_type == "connect_device":
            connect_handle.connect_device(command.connect_device)
        elif action_type == "disconnect_device":
            connect_handle.disconnect_device(command.disconnect_device)
        elif action_type == "read_characteristic":
            characteristic_handle.read_characteristic(command.read_characteristic)
        elif action_type == "write_characteristic":
            characteristic_handle.write_characteristic(command.write_characteristic)
        elif action_type == "start_notify":
            notify_handle.start_notify(command.start_notify)
        elif action_type == "stop_notify":
            notify_handle.stop_notify(command.stop_notify)
        else:
            logger.warning(f"未知指令: {action_type}")


handle = CommandHandler()
