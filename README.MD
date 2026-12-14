# practical_grpc_python
-- Version 2.0 End

基于 Python 的**蓝牙 Agent**（Bluetooth Agent）本地服务。  
在总体架构 `Web —— HTTP/WebSocket —— Java —— MQTT —— Python Agent` 中承担最右端：
通过本机蓝牙适配器执行扫描、连接、GATT 读写、通知订阅，并将结果按
[`proto/agent.proto`](proto/agent.proto) 约定的 `AgentMessage` 信封经 MQTT 上报给 Java 服务。

---

## 主要功能（对齐 agent.proto 全量能力）

| 分类 | 能力 |
| --- | --- |
| 会话 | AgentHello 上线握手、AgentWelcome 接入确认、会话代数管理 |
| 保活 | AgentHeartbeat / AgentHeartbeatAck（含内存、CPU、扫描数、连接数） |
| 状态 | AgentStatusReport（活跃扫描、已连接设备、适配器） |
| 扫描 | StartScan / StopScan，支持 Service UUID、名称前缀过滤、重复广播策略 |
| 连接 | ConnectDevice / DisconnectDevice，连接超时、自动恢复通知订阅 |
| GATT | ReadCharacteristic / WriteCharacteristic（with_response 可选） |
| 通知 | StartNotify / StopNotify，通知数据经 DeviceNotificationEvent 上行 |
| 事件 | ScanEvent（started/progress/completed/failed）、DeviceEvent（discovered/updated/connected/disconnected/notification） |
| 命令可靠性 | CommandAck（RECEIVED/ACCEPTED/REJECTED/DUPLICATE）、CommandResult（SUCCEEDED/FAILED 等） |
| 服务端通知 | ServerNotice：会话替换、强制断开、配置变更、升级提示 |
| 自动重连 | 意外断开后指数退避重连，耗尽后上报 disconnected |

---

## 解耦设计（摘要）

```
main.py                    进程入口 / 模块装配
main/config/               配置加载与全局状态
main/core/                 EventBus + 统一错误模型
main/protocol/             agent.proto 信封构建/解析 + 领域对象转换
main/transport/            MQTT 连接与二进制收发
main/bluetooth/            bleak 扫描/连接/GATT（不感知协议与 MQTT）
main/agent/                业务编排：会话、命令、事件桥、心跳
```

- **蓝牙层**只发 `BluetoothEvent`，经 `EventBus` 解耦。
- **协议层**只做 `AgentMessage` 编解码，不碰网络。
- **传输层**只搬运字节，不理解 protobuf 语义。
- **业务层**是唯一组装点。

详细的模块调用关系与每一项功能的数据流转见
**[docs/架构与数据流.md](docs/架构与数据流.md)**。

---

## 环境要求

- Python 3.10+（开发验证版本 3.12）
- 支持 BLE 的蓝牙适配器及系统权限（Windows 请在设置中允许应用使用蓝牙）
- 可访问的 MQTT Broker（默认 `127.0.0.1:1883`，与 Java 端 `app.mqtt` 保持一致）
- Windows 建议使用 Git Bash 执行仓库内 `.sh` 脚本

### Python 依赖（requirements.txt）

| 包 | 用途 |
| --- | --- |
| `protobuf` | AgentMessage 序列化 |
| `paho-mqtt` | MQTT 传输 |
| `bleak` | 跨平台 BLE |
| `PyYAML` | 配置加载 |
| `psutil` | 心跳指标（可选，缺失自动降级） |
| `grpcio-tools` | 仅开发期编译 proto |

---

## 快速开始

```bash
./env_init.sh      # 1. 创建 .venv 并安装依赖
./compile.sh       # 2. 编译 proto/agent.proto → proto/generated/agent_pb2.py
./start_app.sh     # 3. 启动 Agent（默认 APP_ENV=dev）
```

指定环境：

```bash
./start_app.sh prod
```

停止：`Ctrl+C`（触发优雅停机：停心跳 → 断 MQTT → 关蓝牙）。

### 手动启动

```bash
python -m venv .venv
# Windows
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m grpc_tools.protoc -I proto --python_out=proto/generated proto/agent.proto
APP_ENV=dev .venv/Scripts/python main.py
```

> Linux / macOS 将 `.venv/Scripts/python` 换成 `.venv/bin/python`。

---

## 配置说明（config/config.yaml）

| 配置路径 | 默认值 | 说明 |
| --- | --- | --- |
| `app.tenant_id` | default-tenant | 租户 ID（MQTT 主题段） |
| `app.agent_id` | agent-local-001 | Agent 唯一 ID（MQTT 主题段） |
| `app.version` | 1.0.0 | AgentHello 上报的软件版本 |
| `mqtt.host` / `mqtt.port` | 127.0.0.1:1883 | Broker 地址 |
| `mqtt.username` / `password` | agent_service / admin | 认证 |
| `mqtt.tls.enabled` | false | 生产建议开启 TLS |
| `heartbeat.interval_seconds` | 30 | 心跳间隔（Welcome 可下发新值） |
| `heartbeat.status_report_every` | 3 | 每 N 次心跳附带一次状态报告 |
| `bluetooth.scan.timeout` | 10 | 默认扫描秒数 |
| `bluetooth.scan.progress_interval` | 2 | 扫描进度事件间隔 |
| `bluetooth.connect.timeout` | 15 | 默认连接超时（秒） |
| `bluetooth.connect.max_count` | 10 | 最大同时连接数 |
| `bluetooth.reconnect.auto` | true | 意外断开自动重连 |
| `bluetooth.reconnect.*` | 5 / 60 / 10 | 重连间隔、上限、最大次数 |
| `logging.*` | INFO / logs/app.log | 日志级别、文件、轮转 |

环境覆盖文件：`config/config.{APP_ENV}.yaml`（递归合并覆盖同名项）。

---

## 通信协议（与 Java 的消息格式）

所有 MQTT Payload 均为 `AgentMessage` protobuf 二进制：

```
AgentMessage {
  protocol_version = "1.0"
  message_id       = UUID
  tenant_id / agent_id
  session_generation          # Welcome 分配
  sent_at / correlation_id    # correlation_id = command_id（ACK/Result）
  oneof body {
    hello / welcome / heartbeat / heartbeat_ack
    command / command_ack / command_result
    device_event / scan_event / status_report / notice
  }
}
```

主题：

| 方向 | 主题 |
| --- | --- |
| Agent → Java | `agent/{tenant_id}/{agent_id}/up` |
| Java → Agent | `agent/{tenant_id}/{agent_id}/down` |

完整字段语义见 [`proto/agent.proto`](proto/agent.proto) 注释。

### 命令一览（AgentCommand.action）

| action | 结果类型 | 说明 |
| --- | --- | --- |
| `start_scan` | DeviceOperationResult | 扫描期间持续上行 ScanEvent / DeviceEvent |
| `stop_scan` | DeviceOperationResult | 提前结束扫描 |
| `connect_device` | DeviceOperationResult | `auto_subscribe_notifications` 恢复历史订阅 |
| `disconnect_device` | DeviceOperationResult | 主动断开并停止重连 |
| `read_characteristic` | CharacteristicReadResult | 返回 `data` 字节 |
| `write_characteristic` | CharacteristicWriteResult | 返回 `bytes_written` |
| `start_notify` | DeviceOperationResult | 后续数据走 DeviceNotificationEvent |
| `stop_notify` | DeviceOperationResult | 取消订阅 |

---

## 日志

启动时由 `main/config/logging_config.py` 初始化：

- 控制台 + `logs/app.log`（相对项目根目录）
- 控制台保留 ANSI 颜色，文件日志自动去除颜色码
- 按大小轮转：`logging.max_bytes` × `logging.backup_count`
- `logs/` 已在 `.gitignore` 中

---

## 目录结构

```text
practical_grpc_python/
├── config/config.yaml
├── docs/架构与数据流.md
├── main/
│   ├── agent/          # 业务编排（会话、命令、事件桥、心跳）
│   ├── bluetooth/      # BLE 能力（扫描、连接、GATT、运行时）
│   ├── config/         # 配置与全局状态
│   ├── core/           # EventBus、错误模型
│   ├── protocol/       # AgentMessage 信封与转换
│   └── transport/      # MQTT 传输
├── proto/
│   ├── agent.proto
│   └── generated/agent_pb2.py
├── main.py
├── compile.sh
├── env_init.sh
├── start_app.sh
├── requirements.txt
└── README.MD
```

---

## 注意事项

1. **安全**：MQTT 默认无 TLS；生产环境请开启 `mqtt.tls.enabled` 并配置证书。
2. **单扫描**：同一适配器同时只允许一个扫描任务；重复 `start_scan` 返回
   `ERROR_CODE_SCAN_ALREADY_RUNNING`。
3. **设备 ID**：当前以 BLE 地址作为 Agent 范围内 `device_id`（proto 不建议作全局 ID）。
4. **命令过期**：`AgentCommand.expires_at` 早于当前时间将被拒绝并回 `COMMAND_EXPIRED`。
5. **会话替换**：收到 `SERVER_NOTICE_TYPE_SESSION_REPLACED` 后进程自动退出，避免双活。
6. **修改 proto 后必须重新执行 `./compile.sh`**，否则 `agent_pb2.py` 与契约不一致。
7. **无蓝牙硬件时**：服务仍可启动并完成 MQTT 握手与心跳；扫描/连接类命令会返回失败结果。

---

## 开发说明

- 全部业务代码使用**中文注释**，按模块职责拆分文件。
- 蓝牙层单元可脱离 MQTT 测试（只依赖 `EventBus`）。
- 协议层可用 `EnvelopeBuilder` + `parse_downlink` 做消息往返自测。
- 详细的调用关系与数据流图见 [docs/架构与数据流.md](docs/架构与数据流.md)。
