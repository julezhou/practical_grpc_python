# 蓝牙代理服务
from proto.generated import agent_pb2, agent_pb2_grpc, result_pb2
from main.application_config import Config


class AgentServer(agent_pb2_grpc.AgentServiceServicer):
    """
    蓝牙代理服务
    """

    def GetHealth(self, request, context):
        print("收到Agent健康状态检查！")
        return agent_pb2.BluetoothAgentHealthVo(
            info=result_pb2.ResultInfo(
                code=True,
                message="success",
                request_id="1234567890"
            ),
            status="Health",
            name=Config.get("app.name"),
            version=Config.get("app.version"),
            ble=agent_pb2.BluetoothAgentStatusDto(
                closed=False,
                scanning=False,
                discovered_count=0,
                connected_count=0,
                connected_devices=""
            )
        )

    """
    获取蓝牙代理服务状态
    """

    def GetStatus(self, request, context):
        print("收到Agent状态检查！")
        return agent_pb2.BluetoothAgentStatusVo(
            info=result_pb2.ResultInfo(
                code=True,
                message="success",
                request_id="1234567890"
            ),
            closed=False,
            scanning=False,
            discovered_count=0,
            connected_count=0,
            connected_devices=""
        )
