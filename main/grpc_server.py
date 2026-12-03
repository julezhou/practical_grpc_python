# gRPC 服务端
from main.application_config import Config
from agent_server import AgentServer


class GrpcServer:
    """
    gRPC 服务端
    """

    def __init__(self):
        self.host = Config.get("grpc.host")
        self.port = Config.get("grpc.port")
        self.max_workers = Config.get("grpc.max_workers", 10)

    """
    启动 gRPC 服务端
    """

    def start(self):
        print(f"正在启动 gRPC 服务器 {self.host}:{self.port}")
        print(f"最大线程数: {self.max_workers}")
        # 创建 gRPC 服务器
        self.server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=self.max_workers)
        )
        # 注册服务
        agent_pb2_grpc.add_AgentServiceServicer_to_server(
            AgentServer(),
            server
        )
        # 绑定监听地址
        address = f"{self.host}:{self.port}"
        result = self.server.add_insecure_port(address)

        if result == 0:
            raise RuntimeError(f"gRPC 端口绑定失败: {address}")

        self.server.start()
        # self.server.wait_for_termination()
        print(f"gRPC 服务启动成功：{address}")

    """
    停止 gRPC 服务端
    """

    def stop(self, grace=5):
        print("停止 gRPC 服务器...")
        self.server.stop(5)
        print("gRPC 服务器已停止.")

    """
    等待 gRPC 服务端终止
    """

    def wait(self):
        print("等待 gRPC 服务器终止...")
        self.server.wait_for_termination()
