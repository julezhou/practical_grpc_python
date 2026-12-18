
#!/usr/bin/env bash

# =====================================================================
# compile.sh —— Protobuf 代码生成脚本
# ---------------------------------------------------------------------
# 功能：将根目录 proto/*.proto 编译为 Python 代码
# 输出：src/agent/proto/*_pb2.py
#
# 前置：执行 env_init.sh 安装依赖（含 grpcio-tools）
# 顺序：env_init.sh -> compile.sh -> start_app.sh
#
# 说明：
#   agent.proto 只定义消息，没有 gRPC Service。
#   因此只生成 *_pb2.py，不生成 *_pb2_grpc.py。
# =====================================================================

set -euo pipefail

# ---------- 项目根目录 ----------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$ROOT_DIR"

echo "[信息] 项目根目录：$ROOT_DIR"

# ---------- 目录配置 ----------
PROTO_DIR="$ROOT_DIR/proto"
GENERATED_DIR="$ROOT_DIR/src/agent/proto"

# ---------- Python 虚拟环境 ----------
if [[ -f "$ROOT_DIR/.venv/Scripts/python.exe" ]]; then
    PYTHON="$ROOT_DIR/.venv/Scripts/python.exe"
elif [[ -f "$ROOT_DIR/.venv/Scripts/python" ]]; then
    PYTHON="$ROOT_DIR/.venv/Scripts/python"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON="$ROOT_DIR/.venv/bin/python"
else
    echo "[错误] 未找到项目虚拟环境 Python。"
    echo "[提示] 请先执行 scripts/env_init.sh"
    exit 1
fi

echo "[信息] Python：$PYTHON"

# ---------- 检查 Proto 目录 ----------
if [[ ! -d "$PROTO_DIR" ]]; then
    echo "[错误] Proto 源文件目录不存在：$PROTO_DIR"
    exit 1
fi

# ---------- 查找 Proto 文件 ----------
shopt -s nullglob
PROTO_FILES=("$PROTO_DIR"/*.proto)

if [[ ${#PROTO_FILES[@]} -eq 0 ]]; then
    echo "[错误] 未找到任何 .proto 文件。"
    exit 1
fi

echo "[信息] 找到 ${#PROTO_FILES[@]} 个 Proto 文件。"

# ---------- 检查 grpcio-tools ----------
if ! "$PYTHON" -m grpc_tools.protoc --version >/dev/null 2>&1; then
    echo "[错误] 未检测到 grpcio-tools。"
    echo "[提示] 请先执行 scripts/env_init.sh"
    exit 1
fi

# ---------- 准备输出目录 ----------
mkdir -p "$GENERATED_DIR"

INIT_FILE="$GENERATED_DIR/__init__.py"

if [[ ! -f "$INIT_FILE" ]]; then
    touch "$INIT_FILE"
fi

# ---------- 编译 Proto ----------
for proto in "${PROTO_FILES[@]}"; do

    name="$(basename "$proto")"

    echo "[生成] $name"

    if ! (
        cd "$PROTO_DIR"

        "$PYTHON" -m grpc_tools.protoc \
            -I . \
            --python_out="$GENERATED_DIR" \
            --pyi_out="$GENERATED_DIR" \
            "$name"
    ); then

        echo "[错误] 编译 $name 失败。"
        echo "[提示] 请检查 Proto 语法及依赖文件。"
        exit 1
    fi

done

# ---------- 完成 ----------
echo
echo "================================================"
echo "[完成] Protobuf 代码生成成功！"
echo "[输出] $GENERATED_DIR"
echo "================================================"
echo
echo "[提示] 下一步执行：scripts/start_app.sh"
