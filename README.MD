# practical_grpc_python

基于 Python 的蓝牙代理（Bluetooth Agent）gRPC 服务。项目把 BLE 设备扫描、连接、读写、通知订阅等能力封装成 gRPC 接口，对外提供 Agent 状态查询、设备操作、事件推送三类服务。

底层使用 `bleak` 访问蓝牙适配器，所有蓝牙异步操作统一运行在独立的 asyncio 事件循环线程中；gRPC 服务运行在线程池中，并通过 `BluetoothRuntime.submit()` 把同步请求桥接到蓝牙事件循环。

## 主要功能

- Agent 服务：健康检查、蓝牙运行状态查询（扫描中、已发现数量、已连接数量、已连接设备列表）。
- Device 服务：扫描设备、连接/断开设备、写特征值、订阅/取消订阅特征值通知。
- Event 服务：服务端流式推送蓝牙事件（扫描、发现、连接、断开、写入、通知、重连等）。
- 配置分层：`config/config.yaml` 主配置 + `config/config.{APP_ENV}.yaml` 环境覆盖。
- 自动重连：断开后按指数退避间隔重连，达到上限后发布 `reconnect_exhausted` 事件。
- 线程安全状态：扫描与连接状态通过 `app_info.info` 全局状态维护，并由锁保护。

## 环境要求

- Python 3.10+
- 支持 BLE 的蓝牙适配器及对应系统权限
- Windows 环境建议使用 Git Bash 运行仓库中的 `.sh` 脚本

依赖见 `requirements.txt`：

- `grpcio` / `grpcio-tools`：gRPC 运行时与 proto 编译工具
- `protobuf`：消息序列化
- `PyYAML`：配置加载
- `bleak`：跨平台 BLE 访问

## 快速开始

按顺序执行三个脚本：

```bash
./env_init.sh
./compile.sh
./start_app.sh
```

说明：

1. `env_init.sh`
   - 创建 `.venv` 虚拟环境（已存在则跳过）。
   - 首次运行时生成 `requirements.txt`；文件已存在则保留手工修改。
   - 按 `requirements.txt` 安装依赖。
   - 国内网络较慢时，可取消脚本顶部 `MIRROR` 行的注释改用清华镜像源。

2. `compile.sh`
   - 编译 `proto/*.proto`，生成代码到 `proto/generated/`。
   - 自动把生成代码中的 `import xxx_pb2` 改写为相对导入 `from . import xxx_pb2`。
   - 修改 `.proto` 文件后需要重新执行本脚本。

3. `start_app.sh [环境名]`
   - 默认以 `dev` 环境启动，也可指定环境名，例如 `./start_app.sh prod`。
   - 设置 `APP_ENV`，加载 `config/config.{APP_ENV}.yaml`（文件不存在时只使用主配置）。
   - 启动 `main.py`，按 `Ctrl+C` 停止服务。

> 注意：当前 `.sh` 脚本中的解释器路径写为 `.venv/Scripts/python`，主要面向 Windows + Git Bash。Linux/macOS 下需改成 `.venv/bin/python`，或手工执行等价命令。

## 手动启动

如果不想使用脚本，可在项目根目录执行：

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m grpc_tools.protoc -I proto --python_out=proto/generated --grpc_python_out=proto/generated proto/agent.proto proto/device.proto proto/event.proto
APP_ENV=dev .venv/Scripts/python main.py
```

手工用 `protoc` 生成代码后，还需要把 `proto/generated/*_pb2_grpc.py` 中的 `import xxx_pb2 as ...` 改成 `from . import xxx_pb2 as ...`，否则包内导入会失败。建议直接使用 `compile.sh` 完成这一步。

默认监听地址为 `127.0.0.1:50051`。

## 配置说明

主配置文件为 `config/config.yaml`，可创建 `config/config.{APP_ENV}.yaml` 覆盖同名配置项（递归合并）。常用配置：

| 配置路径 | 默认值 | 说明 |
| --- | --- | --- |
| `app.name` | Bluetooth Agent | 应用名称，Agent 接口返回 |
| `app.version` | 1.0.0 | 应用版本，Agent 接口返回 |
| `app.debug` | true | 调试开关 |
| `grpc.host` | 127.0.0.1 | gRPC 监听地址；`0.0.0.0` 表示监听所有网卡 |
| `grpc.port` | 50051 | gRPC 监听端口 |
| `grpc.max_workers` | 10 | gRPC 请求处理线程池大小 |
| `bluetooth.scan.timeout` | 10 | 默认扫描时长（秒） |
| `bluetooth.connect.timeout` | 15 | 连接超时（秒） |
| `bluetooth.connect.max_count` | 10 | 最大连接设备数 |
| `bluetooth.reconnect.auto` | true | 是否自动重连 |
| `bluetooth.reconnect.interval` | 5 | 初始重连间隔（秒） |
| `bluetooth.reconnect.interval_max` | 60 | 最大重连间隔（秒） |
| `bluetooth.reconnect.attempt_max` | 10 | 最大重连次数 |
| `logging.level` | INFO | 日志级别 |
| `logging.file` | logs/app.log | 日志文件路径（相对路径基于项目根目录） |
| `logging.max_bytes` | 10485760 | 单个日志文件最大字节数 |
| `logging.backup_count` | 5 | 轮转日志文件保留数量 |

`config.yaml` 中的 `server.port` 当前未被服务代码使用，实际 gRPC 端口由 `grpc.port` 决定。

## 日志

日志在 `main.py` 启动时由 `main/config/logging_config.py` 统一初始化，读取 `config.yaml` 的 `logging` 段：

- 同时输出到控制台和 `logs/app.log`（相对路径基于项目根目录）。
- 控制台保留 ANSI 颜色码（例如启动横幅中的环境/调试状态着色），文件日志会自动去除颜色码。
- 文件按大小轮转：`logging.max_bytes` 控制单文件大小，`logging.backup_count` 控制保留份数。
- 级别由 `logging.level` 控制，低于该级别的日志不会输出。
- 文件日志初始化失败时服务仍会启动，仅保留控制台日志。
- `logs/` 已加入 `.gitignore`，不会提交到版本库。

此前项目只在各模块中调用 `logging.getLogger(__name__)`，没有初始化根日志器：根日志器默认没有 handler，且默认级别为 WARNING，因此 `logger.info()` 不会输出，也不会生成日志文件。现在启动流程会自动完成初始化。

## gRPC 接口

Proto 定义位于 `proto/`，生成代码位于 `proto/generated/`（由 `compile.sh` 生成，不建议手工修改）。

### AgentService

| 方法 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- |
| `GetHealth` | `google.protobuf.Empty` | `BluetoothAgentHealthVo` | 返回服务名、版本、状态及蓝牙状态明细 |
| `GetStatus` | `google.protobuf.Empty` | `BluetoothAgentStatusVo` | 返回蓝牙开关、扫描状态、设备数量和已连接设备列表 |

### DeviceService

| 方法 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- |
| `StartScan` | `IntegerBo` | `DevicePage` | 扫描 `timeout` 秒并返回设备列表 |
| `ConnectDevice` | `ConnectBo` | `BluetoothApiConnectVo` | 连接指定地址的设备 |
| `DisconnectDevice` | `DisconnectBo` | `BluetoothApiConnectVo` | 断开设备并取消自动重连 |
| `WriteCharacteristic` | `WriteCharacteristicBo` | `BluetoothApiWriteVo` | 向指定特征写入十六进制数据 |
| `SubscribeCharacteristic` | `SubscribeBo` | `BluetoothApiSubscribeVo` | 订阅特征值通知 |
| `UnsubscribeCharacteristic` | `SubscribeBo` | `BluetoothApiSubscribeVo` | 取消订阅特征值通知 |

### EventService

| 方法 | 请求 | 响应 | 说明 |
| --- | --- | --- | --- |
| `SubscribeEvents` | `EventSubscribeRequest` | `stream BluetoothEvent` | 服务端流式推送蓝牙事件 |

`EventSubscribeRequest.client_id` 仅用于服务端日志和诊断。

## 客户端示例

健康检查：

```python
import grpc
from google.protobuf.empty_pb2 import Empty

from proto.generated import agent_pb2_grpc

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    stub = agent_pb2_grpc.AgentServiceStub(channel)
    print(stub.GetHealth(Empty()))
```

扫描设备：

```python
import grpc

from proto.generated import device_pb2, device_pb2_grpc

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    stub = device_pb2_grpc.DeviceServiceStub(channel)
    result = stub.StartScan(device_pb2.IntegerBo(timeout=10))
    print(result.success, result.count)
    for device in result.devices:
        print(device.address, device.name, device.rssi)
```

订阅事件流：

```python
import grpc

from proto.generated import event_pb2, event_pb2_grpc

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    stub = event_pb2_grpc.EventServiceStub(channel)
    request = event_pb2.EventSubscribeRequest(client_id="python-demo")
    for event in stub.SubscribeEvents(request):
        name = event_pb2.EventType.Name(event.event_type)
        print(name, event.address, event.event_message, event.data_hex)
```

## 事件类型

`SubscribeEvents` 推送的 `event_type` 枚举包括：

- `DEVICE_DISCOVERED`：发现设备
- `SCAN_STARTED` / `SCAN_COMPLETED`：扫描开始/完成
- `DEVICE_CONNECTED` / `DEVICE_DISCONNECTED`：设备连接/断开
- `DATA_WRITTEN`：特征值写入成功
- `NOTIFICATION`：收到设备通知
- `RECONNECT_ATTEMPT` / `RECONNECT_SUCCESS` / `RECONNECT_EXHAUSTED`：重连尝试/成功/次数耗尽
- `UNKNOWN`：未映射的内部事件

`BluetoothEvent` 中的 `timestamp` 为 Unix 秒级时间戳；`data_hex` 为十六进制字符串，通知事件同时返回 `characteristic_uuid` 和 `rssi`（如果设备提供）。

## 目录结构

```text
practical_grpc_python/
├── config/
│   └── config.yaml
├── main/
│   ├── __init__.py
│   ├── agent_server.py
│   ├── grpc_server.py
│   ├── ble/
│   │   ├── ble_device.py
│   │   └── ble_event.py
│   ├── bluetooth/
│   │   ├── bluetooth_config.py
│   │   ├── bluetooth_connection.py
│   │   ├── bluetooth_device.py
│   │   ├── bluetooth_event.py
│   │   ├── bluetooth_exception.py
│   │   ├── bluetooth_manager.py
│   │   └── bluetooth_runtime.py
│   └── config/
│       ├── __init__.py
│       ├── app_config.py
│       ├── app_info.py
│       ├── logging_config.py
│       └── pro_info.py
├── proto/
│   ├── __init__.py
│   ├── agent.proto
│   ├── device.proto
│   ├── event.proto
│   └── generated/
│       ├── __init__.py
│       ├── agent_pb2.py
│       ├── agent_pb2_grpc.py
│       ├── device_pb2.py
│       ├── device_pb2_grpc.py
│       ├── event_pb2.py
│       └── event_pb2_grpc.py
├── main.py
├── compile.sh
├── env_init.sh
├── start_app.sh
├── generate_structure.py
├── requirements.txt
├── README.MD
└── 项目目录结构.md
```

`generate_structure.py` 用于重新生成 `项目目录结构.md`；它会自动忽略 `.venv`、`.git`、`.idea`、`__pycache__` 等目录。

## 架构说明

```text
main.py
  ├─ 初始化 pro_info / 日志 / app_info（项目根目录、运行环境、配置）
  ├─ 启动 BluetoothRuntime
  │    └─ 独立线程 + asyncio 事件循环 + BluetoothManager（bleak）
  ├─ 注册事件监听，把扫描/连接事件同步到全局状态
  └─ 启动 GrpcServer 并阻塞等待
         ├─ AgentServer      → 读取 app_info 全局状态
         ├─ DeviceService    → runtime.submit(协程) → 蓝牙事件循环
         └─ EventService     → 每个客户端独立队列 → 服务端流式推送
```

`BluetoothRuntime` 是唯一的蓝牙事件循环入口。`DeviceService` 的所有方法都是 gRPC 同步方法，内部通过 `runtime.submit(coroutine, timeout=...)` 把 bleak 异步操作提交到蓝牙线程执行并等待结果。

`EventService` 为每个订阅客户端创建独立队列，蓝牙事件回调只负责入队，避免慢客户端阻塞事件循环；客户端断开时会自动取消订阅。

## 注意事项

- 服务使用 `add_insecure_port()` 启动，没有 TLS 和认证，不要直接暴露到公网。
- `ConnectBo.auto_reconnect` 字段目前在服务端未使用；自动重连由 `bluetooth.reconnect.auto` 配置控制。
- 扫描、连接等 bleak 操作依赖本机蓝牙硬件和权限；无适配器时相关 RPC 会通过 `success=false` 和 `message` 返回错误。
- 修改 `.proto` 后必须重新执行 `compile.sh`，否则生成代码与接口定义不一致。
- 生成代码位于 `proto/generated/`，其中的相对导入由 `compile.sh` 自动改写，不要手工编辑或提交前随意覆盖。
