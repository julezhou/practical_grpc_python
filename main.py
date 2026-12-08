# gRPC 服务入口：创建、启动并常驻运行 gRPC 服务器
import os
from pathlib import Path

import main.config.pro_info as pro_info

pro_info.info.project_root = Path(__file__).resolve().parent
pro_info.info.run_env = os.getenv("APP_ENV", "dev")

import main.config.app_info as app_info
from main.bluetooth.bluetooth_runtime import BluetoothRuntime  # 蓝牙运行时类：在独立线程中运行 asyncio 事件循环
from main.bluetooth.bluetooth_manager import BluetoothManager
from main.grpc_server import GrpcServer


async def _register_event():
    """注册蓝牙事件监听：在蓝牙事件循环中执行的协程（submit 只接受协程）"""
    # TODO 在此注册业务需要的事件监听器，事件订阅接口为：
    #   manager.events.subscribe(回调函数)   # manager 即 BluetoothManager 实例
    return None


def bluetooth_server():
    """启动蓝牙服务器并阻塞等待，直到收到终止信号或出错"""
    try:
        runtime = BluetoothRuntime()
        runtime.start()
        runtime.submit(
            _register_event()
        )
        # runtime.wait()
    except Exception as e:
        print(f"启动蓝牙服务器时出错: {e}")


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


def color_bool(value: bool, info: any) -> str:
    color = "\033[32m" if value else "\033[31m"  # 32 绿，31 红
    return f"{color}{info}\033[0m"


# 按装订区域中的绿色按钮以运行脚本。
if __name__ == '__main__':
    # agent基本信息
    print(f"""
    ====== Agent Info ======
    Agent Run Env: {color_bool(pro_info.info.run_env != "dev", pro_info.info.run_env)},
    Agent Name: {app_info.info.agent_name},
    Agent Version: {app_info.info.agent_version},
    Agent Debug: {color_bool(app_info.info.agent_debug, app_info.info.agent_debug)}
    """)
    bluetooth_server()
    print("Bluetooth server started")

    grpc_server()
