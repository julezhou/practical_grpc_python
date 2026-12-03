#!/usr/bin/env bash
# start_app.sh —— 项目启动脚本（等价于 start_app.bat）
#
# 功能说明：
#   1. 指定环境配置：设置 APP_ENV 环境变量。application_config.py
#      启动时会加载 config/config.yaml 主配置，
#      再用 config/config.$APP_ENV.yaml 环境配置覆盖同名项
#   2. 启动前检查：虚拟环境、启动入口、环境配置文件
#   3. 启动服务：运行 python main.py，Ctrl+C 停止
#
# 用法：
#   ./start_app.sh           以默认环境 dev 启动
#   ./start_app.sh prod      以指定环境 prod 启动
#
# 执行顺序：env_init.sh → compile.sh → start_app.sh

set -euo pipefail

# 切换到脚本所在目录
cd "$(dirname "$0")"

PYTHON=".venv/Scripts/python"
MAIN_SCRIPT="main.py"

# ---------- 1/3 指定环境配置 ----------
# 默认使用 dev 环境；命令行参数可覆盖，例如：./start_app.sh prod
APP_ENV="dev"
if [ $# -ge 1 ] && [ -n "$1" ]; then
    APP_ENV="$1"
fi
export APP_ENV

# 关闭 Python 输出缓冲，让服务日志实时显示（含中文日志）
export PYTHONUNBUFFERED=1

# ---------- 2/3 启动前检查 ----------

if [ ! -x "$PYTHON" ]; then
    echo "[错误] 未找到虚拟环境 $PYTHON，请先执行 env_init.sh。"
    exit 1
fi

if [ ! -f "$MAIN_SCRIPT" ]; then
    echo "[错误] 未找到启动入口 $MAIN_SCRIPT。"
    exit 1
fi

# 环境配置是可选项：缺失时只使用 config/config.yaml 主配置
if [ -f "config/config.$APP_ENV.yaml" ]; then
    echo "[信息] 当前环境：$APP_ENV，加载环境配置 config/config.$APP_ENV.yaml"
else
    echo "[提示] 未找到 config/config.$APP_ENV.yaml，将仅使用 config/config.yaml。"
fi

# ---------- 3/3 启动服务 ----------

echo "[启动] 正在启动 gRPC 服务，按 Ctrl+C 停止 ..."
"$PYTHON" "$MAIN_SCRIPT"

# ---------- 退出 ----------

echo "[退出] 服务已停止。"