# 用于存放该程序 项目信息
import os

from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class ProInfo:
    """ProInfo: 用于存放该程序 项目信息"""
    # ---------- project 基本信息 ----------
    # 项目所在根目录
    project_root: str = "/"
    # 项目运行环境
    run_env: str = ""


info = ProInfo()
