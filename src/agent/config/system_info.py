# 系统信息配置
import platform
import psutil
import datetime
import socket

import agent.config.app_info as app_info
import agent.protocol.agent_message as agent_message
from agent.proto.agent_pb2 import AgentHello


def get_system_info():
    """
    获取系统信息
    :return: 系统信息
    """
    hello = AgentHello()
    hello.agent_version = app_info.info.agent_version
    hello.os_name = platform.system()
    hello.os_version = platform.version()
    hello.cpu_count = psutil.cpu_count()
    hello.memory_total = psutil.virtual_memory().total
    hello.hostname = socket.gethostname()
    hello.python_version = platform.python_version()
    # 带时区
    hello.started_at = app_info.info.started_at

    a_message = agent_message.build_base()
    a_message.hello.CopyFrom(hello)
    return a_message


class SystemInfo:
    def __init__(self):
        self.system_info = get_system_info()

    # 获取内存使用率
    def get_memory_usage(self):
        return psutil.virtual_memory().percent

    # 获取CPU使用率
    def get_cpu_usage(self):
        return psutil.cpu_percent(interval=1)
