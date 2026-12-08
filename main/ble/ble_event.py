# 事件服务：把蓝牙运行时事件以服务端流的形式推送给 gRPC 客户端
import logging
import queue

from datetime import datetime

from proto.generated import event_pb2, event_pb2_grpc

logger = logging.getLogger(__name__)


# 内部事件名（bluetooth_event.BluetoothEvent.event 字段）→ proto 事件类型对照表
EVENT_TYPE_MAP = {
    "device_discovered": event_pb2.EventType.DEVICE_DISCOVERED,
    "scan_started": event_pb2.EventType.SCAN_STARTED,
    "scan_completed": event_pb2.EventType.SCAN_COMPLETED,
    "device_connected": event_pb2.EventType.DEVICE_CONNECTED,
    "device_disconnected": event_pb2.EventType.DEVICE_DISCONNECTED,
    "data_written": event_pb2.EventType.DATA_WRITTEN,
    "notification": event_pb2.EventType.NOTIFICATION,
    "reconnect_started": event_pb2.EventType.RECONNECT_ATTEMPT,
    "reconnect_succeeded": event_pb2.EventType.RECONNECT_SUCCESS,
    "reconnect_exhausted": event_pb2.EventType.RECONNECT_EXHAUSTED,
}


class EventService(event_pb2_grpc.EventServiceServicer):
    """
    事件服务
    SubscribeEvents 是服务端流式 RPC：客户端订阅后保持长连接，
    蓝牙运行时的每一条事件都会通过 BluetoothEventManager 广播并逐条推送给客户端
    """

    def __init__(self, runtime):
        """
        :param runtime: BluetoothRuntime 实例（提供 manager 事件管理器）
        """
        self.runtime = runtime
        self.manager = runtime.manager

    def SubscribeEvents(self, request, context):
        """
        订阅蓝牙事件流
        :param request: 订阅请求（client_id 仅用于日志/诊断）
        :param context: gRPC 上下文（客户端断开时 is_active() 变为 False）
        :return: 逐条产出蓝牙事件的生成器（gRPC 框架会自动转为流式响应）
        """
        client_id = request.client_id or "unknown"
        logger.info("收到订阅事件请求，client_id=%s", client_id)

        # 每个订阅者使用独立队列，慢客户端不会阻塞其他订阅者
        event_queue = queue.Queue()

        def on_event(event):
            # 事件回调，运行在蓝牙事件循环线程；只做入队，不做耗时操作
            event_queue.put(event)

        # 订阅蓝牙事件
        self.manager.events.subscribe(on_event)

        try:
            while context.is_active():
                try:
                    # 带超时取事件，超时后回到循环检查客户端是否仍然在线
                    event = event_queue.get(timeout=1)
                except queue.Empty:
                    continue
                yield self._to_proto(event)
        finally:
            # 客户端断开（无论正常与否）都要取消订阅，避免回调泄漏
            self.manager.events.unsubscribe(on_event)
            logger.info("事件订阅已结束，client_id=%s", client_id)

    def _to_proto(self, event) -> event_pb2.BluetoothEvent:
        """
        把内部 BluetoothEvent（数据类）转换为 proto 的 BluetoothEvent 消息
        内部事件的 data 字段约定为字典，可包含 name / uuid / hex / rssi 等键
        """
        data = event.data if isinstance(event.data, dict) else {}
        return event_pb2.BluetoothEvent(
            success=True,
            message="Success",
            event_type=EVENT_TYPE_MAP.get(event.event, event_pb2.EventType.UNKNOWN),
            address=event.address or "",
            name=str(data.get("name", "")),
            event_message=event.message or "",
            # 内部时间戳是 ISO 字符串，proto 要求 Unix 秒级时间戳
            timestamp=int(datetime.fromisoformat(event.timestamp).timestamp()),
            data_hex=str(data.get("hex", "")),
            characteristic_uuid=str(data.get("uuid", "")),
            rssi=int(data.get("rssi") or 0),
        )
