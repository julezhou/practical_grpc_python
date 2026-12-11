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
import signal
import sys
from pathlib import Path

# ------------------------------------------------------------------
# 1. 项目信息必须最先初始化（app_config 依赖 project_root 读 YAML）
# ------------------------------------------------------------------
import main.config.pro_info as pro_info

pro_info.info.project_root = Path(__file__).resolve().parent
pro_info.info.run_env = os.getenv("APP_ENV", "dev")

# ------------------------------------------------------------------
# 2. 日志（会连带加载 app_config / app_info）
# ------------------------------------------------------------------
from main.config.logging_config import setup_logging

setup_logging()

import main.config.app_info as app_info
from main.agent.agent_service import AgentService
from main.bluetooth.manager import BluetoothManager
from main.bluetooth.runtime import BluetoothRuntime
from main.transport.mqtt_transport import MqttTransport

logger = logging.getLogger(__name__)


# =====================================================================
# 模块装配
# =====================================================================

def build_bluetooth_runtime() -> tuple[BluetoothRuntime, BluetoothManager]:
    """创建蓝牙管理器与事件循环运行时"""
    manager = BluetoothManager(config=app_info.info)
    runtime = BluetoothRuntime(manager=manager)
    runtime.start()
    logger.info("蓝牙运行时就绪")
    return runtime, manager


def build_mqtt_transport() -> MqttTransport:
    """按配置创建 MQTT 传输层"""
    state = app_info.info
    return MqttTransport(
        host=state.mqtt_host,
        port=state.mqtt_port,
        tenant_id=state.tenant_id,
        agent_id=state.agent_id,
        username=state.mqtt_username,
        password=state.mqtt_password,
        client_id=state.mqtt_client_id,
        keepalive=state.mqtt_keepalive,
        qos_up=state.mqtt_qos_up,
        qos_down=state.mqtt_qos_down,
        tls_enabled=state.mqtt_tls_enabled,
        tls_ca_certs=state.mqtt_tls_ca_certs,
        tls_certfile=state.mqtt_tls_certfile,
        tls_keyfile=state.mqtt_tls_keyfile,
        tls_insecure=state.mqtt_tls_insecure,
        reconnect_enabled=state.mqtt_reconnect_enabled,
        reconnect_delay=state.mqtt_reconnect_delay,
        reconnect_delay_max=state.mqtt_reconnect_delay_max,
        project_root=pro_info.info.project_root,
    )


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

def main() -> None:
    """进程主入口：装配模块并运行 Agent，直到收到中断信号"""
    print_banner()

    # 蓝牙能力
    runtime, manager = build_bluetooth_runtime()

    # MQTT 传输
    transport = build_mqtt_transport()

    # Agent 业务编排
    agent = AgentService(
        app_state=app_info.info,
        transport=transport,
        runtime=runtime,
        manager=manager,
    )

    # ------------------------------------------------------------------
    # 信号处理：Ctrl+C / SIGTERM → 优雅停机
    # ------------------------------------------------------------------
    def _shutdown(signum, frame) -> None:
        logger.info("收到停止信号 %s，准备退出", signum)
        agent.stop()
        try:
            runtime.stop()
        except Exception:
            logger.exception("关闭蓝牙运行时失败")
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _shutdown)

    # 启动（阻塞直到 stop）
    try:
        agent.start()
    except KeyboardInterrupt:
        _shutdown(signal.SIGINT, None)
    except Exception:
        logger.exception("Agent 运行异常")
        agent.stop()
        try:
            runtime.stop()
        except Exception:
            logger.exception("关闭蓝牙运行时失败")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
