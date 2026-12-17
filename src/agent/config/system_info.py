# 系统信息配置
import platform
import psutil
import datetime
import socket

import agent.config.app_info as app_info
from agent.proto import agent_pb2


def get_system_info():
    hello = agent_pb2.AgentHello()
    hello.agent_version = app_info.info.agent_version
    hello.os_name = platform.system()
    hello.os_version = platform.version()
    hello.cpu_count = psutil.cpu_count()
    hello.memory_total = psutil.virtual_memory().total
    hello.hostname = socket.gethostname()
    hello.python_version = platform.python_version()
    hello.started_at = datetime.datetime.fromtimestamp(psutil.boot_time())

    return hello


class SystemInfo:
    def __init__(self):
        self.system_info = get_system_info()

    # 获取内存使用率
    def get_memory_usage(self):
        return psutil.virtual_memory().percent

    # 获取CPU使用率
    def get_cpu_usage(self):
        return psutil.cpu_percent(interval=1)
