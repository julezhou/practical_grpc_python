# 日志配置：按 config.yaml 的 logging 段初始化根日志器
from __future__ import annotations

import copy
import logging
import colorlog
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

import agent.config.pro_info as pro_info
import agent.config.app_info as app_info

_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(value: Any) -> Any:
    """去掉字符串中的 ANSI 颜色码，非字符串原样返回。"""
    return _ANSI_ESCAPE.sub("", value) if isinstance(value, str) else value


class _FileFormatter(logging.Formatter):
    """文件日志格式化器：去掉 ANSI 颜色码，控制台仍保留颜色。"""

    def format(self, record: logging.LogRecord) -> str:
        # 复制 record，避免修改原始日志对象影响控制台 handler
        record = copy.copy(record)
        record.msg = _strip_ansi(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(_strip_ansi(arg) for arg in record.args)
        elif isinstance(record.args, dict):
            record.args = {
                key: _strip_ansi(value) for key, value in record.args.items()
            }
        return super().format(record)


def _get_level(value: Any, default: int = logging.INFO) -> int:
    """把配置中的日志级别字符串转换为 logging 级别常量。"""
    if value is None:
        return default

    level = logging.getLevelName(str(value).strip().upper())
    return level if isinstance(level, int) else default


def _resolve_log_path(value: Any) -> Path | None:
    """解析日志文件路径：相对路径基于项目根目录。"""
    if value is None or str(value).strip() == "":
        return None

    path = Path(str(value))
    if not path.is_absolute():
        path = Path(pro_info.info.project_root) / path
    return path


def setup_logging() -> None:
    """
    初始化全局日志配置。

    - 日志级别、文件路径、轮转参数来自 config.yaml 的 logging 段。
    - 同时输出到控制台和文件；文件使用 RotatingFileHandler 按大小轮转。
    - 控制台保留 ANSI 颜色码，文件日志自动去除颜色码。
    - 可重复调用：每次都会先移除旧的 handler，避免重复输出。
    - 文件日志初始化失败时只保留控制台日志，不阻断服务启动。
    """
    root = logging.getLogger()

    # 清空已有 handler，保证重复调用不会产生重复日志
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    level = _get_level(app_info.info.log_level)
    root.setLevel(level)

    # formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)
    formatter = colorlog.ColoredFormatter(
        "%(log_color)s" + _LOG_FORMAT,
        log_colors={
            'DEBUG':    'cyan',
            'INFO':     'green',
            'WARNING':  'yellow',
            'ERROR':    'red',
            'CRITICAL': 'bold_red',
        }
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root.addHandler(console_handler)

    log_path = _resolve_log_path(app_info.info.log_file)
    if log_path is None:
        return

    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=int(app_info.info.log_max_bytes),
            backupCount=int(app_info.info.log_backup_count),
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(_FileFormatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
        root.addHandler(file_handler)
    except Exception as exc:
        # 日志不可用不应导致业务服务启动失败
        root.warning("文件日志初始化失败，仅保留控制台日志: %s", exc)
