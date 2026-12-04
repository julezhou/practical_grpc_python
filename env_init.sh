#!/usr/bin/env bash
# env_init.sh —— Python 依赖环境初始化脚本（等价于 env_init.bat）
#
# 功能说明（按执行顺序）：
#   1. 创建 .venv 虚拟环境（已存在则跳过）
#   2. 生成 requirements.txt 依赖清单（已存在则跳过，不会覆盖手工修改）
#   3. 用 pip 按依赖清单把依赖库安装进 .venv（无论清单是新建还是已存在，都执行）
#
# 执行顺序：env_init.sh → compile.sh → start_app.sh

set -euo pipefail

# 切换到脚本所在目录
cd "$(dirname "$0")"

VENV_DIR=".venv"
REQ_FILE="requirements.txt"

# 国内网络下载较慢时，可取消下面一行的注释改用清华镜像源：
# MIRROR="-i https://pypi.tuna.tsinghua.edu.cn/simple"
MIRROR=""

# ---------- 1/3 创建虚拟环境 ----------

# 兼容不同平台：优先找 Linux/macOS 的 bin/python，再找 Windows 的 Scripts/python.exe
if [ -x "$VENV_DIR/bin/python" ]; then
    PYTHON="$VENV_DIR/bin/python"
elif [ -x "$VENV_DIR/Scripts/python.exe" ]; then
    PYTHON="$VENV_DIR/Scripts/python.exe"
elif [ -x "$VENV_DIR/Scripts/python" ]; then
    PYTHON="$VENV_DIR/Scripts/python"
else
    echo "[1/3] 正在创建虚拟环境 $VENV_DIR ..."
    if ! python3 -m venv "$VENV_DIR"; then
        echo "[错误] 创建虚拟环境失败，请确认系统已安装 Python 3 并已加入 PATH。"
        exit 1
    fi
    # 创建后重新探测
    if [ -x "$VENV_DIR/bin/python" ]; then
        PYTHON="$VENV_DIR/bin/python"
    elif [ -x "$VENV_DIR/Scripts/python.exe" ]; then
        PYTHON="$VENV_DIR/Scripts/python.exe"
    else
        echo "[错误] 虚拟环境创建后仍找不到 python 可执行文件。"
        exit 1
    fi
fi
echo "[1/3] 使用解释器：$PYTHON"

# ---------- 2/3 生成依赖清单 ----------
# 首次运行时生成 requirements.txt；文件已存在则保留原内容不覆盖。
# 注意：无论是否新建，第 3 步都会按该清单安装依赖。

if [ -f "$REQ_FILE" ]; then
    echo "[2/3] 已存在 $REQ_FILE，跳过生成，将按现有清单安装依赖。"
else
    echo "[2/3] 正在生成依赖清单 $REQ_FILE ..."
    cat > "$REQ_FILE" <<'EOF'
# 项目 Python 依赖清单，由 env_init.sh 首次运行时生成
# 可手工修改，重新执行 env_init.sh 会按最新清单安装

# gRPC 核心库：提供 gRPC 服务端 / 客户端运行时
grpcio==1.84.0
# protoc 编译插件：compile.sh 生成 gRPC 代码时使用
grpcio-tools==1.84.0
# protobuf 运行时：消息序列化 / 反序列化
protobuf==7.36.2
# YAML 解析库：application_config.py 读取 config 下的配置文件
PyYAML==6.0.4
bleak>=1.0.0
EOF
fi

# ---------- 3/3 安装依赖库 ----------
# 这一步在 if/else 之外，保证 requirements.txt 已存在时也会安装

echo "[3/3] 正在安装依赖库，可能需要几分钟 ..."
"$PYTHON" -m pip install --upgrade pip $MIRROR
if ! "$PYTHON" -m pip install -r "$REQ_FILE" $MIRROR; then
    echo "[错误] 依赖库安装失败。网络较慢时，可启用脚本顶部的国内镜像后重试。"
    exit 1
fi

echo
echo "[完成] 环境初始化成功！"
echo "[提示] 下一步请执行 compile.sh 生成 gRPC 代码。"