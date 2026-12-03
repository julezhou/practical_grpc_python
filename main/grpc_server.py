# gRPC 服务端：负责创建服务器、注册服务实现、绑定端口并启动/停止服务
from concurrent import futures  # 线程池：gRPC 用它并发处理客户端请求

import grpc  # gRPC 核心库

from proto.generated import agent_pb2_grpc  # protoc 生成的服务注册代码
from main.agent_server import AgentServer  # 蓝牙代理服务实现（注意带上包名 main.）
from main.application_config import config  # 配置单例（小写实例，不是 Config 类）


class GrpcServer:
    """
    gRPC 服务端
    封装服务器的完整生命周期：启动 start()、常驻等待 wait()、停止 stop()
    """

    def __init__(self):
        # 从 config/config.yaml 读取监听地址、端口和线程池大小，读不到时用默认值
        self.host = config.get("grpc.host", "0.0.0.0")
        self.port = config.get("grpc.port", 9090)
        self.max_workers = config.get("grpc.max_workers", 10)
        # gRPC 服务器实例，延迟到 start() 时才创建
        self.server = None

    def start(self):
        """启动 gRPC 服务端：创建服务器、注册服务、绑定端口"""
        print(f"正在启动 gRPC 服务器 {self.host}:{self.port}")
        print(f"最大线程数: {self.max_workers}")
        # 创建 gRPC 服务器（用线程池处理客户端请求）
        self.server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=self.max_workers)
        )
        # 注册服务实现：把 AgentServer 挂到服务器上（注意传 self.server）
        agent_pb2_grpc.add_AgentServiceServicer_to_server(
            AgentServer(),
            self.server
        )
        # 绑定监听地址
        address = f"{self.host}:{self.port}"
        result = self.server.add_insecure_port(address)

        # 返回 0 表示端口绑定失败（例如端口被占用）
        if result == 0:
            raise RuntimeError(f"gRPC 端口绑定失败: {address}")

        self.server.start()
        print(f"gRPC 服务启动成功：{address}")

    def stop(self, grace=5):
        """停止 gRPC 服务端（grace 为优雅关闭的宽限秒数，等待未完成的请求处理完）"""
        print("停止 gRPC 服务器...")
        # 服务器未启动成功时直接跳过，避免二次报错
        if self.server is not None:
            self.server.stop(grace)
        print("gRPC 服务器已停止.")

    def wait(self):
        """阻塞等待 gRPC 服务端终止（让服务保持常驻运行）"""
        print("等待 gRPC 服务器终止...")
        self.server.wait_for_termination()
