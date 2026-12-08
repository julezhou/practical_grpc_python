# 服务入口：初始化配置 → 启动蓝牙运行时 → 注册事件同步 → 常驻运行 gRPC 服务
import os
from pathlib import Path

import main.config.pro_info as pro_info

pro_info.info.project_root = Path(__file__).resolve().parent
pro_info.info.run_env = os.getenv("APP_ENV", "dev")

import main.config.app_info as app_info
from main.bluetooth.bluetooth_runtime import BluetoothRuntime  # 蓝牙运行时类：在独立线程中运行 asyncio 事件循环
from main.grpc_server import GrpcServer


def _on_bluetooth_event(event):
    """
    蓝牙事件同步回调（由蓝牙事件循环线程调用）：
    把扫描/连接等关键事件同步到 app_info 全局状态，
    供 AgentServer 的 GetHealth / GetStatus 接口返回实时数据
    """
    if event.event == "scan_started":
        # 扫描开始：置扫描中标记
        app_info.info.incr_bluetooth_scanning(True)
    elif event.event == "scan_completed":
        # 扫描结束：清除扫描中标记
        app_info.info.incr_bluetooth_scanning(False)
    elif event.event == "device_discovered":
        # 发现设备：登记到设备列表（去重并同步数量）
        app_info.info.add_bluetooth_device_list(event.address)
    elif event.event in ("device_connected", "reconnect_succeeded"):
        # 连接成功 / 重连成功：登记到已连接列表
        app_info.info.add_bluetooth_connected_device_list(event.address)
    elif event.event in ("device_disconnected", "reconnect_exhausted"):
        # 断开 / 重连耗尽：从已连接列表移除
        app_info.info.remove_bluetooth_connected_device_list(event.address)


async def _register_event(manager):
    """注册蓝牙事件监听：在蓝牙事件循环中执行的协程（submit 只接受协程）"""
    # 订阅蓝牙运行时事件，维护全局状态（扫描中 / 设备数量 / 已连接列表）
    manager.events.subscribe(_on_bluetooth_event)
    print("蓝牙事件监听已注册")


def bluetooth_server() -> BluetoothRuntime:
    """启动蓝牙运行时（事件循环 + 蓝牙管理器）并注册业务事件监听"""
    try:
        runtime = BluetoothRuntime()
        runtime.start()
        runtime.submit(
            _register_event(runtime.manager)
        )
    except Exception as e:
        print(f"启动蓝牙服务器时出错: {e}")
        # 蓝牙运行时是全部业务的基础，启动失败则退出程序
        raise SystemExit(1)
    return runtime


def grpc_server(runtime):
    """启动 gRPC 服务器并阻塞等待，直到收到终止信号或出错"""
    server = None
    try:
        # 创建服务端实例（把蓝牙运行时注入设备/事件服务）
        server = GrpcServer(runtime)
        # 启动服务：创建服务器、注册服务实现、绑定端口
        server.start()
        # 阻塞主线程，保持服务常驻运行（没有这行服务会立刻退出）
        server.wait()
    except Exception as e:
        print(f"启动 gRPC 服务器时出错: {e}")
    finally:
        # 构造失败时 server 可能还是 None，先判空避免二次报错
        if server is not None:
            server.stop()
        # 关闭蓝牙运行时：内部会断开全部设备并停止事件循环
        try:
            runtime.stop()
        except Exception as e:
            print(f"停止蓝牙运行时出错: {e}")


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
    # 1. 启动蓝牙运行时：事件循环 + 蓝牙管理器 + 事件状态同步
    runtime = bluetooth_server()
    print("Bluetooth server started")

    # 2. 启动 gRPC 服务（Agent / Device / Event 三类服务已接入蓝牙运行时）
    grpc_server(runtime)
