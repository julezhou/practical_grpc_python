
"""
app_config.py —— 项目配置加载管理器

功能：
    1. 加载默认配置 config.yaml
    2. 根据 APP_ENV 加载环境配置
    3. 递归合并环境配置
    4. 支持点号路径读取
    5. 支持配置重新加载

配置目录：
    agent/resources/config/
"""

import copy
import logging
import os
from pathlib import Path
from typing import Any

import yaml


logger = logging.getLogger(__name__)


class Config:
    """项目配置管理器。"""

    def __init__(self, env: str | None = None):
        """
        初始化配置管理器。

        Args:
            env: 运行环境，默认读取 APP_ENV，未设置时使用 dev。
        """

        # ---------- 1. 运行环境 ----------

        self.env = env or os.getenv("APP_ENV", "dev")

        # ---------- 2. 配置目录 ----------

        # app_config.py:
        # src/agent/config/app_config.py
        #
        # 配置文件:
        # src/agent/resources/config/

        self.config_dir = (
                Path(__file__).resolve().parent.parent
                / "resources"
                / "config"
        )

        self.base_config_path = self.config_dir / "config.yaml"

        self.env_config_path = (
                self.config_dir / f"config.{self.env}.yaml"
        )

        self.data: dict[str, Any] = {}

        # ---------- 3. 加载配置 ----------

        self.reload()

    def reload(self) -> None:
        """重新加载配置文件。"""

        logger.info("正在加载配置，运行环境：%s", self.env)

        # 加载默认配置
        base_data = self._load_yaml(self.base_config_path)

        # 加载环境配置
        if self.env_config_path.is_file():

            env_data = self._load_yaml(self.env_config_path)

            # 递归合并
            self.data = self._merge(base_data, env_data)

            logger.info(
                "已加载环境配置：%s",
                self.env_config_path
            )

        else:
            self.data = base_data

            logger.warning(
                "未找到环境配置文件：%s，使用默认配置",
                self.env_config_path
            )

        logger.info("配置加载完成")

    @staticmethod
    def _load_yaml(path: Path) -> dict[str, Any]:
        """
        加载 YAML 文件。

        Args:
            path: YAML 文件路径。

        Returns:
            YAML 配置字典。

        Raises:
            FileNotFoundError: 文件不存在。
            ValueError: YAML 根节点不是字典。
            yaml.YAMLError: YAML 格式错误。
        """

        if not path.is_file():
            raise FileNotFoundError(
                f"配置文件不存在：{path}"
            )

        try:
            with path.open("r", encoding="utf-8") as file:
                data = yaml.safe_load(file)

        except yaml.YAMLError as exc:
            raise ValueError(
                f"YAML 配置解析失败：{path}"
            ) from exc

        if data is None:
            return {}

        if not isinstance(data, dict):
            raise ValueError(
                f"YAML 配置根节点必须是字典：{path}"
            )

        return data

    @staticmethod
    def _merge(
            base: dict[str, Any],
            override: dict[str, Any]
    ) -> dict[str, Any]:
        """
        递归合并配置。

        override 中的配置优先级高于 base。
        """

        result = copy.deepcopy(base)

        for key, value in override.items():

            if (
                    key in result
                    and isinstance(result[key], dict)
                    and isinstance(value, dict)
            ):
                result[key] = Config._merge(
                    result[key],
                    value
                )

            else:
                result[key] = copy.deepcopy(value)

        return result

    def get(
            self,
            key: str,
            default: Any = None
    ) -> Any:
        """
        根据点号路径获取配置。

        示例：
            config.get("grpc.port")
            config.get("mqtt.host")
            config.get("bluetooth.scan.timeout")
        """

        if not key:
            return default

        keys = key.split(".")

        value: Any = self.data

        for item in keys:

            if not isinstance(value, dict):
                return default

            if item not in value:
                return default

            value = value[item]

        return value

    def get_all(self) -> dict[str, Any]:
        """获取全部配置，返回副本，避免外部修改内部配置。"""

        return copy.deepcopy(self.data)

    def has(self, key: str) -> bool:
        """检查指定配置项是否存在。"""

        sentinel = object()
        return self.get(key, sentinel) is not sentinel


# ==========================================================
# 全局配置实例
# ==========================================================

config = Config()