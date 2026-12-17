# 代理消息协议
class AgentMessage:

    def __init__(self, message_id, message_type, content):
        self.message_id = message_id
        self.message_type = message_type
        self.content = content
