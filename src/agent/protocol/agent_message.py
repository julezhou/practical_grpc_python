# 代理消息协议
import uuid

import agent.config.app_info as app_info
from agent.proto.agent_pb2 import AgentMessage
from datetime import datetime, timezone


def build_base():
    agent_message =  AgentMessage()
    agent_message.protocol_version = "2"
    agent_message.message_id = str(uuid.uuid4())
    agent_message.tenant_id = app_info.info.tenant_id
    agent_message.agent_id = app_info.info.agent_id
    agent_message.session_generation = 1
    agent_message.sent_at = datetime.now(timezone.utc)
    agent_message.correlation_id = "1"
    return agent_message


