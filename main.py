# gRPC 服务入口：创建、启动并常驻运行 gRPC 服务器
from main.grpc_server import GrpcServer


def grpc_server():
    """启动 gRPC 服务器并阻塞等待，直到收到终止信号或出错"""
    server = None
    try:
        # 创建服务端实例（内部会读取 config/config.yaml 中的配置）
        server = GrpcServer()
        # 启动服务：创建服务器、注册服务实现、绑定端口
        server.start()
        # 阻塞主线程，保持服务常驻运行（没有这行服务会立刻退出）
        server.wait()
    except Exception as e:
        print(f"启动 gRPC 服务器时出错: {e}")
    finally:
        # 构造失败时 server 还是 None，先判空避免二次报错
        if server is not None:
            server.stop()


# 按装订区域中的绿色按钮以运行脚本。
if __name__ == '__main__':
    grpc_server()
