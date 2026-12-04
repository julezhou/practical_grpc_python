from proto.generated import device_pb2, device_pb2_grpc, result_pb2, page_pb2


class DeviceService(device_pb2_grpc.DeviceServiceServicer):
    """
    设备服务
    设备服务，提供设备相关功能，如设备信息获取、设备连接、设备数据获取等
    """

    def StartScan(self, request, context):
        """
        开始扫描设备
        :param request:
        :param context:
        :return:
        """
        print("收到开始扫描设备请求！")
        return device_pb2.BluetoothApiConnectVo(
            info=page_pb2.PageInfo(
                success=True,
                count=0,
            ),
            devices=[],
        )

    def ConnectDevice(self, request, context):
        """
        连接设备
        :param request:
        :param context:
        :return:
        """
        print("收到连接设备请求！")
        return device_pb2.BluetoothApiConnectVo(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            already_connected=False,
        )

    def DisconnectDevice(self, request, context):
        """
        断开设备
        :param request:
        :param context:
        :return:
        """
        print("收到断开设备请求！")
        return device_pb2.BluetoothApiConnectVo(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            already_connected=False,
        )

    def WriteCharacteristic(self, request, context):
        """
        写入特征值
        :param request:
        :param context:
        :return:
        """
        print("收到写入特征值请求！")
        return device_pb2.BluetoothApiWriteVo(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            address="00:11:22:33:44:55",
            characteristic_uuid="00001101-0000-1000-8000-00805f9b34fb",
            length=0,
            data_hex="",
            response=False
        )

    def SubscribeCharacteristic(self, request, context):
        """
        订阅特征值
        :param request:
        :param context:
        :return:
        """
        print("收到订阅特征值请求！")
        return device_pb2.BluetoothApiSubscribeVo(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            address="00:11:22:33:44:55",
            characteristic_uuid="00001101-0000-1000-8000-00805f9b34fb",
            subscribed=False,
            already_subscribed=False,
        )

    def UnsubscribeCharacteristic(self, request, context):
        """
        取消订阅特征值
        :param request:
        :param context:
        :return:
        """
        print("收到取消订阅特征值请求！")
        return device_pb2.BluetoothApiSubscribeVo(
            info=result_pb2.ResultInfo(
                success=True,
                message="Success",
                request_id="0",
            ),
            address="00:11:22:33:44:55",
            characteristic_uuid="00001101-0000-1000-8000-00805f9b34fb",
            subscribed=False,
            already_subscribed=False,
        )
