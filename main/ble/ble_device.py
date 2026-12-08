# 设备服务：把 device.proto 定义的 6 个设备 RPC 接口接入蓝牙运行时
import logging

from proto.generated import device_pb2, device_pb2_grpc

from main.bluetooth.bluetooth_event import BluetoothEvent
from main.bluetooth.bluetooth_exception import BluetoothException

logger = logging.getLogger(__name__)


class DeviceService(device_pb2_grpc.DeviceServiceServicer):
    """
    设备服务
    将 gRPC 同步接口桥接到 BluetoothManager 的异步方法：
      gRPC 工作线程 → runtime.submit(协程) → 蓝牙事件循环线程执行 → 返回结果
    覆盖功能：扫描设备、连接/断开设备、写特征值、订阅/取消订阅通知
    """

    def __init__(self, runtime):
        """
        :param runtime: BluetoothRuntime 实例（提供 manager 与 submit 能力）
        """
        self.runtime = runtime
        self.manager = runtime.manager

    # ===================================
    # 扫描设备
    # ===================================

    def StartScan(self, request, context):
        """开始扫描设备：扫描指定时长并返回发现的设备列表"""
        logger.info("收到开始扫描设备请求")
        # 请求未指定超时时间时使用配置中的默认值
        timeout = request.timeout or self.manager.config.bluetooth_scan_timeout
        try:
            # 在蓝牙事件循环中执行异步扫描，扫描本身约耗时 timeout 秒
            devices = self.runtime.submit(
                self.manager.scan(timeout=timeout),
                timeout=timeout + 30
            )
            # 把扫描结果转换为 proto 设备对象
            items = [
                device_pb2.BluetoothApiDeviceDto(
                    address=item.get("address", ""),
                    name=item.get("name", ""),
                    rssi=item.get("rssi") or 0,
                    service_uuids=item.get("service_uuids") or [],
                    connectable=bool(item.get("connectable", True)),
                )
                for item in devices
            ]
            return device_pb2.DevicePage(
                success=True,
                message=f"扫描完成，共发现 {len(items)} 个设备",
                count=len(items),
                devices=items,
            )
        except Exception as e:
            return device_pb2.DevicePage(
                success=False,
                message=f"扫描失败: {e}",
                count=0,
                devices=[],
            )

    # ===================================
    # 连接设备
    # ===================================

    def ConnectDevice(self, request, context):
        """连接设备：连接前先判断是否已连接，返回连接结果"""
        logger.info("收到连接设备请求")
        address = request.address
        try:
            # already_connected：调用前设备是否已经处于连接状态
            already_connected = self._is_connected(address)
            status = self.runtime.submit(
                self.manager.connect_device(address),
                timeout=self.manager.config.bluetooth_connect_timeout + 30
            )
            return device_pb2.BluetoothApiConnectVo(
                success=True,
                message="设备已连接" if already_connected else "连接成功",
                address=address,
                connected=bool(status.get("connected")),
                already_connected=already_connected,
            )
        except Exception as e:
            return device_pb2.BluetoothApiConnectVo(
                success=False,
                message=f"连接失败: {e}",
                address=address,
                connected=False,
                already_connected=False,
            )

    # ===================================
    # 断开设备
    # ===================================

    def DisconnectDevice(self, request, context):
        """断开设备：主动断开指定设备的连接（会取消自动重连）"""
        logger.info("收到断开设备请求")
        address = request.address
        try:
            # already_connected：断开前是否处于连接状态
            already_connected = self._is_connected(address)
            status = self.runtime.submit(
                self.manager.disconnect_device(address),
                timeout=60
            )
            return device_pb2.BluetoothApiConnectVo(
                success=True,
                message="断开连接成功",
                address=address,
                connected=bool(status.get("connected")),
                already_connected=already_connected,
            )
        except Exception as e:
            return device_pb2.BluetoothApiConnectVo(
                success=False,
                message=f"断开连接失败: {e}",
                address=address,
                connected=self._is_connected(address),
                already_connected=False,
            )

    # ===================================
    # 写入特征值
    # ===================================

    def WriteCharacteristic(self, request, context):
        """写入特征值：把十六进制数据写入设备的指定特征"""
        logger.info("收到写入特征值请求")
        address = request.address
        uuid = request.characteristic_uuid
        # 十六进制字符串 → 字节
        try:
            data = bytes.fromhex(request.data_hex)
        except ValueError:
            return device_pb2.BluetoothApiWriteVo(
                success=False,
                message=f"data_hex 不是合法的十六进制字符串: {request.data_hex!r}",
                address=address,
                characteristic_uuid=uuid,
                length=0,
                data_hex=request.data_hex,
                response=request.response,
            )
        try:
            self.runtime.submit(
                self.manager.write(address, uuid, data, response=request.response),
                timeout=30
            )
            return device_pb2.BluetoothApiWriteVo(
                success=True,
                message="写入成功",
                address=address,
                characteristic_uuid=uuid,
                length=len(data),
                data_hex=data.hex(),
                response=request.response,
            )
        except Exception as e:
            return device_pb2.BluetoothApiWriteVo(
                success=False,
                message=f"写入失败: {e}",
                address=address,
                characteristic_uuid=uuid,
                length=len(data),
                data_hex=data.hex(),
                response=request.response,
            )

    # ===================================
    # 订阅特征值通知
    # ===================================

    def SubscribeCharacteristic(self, request, context):
        """订阅特征值通知：设备上报数据时会转化为 notification 事件推送"""
        logger.info("收到订阅特征值请求")
        address = request.address
        uuid = request.characteristic_uuid
        try:
            already_subscribed = self._is_subscribed(address, uuid)

            # 通知回调：把设备通知转成 notification 事件，推送给事件订阅者
            async def on_notify(sender, data):
                await self.manager.events.publish(
                    BluetoothEvent(
                        event="notification",
                        address=address,
                        data={"uuid": uuid, "hex": bytes(data).hex()},
                        message="收到设备通知"
                    )
                )

            self.runtime.submit(
                self.manager.start_notify(address, uuid, on_notify),
                timeout=30
            )
            return device_pb2.BluetoothApiSubscribeVo(
                success=True,
                message="订阅成功",
                address=address,
                characteristic_uuid=uuid,
                subscribed=True,
                already_subscribed=already_subscribed,
            )
        except Exception as e:
            return device_pb2.BluetoothApiSubscribeVo(
                success=False,
                message=f"订阅失败: {e}",
                address=address,
                characteristic_uuid=uuid,
                subscribed=False,
                already_subscribed=self._is_subscribed(address, uuid),
            )

    # ===================================
    # 取消订阅特征值通知
    # ===================================

    def UnsubscribeCharacteristic(self, request, context):
        """取消订阅特征值通知"""
        logger.info("收到取消订阅特征值请求")
        address = request.address
        uuid = request.characteristic_uuid
        try:
            already_subscribed = self._is_subscribed(address, uuid)
            self.runtime.submit(
                self.manager.stop_notify(address, uuid),
                timeout=30
            )
            return device_pb2.BluetoothApiSubscribeVo(
                success=True,
                message="取消订阅成功",
                address=address,
                characteristic_uuid=uuid,
                subscribed=False,
                already_subscribed=already_subscribed,
            )
        except Exception as e:
            return device_pb2.BluetoothApiSubscribeVo(
                success=False,
                message=f"取消订阅失败: {e}",
                address=address,
                characteristic_uuid=uuid,
                subscribed=self._is_subscribed(address, uuid),
                already_subscribed=False,
            )

    # ===================================
    # 内部辅助方法
    # ===================================

    def _is_connected(self, address: str) -> bool:
        """查询设备当前是否已连接（用于填充 already_* 字段）"""
        try:
            return self.manager.get_device(address).is_connected
        except BluetoothException:
            return False

    def _is_subscribed(self, address: str, uuid: str) -> bool:
        """查询特征当前是否已订阅通知（用于填充 already_* 字段）"""
        try:
            connection = self.manager.get_device(address)
        except BluetoothException:
            return False
        return uuid in connection.notify_callbacks
