from proto.generated import event_pb2, event_pb2_grpc, result_pb2, page_pb2


class EventService(event_pb2_grpc.EventServiceServicer):
    """
    事件服务
    事件服务，提供事件相关功能，如事件订阅、事件发布等
    """

    def SubscribeEvents(self, request, context):
        """
        订阅事件，订阅后会收到事件推送
        :param request: 订阅请求
        :param context: 上下文
        :return: 订阅响应
        """
        print("收到订阅事件请求！")
        return event_pb2.BluetoothEvent(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            event_type=event_pb2.DEVICE_DISCOVERED,
            address="00:11:22:33:44:55",
            name="Device Name",
            message="Device Name",
            timestamp=1633072800000,
            data_hex="001122334455",
            characteristic_uuid="00001101-0000-1000-8000-00805f9b34fb",
            rssi=-60,
        )
