# =====================================================================
# 蓝牙层异常定义
# ---------------------------------------------------------------------
# 蓝牙层抛出的异常不直接携带 proto 错误码（保持解耦），
# 由 agent 业务层在捕获后通过 main.core.errors 映射为 ErrorInfo。
# =====================================================================


class BluetoothException(Exception):
    """蓝牙基础异常"""


class BluetoothDeviceNotFoundException(BluetoothException):
    """设备不存在（未扫描到 / 未注册到管理器）"""


class BluetoothConnectionException(BluetoothException):
    """设备连接异常"""


class BluetoothNotConnectedException(BluetoothException):
    """设备尚未连接，无法执行 GATT 操作"""


class BluetoothConnectionLimitException(BluetoothException):
    """超过最大同时连接设备数"""


class BluetoothOperationException(BluetoothException):
    """蓝牙操作异常（读写 / 订阅失败等）"""


class BluetoothScanException(BluetoothException):
    """扫描异常（扫描中重复启动 / 停止不存在的扫描等）"""
