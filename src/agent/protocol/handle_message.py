# 处理消息
import logging
from agent.proto.agent_pb2 import AgentMessage
from agent.protocol.message.handle_welcome import handle as handle_welcome
from agent.protocol.message.handle_heartbeat import handle as handle_heartbeat
from agent.protocol.message.handle_command import handle as handle_command
from agent.protocol.message.handle_device_event import handle as handle_device_event
from agent.protocol.message.handle_scan_event import handle as handle_scan_event

logger = logging.getLogger(__name__)


def handle_message(payload: bytes):
    message = AgentMessage()
    message.ParseFromString(payload)

    body_type = message.WhichOneof("body")
    if body_type == "welcome":
        handle_welcome.welcome(message)
    elif body_type == "heartbeat_ack":
        handle_heartbeat.heartbeat(message)
    elif body_type == "command":
        handle_command.command(message)
    elif body_type == "device_event":
        handle_device_event.device_event(message)
    elif body_type == "scan_event":
        handle_scan_event.scan_event(message)
    else:
        print("Unknown message body type")
    return body_type


class MessageHandler:
    def __init__(self):
        pass

    def message(self, payload: bytes):
        return handle_message(payload)


handle = MessageHandler()
