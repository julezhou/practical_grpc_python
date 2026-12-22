# =====================================================================
# practical_grpc_python 启动入口
# ---------------------------------------------------------------------
# 启动顺序：
#   1. 初始化项目根目录 / 运行环境
#   2. 加载配置与日志
#   3. 创建 AgentApplication 应用门面（内部装配蓝牙 + MQTT 服务）
#   4. 运行应用主循环，直到收到中断信号后优雅停机
#
# 总体架构：
#   Web —— HTTP/WebSocket —— Java —— MQTT —— Python Agent（本进程）
# =====================================================================

from __future__ import annotations

import asyncio
import logging
import os
import signal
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
from agent.core.application import application
from agent.config.system_info import SystemInfo

logger = logging.getLogger(__name__)


# =====================================================================
# 启动横幅
# =====================================================================

def color_bool(value: bool, info: object) -> str:
    """ANSI 着色：True 绿色，False 红色。"""
    color = "\033[32m" if value else "\033[31m"
    return f"{color}{info}\033[0m"


def print_banner() -> None:
    """启动横幅：展示 Agent 身份与运行环境。"""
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
# 信号处理：优雅停机
# =====================================================================

def _install_signal_handlers(loop: asyncio.AbstractEventLoop) -> None:
    """注册中断信号处理器，触发应用优雅停机。

    Windows 上不支持 signal.SIGTERM，故仅注册 SIGINT。
    """
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown)
        except (NotImplementedError, AttributeError, ValueError):
            # 某些平台（如 Windows）不支持部分信号，忽略即可
            logger.debug("当前平台不支持信号 %s 的处理", sig)


def _request_shutdown() -> None:
    """请求停机：通过取消主任务触发优雅停机流程。"""
    logger.info("收到中断信号，正在触发优雅停机…")
    for task in asyncio.all_tasks():
        # 取消运行中的主任务，run() 的 finally 会负责 stop()
        task.cancel()


# =====================================================================
# 主流程
# =====================================================================

async def main() -> None:
    """进程主入口：打印横幅后运行应用，直到被中断。"""
    print_banner()

    # 展示系统信息（AgentHello 相关的本机指标）
    system_info = SystemInfo()
    logger.info("\n本机系统信息：\n%s", system_info.system_info)

    # 注册信号处理器，实现 Ctrl+C 优雅停机
    _install_signal_handlers(asyncio.get_running_loop())

    # 运行应用门面：内部完成蓝牙 + MQTT 服务装配与启动
    await application.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # 控制台 Ctrl+C（未安装信号处理器时兜底）
        logger.info("Agent 已停止")
    except asyncio.CancelledError:
        logger.info("Agent 主循环已取消，停机完成")
