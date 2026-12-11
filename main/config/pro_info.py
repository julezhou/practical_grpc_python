# 用于存放该程序 项目信息
from pathlib import Path
from dataclasses import dataclass
from typing import Union


@dataclass
class ProInfo:
    """ProInfo: 用于存放该程序 项目信息"""

    # ---------- project 基本信息 ----------
    # 项目所在根目录（main.py 启动时设置为 main.py 所在目录）
    project_root: Union[str, Path] = Path(".")
    # 项目运行环境（dev / prod / ...，由环境变量 APP_ENV 决定）
    run_env: str = ""


info = ProInfo()
