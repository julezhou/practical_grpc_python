# 异常定义

class BluetoothException(Exception):
    """蓝牙基础异常"""


class BluetoothDeviceNotFoundException(BluetoothException):
    """设备不存在"""


class BluetoothConnectionException(BluetoothException):
    """设备连接异常"""


class BluetoothNotConnectedException(BluetoothException):
    """设备尚未连接"""


class BluetoothConnectionLimitException(BluetoothException):
    """超过最大连接数量"""


class BluetoothOperationException(BluetoothException):
    """蓝牙操作异常"""
