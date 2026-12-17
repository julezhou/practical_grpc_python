
#!/usr/bin/env bash

# =====================================================================
# env_init.sh —— Python 依赖环境初始化脚本
# ---------------------------------------------------------------------
# 功能：
#   1. 自动定位项目根目录
#   2. 创建 .venv 虚拟环境（已存在则复用）
#   3. 检查 requirements.txt 是否存在
#   4. 升级 pip
#   5. 安装 requirements.txt 中的依赖
#
# 平台：
#   Linux / macOS / Windows Git Bash
#
# 执行顺序：
#   env_init.sh -> compile.sh -> start_app.sh
# =====================================================================

set -euo pipefail

# ---------- 1. 定位项目根目录 ----------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$ROOT_DIR"

echo "[信息] 项目根目录：$ROOT_DIR"

# ---------- 2. 目录配置 ----------

VENV_DIR="$ROOT_DIR/.venv"
REQ_FILE="$ROOT_DIR/requirements.txt"

# ---------- 3. pip 镜像配置 ----------

# 默认使用官方 PyPI。
# 国内网络较慢时，可以设置：
# export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

PIP_INDEX_URL="${PIP_INDEX_URL:-}"

PIP_ARGS=()

if [[ -n "$PIP_INDEX_URL" ]]; then
    PIP_ARGS+=(--index-url "$PIP_INDEX_URL")
    echo "[信息] 使用 pip 镜像：$PIP_INDEX_URL"
fi

# ---------- 4. 检查 requirements.txt ----------

if [[ ! -f "$REQ_FILE" ]]; then
    echo "[错误] 未找到 requirements.txt"
    echo "[路径] $REQ_FILE"
    echo "[提示] 请先创建项目依赖清单。"
    exit 1
fi

# ---------- 5. 检查虚拟环境 ----------

PYTHON=""

if [[ -x "$VENV_DIR/bin/python" ]]; then
    PYTHON="$VENV_DIR/bin/python"

elif [[ -x "$VENV_DIR/Scripts/python.exe" ]]; then
    PYTHON="$VENV_DIR/Scripts/python.exe"

elif [[ -x "$VENV_DIR/Scripts/python" ]]; then
    PYTHON="$VENV_DIR/Scripts/python"
fi

# ---------- 6. 创建虚拟环境 ----------

if [[ -z "$PYTHON" ]]; then

    echo "[1/3] 正在创建虚拟环境..."

    PYTHON_BOOTSTRAP=()

    if command -v python3 >/dev/null 2>&1; then
        PYTHON_BOOTSTRAP=(python3)

    elif command -v python >/dev/null 2>&1; then
        PYTHON_BOOTSTRAP=(python)

    elif command -v py >/dev/null 2>&1; then
        PYTHON_BOOTSTRAP=(py -3)

    else
        echo "[错误] 未找到 Python，请先安装 Python 3。"
        exit 1
    fi

    if ! "${PYTHON_BOOTSTRAP[@]}" -m venv "$VENV_DIR"; then
        echo "[错误] 虚拟环境创建失败。"
        exit 1
    fi

    # 重新检测虚拟环境解释器

    if [[ -x "$VENV_DIR/bin/python" ]]; then
        PYTHON="$VENV_DIR/bin/python"

    elif [[ -x "$VENV_DIR/Scripts/python.exe" ]]; then
        PYTHON="$VENV_DIR/Scripts/python.exe"

    elif [[ -x "$VENV_DIR/Scripts/python" ]]; then
        PYTHON="$VENV_DIR/Scripts/python"

    else
        echo "[错误] 虚拟环境创建成功，但未找到 Python 解释器。"
        exit 1
    fi

else

    echo "[1/3] 检测到已有虚拟环境，直接复用。"

fi

echo "[信息] Python 解释器：$PYTHON"

# ---------- 7. 检查 Python 和 pip ----------

"$PYTHON" --version

if ! "$PYTHON" -m pip --version >/dev/null 2>&1; then
    echo "[错误] 当前虚拟环境没有 pip。"
    echo "[提示] 请检查 Python venv 安装情况。"
    exit 1
fi

# ---------- 8. 升级 pip ----------

echo
echo "[2/3] 正在升级 pip..."

if ! "$PYTHON" -m pip install --upgrade pip "${PIP_ARGS[@]}"; then
    echo "[错误] pip 升级失败。"
    exit 1
fi

# ---------- 9. 安装项目依赖 ----------

echo
echo "[3/3] 正在安装项目依赖..."

if ! "$PYTHON" -m pip install -r "$REQ_FILE" "${PIP_ARGS[@]}"; then
    echo "[错误] 依赖安装失败。"
    echo "[提示] 请检查网络、依赖版本和 requirements.txt。"
    exit 1
fi

# ---------- 10. 完成 ----------

echo
echo "================================================"
echo "[完成] Python 环境初始化成功！"
echo "================================================"
echo "[环境] $VENV_DIR"
echo "[解释器] $PYTHON"
echo "[依赖] $REQ_FILE"
echo
echo "[下一步] 执行 scripts/compile.sh"
