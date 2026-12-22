# =====================================================================
# handle_welcome.py —— 服务端 Welcome 握手响应处理
# ---------------------------------------------------------------------
# 职责：
#   1. 更新会话代数与心跳间隔（同步到 app_info.info）；
#   2. 保存并异步执行 auto_connect_targets 自动连接清单
#      （按 mac + service UUID 精准定位后连接）。
# =====================================================================

from __future__ import annotations

import asyncio
import logging

from proto.agent_pb2 import AgentMessage, AutoConnectTarget

import agent.config.app_info as app_info
from agent.bluetooth.connect_ble import connect_ble
from agent.bluetooth.manager_ble import manager_ble

logger = logging.getLogger(__name__)


def _normalize_mac(mac: str) -> str:
    """标准化 MAC 地址，忽略大小写与分隔符。"""
    return (mac or "").replace(":", "").replace("-", "").upper()


class WelcomeHandler:
    """Welcome 消息处理器。"""

    def welcome(self, message: AgentMessage) -> None:
        """处理服务端 Welcome。"""
        welcome = message.welcome
        logger.info("收到欢迎信息：accepted=%s generation=%s",
                    welcome.accepted, welcome.session_generation)

        if not welcome.accepted:
            app_info.info.invalidate_session()
            logger.error("服务端拒绝接入：%s", welcome.message)
            return

        # 更新全局会话代数与服务端下发的心跳间隔
        app_info.info.update_session(
            welcome.session_generation,
            welcome.heartbeat_interval_seconds or None,
        )
        targets = list(welcome.auto_connect_targets)
        app_info.info.extra["auto_connect_targets"] = targets

        if not targets:
            return

        logger.info("收到自动连接目标 %d 个", len(targets))
        try:
            asyncio.get_running_loop()
            asyncio.create_task(self._auto_connect(targets))
        except RuntimeError:
            logger.warning("当前不在事件循环中，跳过自动连接调度")
        except Exception:
            logger.exception("自动连接调度失败")

    async def _auto_connect(self, targets: list[AutoConnectTarget]) -> None:
        """按 mac + service_uuid 逐台扫描定位并连接。"""
        for target in targets:
            try:
                scan_result = await manager_ble.discover_scan(
                    timeout=5,
                    service_uuids=[target.service_uuid] if target.service_uuid else None,
                )
                expected = _normalize_mac(target.device_mac)
                matched = next(
                    (addr for addr in scan_result if _normalize_mac(addr) == expected),
                    None,
                )
                if matched is None:
                    logger.warning(
                        "自动连接目标未发现：mac=%s service_uuid=%s",
                        target.device_mac,
                        target.service_uuid,
                    )
                    continue

                ok, detail = await connect_ble.connect_device(matched)
                if ok:
                    logger.info("自动连接成功：%s", matched)
                else:
                    logger.warning("自动连接失败：%s | %s", matched, detail)
            except Exception:
                logger.exception(
                    "自动连接异常：mac=%s service_uuid=%s",
                    target.device_mac,
                    target.service_uuid,
                )


handle = WelcomeHandler()
