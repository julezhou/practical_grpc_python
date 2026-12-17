# =====================================================================
# practical_grpc_python 启动入口
# ---------------------------------------------------------------------
# 启动顺序：
#   1. 初始化项目根目录 / 运行环境
#   2. 加载配置与日志
#   3. 创建蓝牙管理器 + 蓝牙事件循环
#   4. 创建 MQTT 传输
#   5. 启动 AgentService（Hello 握手 → 心跳 → 命令处理 → 事件上行）
#
# 总体架构：
#   Web —— HTTP/WebSocket —— Java —— MQTT —— Python Agent（本进程）
# =====================================================================

from __future__ import annotations

import logging
import os
import asyncio

from pathlib import Path

# ------------------------------------------------------------------
# 1. 项目信息必须最先初始化（app_config 依赖 project_root 读 YAML）
# ------------------------------------------------------------------
import agent.config.pro_info as pro_info

pro_info.info.project_root = Path(__file__).resolve().parent
pro_info.info.run_env = os.getenv("APP_ENV", "dev")

# ------------------------------------------------------------------
# 2. 日志（会连带加载 app_config / app_info）
# ------------------------------------------------------------------
from agent.config.logging_config import setup_logging

setup_logging()

import agent.config.app_info as app_info
from agent.bluetooth.manager_ble import manager_ble
from agent.bluetooth.connect_ble import connect_ble
from agent.transport.mqtt_connect import MqttConnect
from agent.config.system_info import SystemInfo

logger = logging.getLogger(__name__)


# =====================================================================
# 模块装配
# =====================================================================
def setup_module() -> None:
    """模块装配：初始化所有模块"""
    mqtt_connect = MqttConnect()
    mqtt_connect.connect()

# =====================================================================
# 启动横幅
# =====================================================================

def color_bool(value: bool, info: object) -> str:
    """ANSI 着色：True 绿色，False 红色"""
    color = "\033[32m" if value else "\033[31m"
    return f"{color}{info}\033[0m"


def print_banner() -> None:
    """启动横幅：展示 Agent 身份与运行环境"""
    header = "=" * 90
    logger.info(
        "\n\033[32m%s\033[0m\n"
        "\n\t\t\t\t====== Agent Info ======\n"
        "\t\t\t\tAgent Run Env: %s\n"
        "\t\t\t\tAgent Name: %s\n"
        "\t\t\t\tAgent ID: %s / %s\n"
        "\t\t\t\tAgent Version: %s\n"
        "\t\t\t\tAgent Debug: %s\n"
        "\t\t\t\tMQTT Broker: %s:%s\n"
        "\n\033[32m%s\033[0m\n",
        header,
        color_bool(pro_info.info.run_env != "dev", pro_info.info.run_env),
        app_info.info.agent_name,
        app_info.info.tenant_id,
        app_info.info.agent_id,
        app_info.info.agent_version,
        color_bool(app_info.info.agent_debug, app_info.info.agent_debug),
        app_info.info.mqtt_host,
        app_info.info.mqtt_port,
        header,
    )


# =====================================================================
# 主流程
# =====================================================================

async def main() -> None:
    """进程主入口：装配模块并运行 Agent，直到收到中断信号"""
    print_banner()
    system_info = SystemInfo()
    print(system_info.system_info)
    setup_module()
    await manager_ble.discover_scan()
    await connect_ble.connect_device("3C:4D:FB:63:2D:0F")
    await connect_ble.notify_data("3C:4D:FB:63:2D:0F", "0000ff32-0000-1000-8000-00805f9b34fb")
    await connect_ble.disconnect_device("3C:4D:FB:63:2D:0F")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Agent 已停止")
