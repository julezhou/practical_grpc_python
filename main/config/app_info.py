# 用于存放该程序中所有的全局变量
import os
import logging

from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from .app_config import config


@dataclass
class AppState:
    """AppState: 用于存放该程序中所有的全局变量"""
    # ---------- agent 服务基本信息 ----------
    # agent 名称
    agent_name: str = config.get("app.name", "unknown")
    # agent 版本
    agent_version: str = config.get("app.version", "unknown")
    # agent 调试状态
    agent_debug: bool = config.get("app.debug", False)

    # ----------  MQTT 基本信息   ----------
    # MQTT 主机地址
    mqtt_host: str = config.get("mqtt.host", "localhost")
    # MQTT 端口号
    mqtt_port: int = config.get("mqtt.port", 1883)
    # MQTT 用户名
    mqtt_username: str = config.get("mqtt.username", "agent_service")
    # MQTT 密码
    mqtt_password: str = config.get("mqtt.password", "admin")

    # ---------- 蓝牙连接 基本信息 ----------
    # 蓝牙扫描状态
    bluetooth_scanning: bool = False
    # 蓝牙-扫描-超时
    bluetooth_scan_timeout: int = config.get("bluetooth.scan.timeout", 10)
    # 蓝牙-连接-超时
    bluetooth_connect_timeout: int = config.get("bluetooth.connect.timeout", 15)
    # 蓝牙-连接-最大设备数
    bluetooth_connect_max_count: int = config.get("bluetooth.connect.max_count", 10)
    # 蓝牙-重连-自动重连
    bluetooth_reconnect_auto: bool = config.get("bluetooth.reconnect.auto", True)
    # 蓝牙-重连-间隔
    bluetooth_reconnect_interval: int = config.get("bluetooth.reconnect.interval", 5)
    # 蓝牙-重连-间隔最大值
    bluetooth_reconnect_interval_max: int = config.get("bluetooth.reconnect.interval_max", 60)
    # 蓝牙-重连-最大重连次数
    bluetooth_reconnect_attempt_max: int = config.get("bluetooth.reconnect.attempt_max", 10)
    # 蓝牙已经扫描到的设备数量
    bluetooth_device_count: int = 0
    # 蓝牙已经连接的设备数量
    bluetooth_connected_device_count: int = 0
    # 蓝牙设备列表
    bluetooth_device_list: list[str] = field(default_factory=list)
    # 已连接的蓝牙设备信息列表
    bluetooth_connected_device_list: list[str] = field(default_factory=list)

    # ---------- 日志配置 基本信息 ----------
    log_level: int = config.get("log.level", logging.INFO)
    log_file: str = config.get("log.file", "logs/app.log")
    log_max_bytes: int = config.get("log.max_bytes", 10 * 1024 * 1024)
    log_backup_count: int = config.get("log.backup_count", 5)

    # ---------- 动态扩展容器 ----------
    extra: dict[str, Any] = field(default_factory=dict)

    # ---------- 内部锁（不参与比较/序列化） ----------
    _lock: Lock = field(default_factory=Lock, repr=False, compare=False)

    # ---------- 线程安全的便捷方法 ----------
    def incr_bluetooth_scanning(self, status: bool) -> bool:
        """设置蓝牙扫描状态（方法名沿用 incr，语义为赋值）"""
        with self._lock:
            self.bluetooth_scanning = status
            return self.bluetooth_scanning

    def reset_bluetooth_device_list(self) -> None:
        """清空上一次扫描发现的设备（每次扫描开始时调用）"""
        with self._lock:
            self.bluetooth_device_list.clear()
            self.bluetooth_device_count = 0

    def add_bluetooth_device_list(self, device: str) -> None:
        """登记本次扫描发现的设备（地址去重），并同步设备数量"""
        with self._lock:
            if device not in self.bluetooth_device_list:
                self.bluetooth_device_list.append(device)
            self.bluetooth_device_count = len(self.bluetooth_device_list)

    def add_bluetooth_connected_device_list(self, device: str) -> None:
        """登记已连接设备（去重），并同步已连接数量"""
        with self._lock:
            if device not in self.bluetooth_connected_device_list:
                self.bluetooth_connected_device_list.append(device)
            self.bluetooth_connected_device_count = len(self.bluetooth_connected_device_list)

    def remove_bluetooth_connected_device_list(self, device: str) -> None:
        """移除已连接设备，并同步已连接数量"""
        with self._lock:
            if device in self.bluetooth_connected_device_list:
                self.bluetooth_connected_device_list.remove(device)
            self.bluetooth_connected_device_count = len(self.bluetooth_connected_device_list)


# 全局唯一实例
info = AppState()
