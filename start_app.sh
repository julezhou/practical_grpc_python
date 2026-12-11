#!/usr/bin/env bash
# =====================================================================
# start_app.sh —— Python 蓝牙 Agent 启动脚本
# ---------------------------------------------------------------------
# 功能：
#   1. 设置 APP_ENV，加载 config/config.yaml 与 config/config.$APP_ENV.yaml
#   2. 检查虚拟环境与启动入口
#   3. 运行 main.py（Ctrl+C 优雅停机）
#
# 用法：
#   ./start_app.sh           # 默认 dev 环境
#   ./start_app.sh prod      # 指定 prod 环境
#
# 顺序：env_init.sh → compile.sh → start_app.sh
# =====================================================================

set -euo pipefail

cd "$(dirname "$0")"

MAIN_SCRIPT="main.py"

# 兼容 Windows / Linux 虚拟环境路径
if [ -x ".venv/Scripts/python" ]; then
    PYTHON=".venv/Scripts/python"
elif [ -x ".venv/bin/python" ]; then
    PYTHON=".venv/bin/python"
else
    echo "[错误] 未找到虚拟环境 Python，请先执行 env_init.sh。"
    exit 1
fi

# ---------- 1/3 指定环境 ----------
APP_ENV="dev"
if [ $# -ge 1 ] && [ -n "$1" ]; then
    APP_ENV="$1"
fi
export APP_ENV

# 关闭输出缓冲，让中文日志实时显示
export PYTHONUNBUFFERED=1

# ---------- 2/3 启动前检查 ----------
if [ ! -f "$MAIN_SCRIPT" ]; then
    echo "[错误] 未找到启动入口 $MAIN_SCRIPT。"
    exit 1
fi

if [ -f "config/config.$APP_ENV.yaml" ]; then
    echo "[信息] 当前环境：$APP_ENV，加载 config/config.$APP_ENV.yaml"
else
    echo "[提示] 未找到 config/config.$APP_ENV.yaml，仅使用 config/config.yaml。"
fi

# ---------- 3/3 启动 Agent ----------
echo "[启动] 正在启动蓝牙 Agent，按 Ctrl+C 停止 ..."
"$PYTHON" "$MAIN_SCRIPT"

echo "[退出] Agent 已停止。"
