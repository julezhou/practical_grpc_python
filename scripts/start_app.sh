
#!/usr/bin/env bash

# =====================================================================
# start_app.sh —— Python Bluetooth Agent 启动脚本
#
# 功能：
#   1. 自动定位项目根目录
#   2. 设置 APP_ENV
#   3. 自动识别 Windows / Linux / macOS 虚拟环境
#   4. 检查 Python 环境
#   5. 设置 Python 模块搜索路径
#   6. 检查启动入口
#   7. 检查 YAML 配置文件
#   8. 启动 Python 模块
#
# 用法：
#   bash scripts/start_app.sh
#   bash scripts/start_app.sh dev
#   bash scripts/start_app.sh test
#   bash scripts/start_app.sh prod
# =====================================================================

set -Eeuo pipefail

# ---------- 1. 定位项目根目录 ----------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$ROOT_DIR"

echo "[信息] 项目根目录：$ROOT_DIR"

# ---------- 2. 环境配置 ----------

APP_ENV="${1:-dev}"

if [[ $# -gt 1 ]]; then
    echo "[错误] 参数过多。"
    echo "[用法] bash scripts/start_app.sh [dev|test|prod]"
    exit 1
fi

case "$APP_ENV" in
    dev|test|prod)
        ;;
    *)
        echo "[错误] 不支持的运行环境：$APP_ENV"
        echo "[允许] dev、test、prod"
        exit 1
        ;;
esac

export APP_ENV
export PYTHONUNBUFFERED=1

echo "[信息] 当前运行环境：$APP_ENV"

# ---------- 3. 检查虚拟环境 ----------

VENV_DIR="$ROOT_DIR/.venv"
PYTHON=""

# Linux / macOS
if [[ -x "$VENV_DIR/bin/python" ]]; then
    PYTHON="$VENV_DIR/bin/python"

# Windows Git Bash
elif [[ -x "$VENV_DIR/Scripts/python.exe" ]]; then
    PYTHON="$VENV_DIR/Scripts/python.exe"

elif [[ -x "$VENV_DIR/Scripts/python" ]]; then
    PYTHON="$VENV_DIR/Scripts/python"
fi

if [[ -z "$PYTHON" ]]; then
    echo "[错误] 未找到虚拟环境 Python。"
    echo "[提示] 请先执行 scripts/env_init.sh"
    exit 1
fi

export PYTHON

echo "[信息] Python：$PYTHON"

# ---------- 4. 检查 Python 环境 ----------

echo "[检查] Python 环境..."

if ! "$PYTHON" --version; then
    echo "[错误] Python 解释器无法运行。"
    exit 1
fi

"$PYTHON" -c "
import sys
print('[信息] Python 版本：', sys.version.split()[0])
print('[信息] Python 路径：', sys.executable)
"

# ---------- 5. 设置 Python 模块搜索路径 ----------

export PYTHONPATH="$ROOT_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

echo "[信息] Python 模块搜索路径：$ROOT_DIR/src"

# ---------- 6. 检查启动入口 ----------

MAIN_MODULE="agent.main"
MAIN_FILE="$ROOT_DIR/src/agent/main.py"

if [[ ! -f "$MAIN_FILE" ]]; then
    echo "[错误] 未找到启动入口：$MAIN_FILE"
    exit 1
fi

echo "[成功] 启动入口检查通过。"

# ---------- 7. 检查配置文件 ----------

CONFIG_DIR="$ROOT_DIR/src/agent/resources/config"

BASE_CONFIG="$CONFIG_DIR/config.yaml"
ENV_CONFIG="$CONFIG_DIR/config.${APP_ENV}.yaml"

if [[ ! -f "$BASE_CONFIG" ]]; then
    echo "[错误] 未找到默认配置文件：$BASE_CONFIG"
    exit 1
fi

echo "[成功] 默认配置文件检查通过。"

if [[ -f "$ENV_CONFIG" ]]; then
    echo "[信息] 环境配置文件：$ENV_CONFIG"
else
    echo "[提示] 未找到环境配置文件：$ENV_CONFIG"
    echo "[提示] 将使用默认配置。"
fi

# ---------- 8. 启动 Agent ----------

echo
echo "================================================"
echo "[启动] Python Bluetooth Agent"
echo "[环境] $APP_ENV"
echo "[模式] $MAIN_MODULE"
echo "[Python] $PYTHON"
echo "[PYTHONPATH] $PYTHONPATH"
echo "================================================"
echo "[提示] 按 Ctrl+C 停止程序。"
echo

exec "$PYTHON" -m "$MAIN_MODULE"
