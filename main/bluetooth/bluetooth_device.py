# 设备信息模型
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BluetoothDevice:
    """
    蓝牙设备信息
    """
    # 设备名称
    name: Optional[str]
    # 设备地址
    address: str
    # 设备信号强度
    rssi: Optional[int] = None
    # 设备连接状态
    connected: bool = False
    # 设备状态
    state: str = "DISCONNECTED"
    # 设备最后错误
    last_error: Optional[str] = None
    # 设备重连次数
    reconnect_attempts: int = 0
    # 设备服务列表
    services: list = field(default_factory=list)

    def to_dict(self):
        return {
            "name": self.name,
            "address": self.address,
            "rssi": self.rssi,
            "connected": self.connected,
            "state": self.state,
            "last_error": self.last_error,
            "reconnect_attempts": self.reconnect_attempts
        }
