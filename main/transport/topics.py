# =====================================================================
# MQTT 主题约定
# ---------------------------------------------------------------------
# 与 Java 端保持一致：
#   上行（Agent → Java）:  agent/{tenant_id}/{agent_id}/up
#   下行（Java → Agent）:  agent/{tenant_id}/{agent_id}/down
#   Java 服务订阅:         agent/+/+/up
# =====================================================================

from __future__ import annotations


def up_topic(tenant_id: str, agent_id: str) -> str:
    """Agent 上行主题：发布 Hello / 心跳 / 命令结果 / 设备事件"""
    return f"agent/{tenant_id}/{agent_id}/up"


def down_topic(tenant_id: str, agent_id: str) -> str:
    """Agent 下行主题：订阅 Welcome / 命令 / 服务端通知"""
    return f"agent/{tenant_id}/{agent_id}/down"
