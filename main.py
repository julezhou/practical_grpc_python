from main.grpc_server import GrpcServer

def grpc_server():
    try:
        server = GrpcServer()
        server.start()

    except Exception as e:
        print(f"启动 gRPC 服务器时出错: {e}")
    finally:
        server.stop()


# 按装订区域中的绿色按钮以运行脚本。
if __name__ == '__main__':
    grpc_server()
