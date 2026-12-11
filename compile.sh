#!/usr/bin/env bash
# =====================================================================
# compile.sh —— protobuf 代码生成脚本
# ---------------------------------------------------------------------
# 功能：把 proto/agent.proto 编译为 Python 代码（proto/generated/agent_pb2.py）
# 前置：先执行 env_init.sh 安装依赖（含 grpcio-tools）
# 顺序：env_init.sh → compile.sh → start_app.sh
#
# 说明：
#   agent.proto 只定义消息（AgentMessage 等），没有 gRPC service，
#   因此只生成 *_pb2.py，不生成 *_pb2_grpc.py。
# =====================================================================

set -euo pipefail

cd "$(dirname "$0")"
echo "[信息] 切换到脚本目录：$(pwd)"

PROTO_DIR="proto"
GENERATED="proto/generated"

# 兼容 Windows / Linux 虚拟环境路径
if [ -x ".venv/Scripts/python" ]; then
    PYTHON=".venv/Scripts/python"
elif [ -x ".venv/bin/python" ]; then
    PYTHON=".venv/bin/python"
else
    echo "[错误] 未找到虚拟环境 Python，请先执行 env_init.sh。"
    exit 1
fi

# ---------- 检查前置条件 ----------
shopt -s nullglob
PROTO_FILES=("$PROTO_DIR"/*.proto)
if [ ${#PROTO_FILES[@]} -eq 0 ]; then
    echo "[错误] 未在 $PROTO_DIR/ 目录下找到 .proto 文件。"
    exit 1
fi

if ! "$PYTHON" -m grpc_tools.protoc --version >/dev/null 2>&1; then
    echo "[错误] 未检测到 grpcio-tools，请先执行 env_init.sh 安装依赖。"
    exit 1
fi

# ---------- 准备输出目录 ----------
mkdir -p "$GENERATED"
[ -f "$PROTO_DIR/__init__.py" ] || : > "$PROTO_DIR/__init__.py"
[ -f "$GENERATED/__init__.py" ] || : > "$GENERATED/__init__.py"

# ---------- 编译 .proto → agent_pb2.py ----------
for proto in "${PROTO_FILES[@]}"; do
    name="$(basename "$proto")"
    echo "[生成] $name"
    if ! "$PYTHON" -m grpc_tools.protoc \
        -I "$PROTO_DIR" \
        --python_out "$GENERATED" \
        "$name"; then
        echo "[错误] 编译 $name 失败，请检查 .proto 文件内容。"
        exit 1
    fi
done

echo
echo "[完成] protobuf 代码生成成功，输出目录：$GENERATED"
echo "[提示] 下一步请执行 start_app.sh 启动 Agent。"
