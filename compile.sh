#!/usr/bin/env bash
# compile.sh —— gRPC 代码生成脚本（等价于 compile.bat）
# 前置条件：先执行 env_init 准备好虚拟环境与 grpcio-tools
# 执行顺序：env_init → compile.sh → start_app.sh

set -euo pipefail

# 切换到脚本所在目录，等价于 cd /d "%~dp0"
cd "$(dirname "$0")"
echo "[信息] 切换到脚本目录：$(pwd)"

PROTO_DIR="proto"
GENERATED="proto/generated"
PYTHON=".venv/Scripts/python"

# ---------- 检查前置条件 ----------

if [ ! -x "$PYTHON" ]; then
    echo "[错误] 未找到虚拟环境 $PYTHON，请先执行 env_init。"
    exit 1
fi

# 检查 proto 目录下是否存在 .proto 文件
shopt -s nullglob
PROTO_FILES=("$PROTO_DIR"/*.proto)
if [ ${#PROTO_FILES[@]} -eq 0 ]; then
    echo "[错误] 未在 $PROTO_DIR/ 目录下找到 .proto 文件。"
    exit 1
fi

# 确认编译插件 grpcio-tools 已安装
if ! "$PYTHON" -m grpc_tools.protoc --version >/dev/null 2>&1; then
    echo "[错误] 未检测到 grpcio-tools，请先执行 env_init 安装依赖。"
    exit 1
fi

# ---------- 准备输出目录与包标记文件 ----------
mkdir -p "$GENERATED"
[ -f "$PROTO_DIR/__init__.py" ] || : > "$PROTO_DIR/__init__.py"
[ -f "$GENERATED/__init__.py" ] || : > "$GENERATED/__init__.py"

# ---------- 第 1 步：编译 .proto 文件 ----------
for proto in "${PROTO_FILES[@]}"; do
    name="$(basename "$proto")"
    echo "[生成] $name"
    if ! "$PYTHON" -m grpc_tools.protoc \
        -I "$PROTO_DIR" \
        --python_out "$GENERATED" \
        --grpc_python_out "$GENERATED" \
        "$name"; then
        echo "[错误] 编译 $name 失败，请检查 .proto 文件内容。"
        exit 1
    fi
done

# ---------- 第 2 步：改写生成代码中的导入语句 ----------
# 将行首 "import xxx_pb2 as " 改写为 "from . import xxx_pb2 as "
for py in "$GENERATED"/*.py; do
    if ! "$PYTHON" -c '
import re, sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
s = re.sub(r"(?m)^import (\w+_pb2) as ", r"from . import \1 as ", s)
open(p, "w", encoding="utf-8").write(s)
' "$py"; then
        echo "[错误] 导入改写失败：$py"
        exit 1
    fi
done

echo
echo "[完成] gRPC 代码生成成功，输出目录：$GENERATED"
echo "[提示] 下一步请执行 start_app.sh 启动服务。"