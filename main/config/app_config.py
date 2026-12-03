# 配置加载管理器
import os
import yaml
import main.config.pro_info as pro_info
from pathlib import Path
from typing import Any


class Config:
    """项目配置管理器"""

    def __init__(self):
        # 获取项目根目录
        self.root_path = pro_info.info.project_root

        # 获取环境
        self.env = pro_info.info.run_env

        # 主配置文件
        config_path = self.root_path / "config" / "config.yaml"

        # 环境配置文件
        env_config_path = (
                self.root_path / "config" / f"config.{self.env}.yaml"
        )

        # 加载主配置
        self.data = self._load_yaml(config_path)

        # 加载环境配置并覆盖主配置
        if env_config_path.exists():
            env_data = self._load_yaml(env_config_path)
            self.data = self._merge(self.data, env_data)

    @staticmethod
    def _load_yaml(path: Path) -> dict:
        """加载 YAML 文件"""

        if not path.exists():
            return {}

        with open(path, "r", encoding="utf-8") as file:
            return yaml.safe_load(file) or {}

    @staticmethod
    def _merge(base: dict, override: dict) -> dict:
        """递归合并配置"""

        result = base.copy()

        for key, value in override.items():
            if (
                    key in result
                    and isinstance(result[key], dict)
                    and isinstance(value, dict)
            ):
                result[key] = Config._merge(result[key], value)
            else:
                result[key] = value

        return result

    def get(self, key: str, default: Any = None) -> Any:
        """
        根据配置路径获取配置

        例如：
        config.get("grpc.port")
        """

        keys = key.split(".")
        value = self.data

        for item in keys:
            if not isinstance(value, dict):
                return default

            value = value.get(item)

            if value is None:
                return default

        return value

    def get_all(self) -> dict:
        """获取所有配置"""
        return self.data


# 全局配置实例
config = Config()