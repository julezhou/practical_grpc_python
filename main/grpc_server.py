# gRPC 服务端：负责创建服务器、注册服务实现、绑定端口并启动/停止服务
import logging
from concurrent import futures  # 线程池：gRPC 用它并发处理客户端请求

import grpc  # gRPC 核心库

import main.config.app_info as app_info

from proto.generated import agent_pb2_grpc, device_pb2_grpc, event_pb2_grpc  # protoc 生成的服务注册代码
from .agent_server import AgentServer  # 蓝牙代理服务实现（健康/状态查询）
from .ble.ble_device import DeviceService  # 设备服务实现（扫描/连接/读写/订阅）
from .ble.ble_event import EventService  # 事件服务实现（事件流推送）

logger = logging.getLogger(__name__)


class GrpcServer:
    """
    gRPC 服务端
    封装服务器的完整生命周期：启动 start()、常驻等待 wait()、停止 stop()
    三类服务（Agent / Device / Event）共用同一个蓝牙运行时
    """

    def __init__(self, runtime):
        """
        :param runtime: BluetoothRuntime 实例；设备与事件服务通过它访问蓝牙管理器
        """
        self.runtime = runtime
        # 从全局配置读取监听地址、端口和线程池大小
        self.host = app_info.info.grpc_host
        self.port = app_info.info.grpc_port
        self.max_workers = app_info.info.grpc_max_workers
        # gRPC 服务器实例，延迟到 start() 时才创建
        self.server = None

    def start(self):
        """启动 gRPC 服务端：创建服务器、注册服务、绑定端口"""
        logger.info("正在启动 gRPC 服务器 %s:%s", self.host, self.port)
        logger.info("最大线程数: %s", self.max_workers)
        # 创建 gRPC 服务器（用线程池处理客户端请求）
        self.server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=self.max_workers)
        )
        # 注册服务实现：把三类服务挂到同一个服务器上
        # Agent 服务：健康与状态查询（读取 app_info 全局状态）
        agent_pb2_grpc.add_AgentServiceServicer_to_server(
            AgentServer(),
            self.server
        )
        # 设备服务：扫描、连接、读写、订阅（桥接到蓝牙运行时）
        device_pb2_grpc.add_DeviceServiceServicer_to_server(
            DeviceService(self.runtime),
            self.server
        )
        # 事件服务：蓝牙事件流订阅（桥接到蓝牙事件管理器）
        event_pb2_grpc.add_EventServiceServicer_to_server(
            EventService(self.runtime),
            self.server
        )
        # 绑定监听地址
        address = f"{self.host}:{self.port}"
        result = self.server.add_insecure_port(address)

        # 返回 0 表示端口绑定失败（例如端口被占用）
        if result == 0:
            raise RuntimeError(f"gRPC 端口绑定失败: {address}")

        self.server.start()
        logger.info("gRPC 服务启动成功：%s", address)

    def stop(self, grace=5):
        """停止 gRPC 服务端（grace 为优雅关闭的宽限秒数，等待未完成的请求处理完）"""
        logger.info("停止 gRPC 服务器...")
        # 服务器未启动成功时直接跳过，避免二次报错
        if self.server is not None:
            self.server.stop(grace)
        logger.info("gRPC 服务器已停止.")

    def wait(self):
        """阻塞等待 gRPC 服务端终止（让服务保持常驻运行）"""
        logger.info("等待 gRPC 服务器终止...")
        self.server.wait_for_termination()
