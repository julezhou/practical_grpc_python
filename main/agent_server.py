# 蓝牙代理服务：实现 agent.proto 中 AgentService 定义的 RPC 接口
from proto.generated import agent_pb2, agent_pb2_grpc, result_pb2

import main.config.app_info as app_info


class AgentServer(agent_pb2_grpc.AgentServiceServicer):
    """
    蓝牙代理服务
    继承 protoc 生成的 AgentServiceServicer 基类，重写各 RPC 方法的业务逻辑
    """

    def GetHealth(self, request, context):
        """获取蓝牙代理健康状态：返回服务名、版本号和蓝牙运行状态"""
        print("收到Agent健康状态检查！")
        # 构造健康信息响应对象
        return agent_pb2.BluetoothAgentHealthVo(
            # info：通用操作结果（ResultInfo 的字段名是 success，不是 code）
            info=result_pb2.ResultInfo(
                success=True,
                message="success",
                request_id="1234567890"
            ),
            status="Health",  # 服务状态描述
            name=app_info.info.agent_name,  # 应用名称（来自配置文件）
            version=app_info.info.agent_version,  # 应用版本（来自配置文件）
            # ble：蓝牙状态明细（BluetoothAgentStatusDto 定义在 agent_pb2 中）
            ble=agent_pb2.BluetoothAgentStatusDto(
                closed=False,  # 服务未关闭
                scanning=app_info.info.bluetooth_scanning,  # 未在扫描
                discovered_count=app_info.info.bluetooth_device_count,  # 已发现的设备数量
                connected_count=app_info.info.bluetooth_connected_device_count,  # 已连接的设备数量
                connected_devices=app_info.info.bluetooth_connected_device_list  # 已连接设备列表（repeated 字段需要列表，不能传字符串）
            )
        )

    def GetStatus(self, request, context):
        """获取蓝牙代理服务状态：返回蓝牙开关、扫描和连接信息"""
        print("收到Agent状态检查！")
        # 构造状态信息响应对象
        return agent_pb2.BluetoothAgentStatusVo(
            # info：通用操作结果（ResultInfo 的字段名是 success，不是 code）
            info=result_pb2.ResultInfo(
                success=True,
                message="success",
                request_id="1234567890"
            ),
            closed=False,  # 服务未关闭
            scanning=app_info.info.bluetooth_scanning,  # 未在扫描
            discovered_count=app_info.info.bluetooth_device_count,  # 已发现的设备数量
            connected_count=app_info.info.bluetooth_connected_device_count,  # 已连接的设备数量
            connected_devices=app_info.info.bluetooth_connected_device_list  # 已连接设备列表（repeated 字段需要列表，不能传字符串）
        )
