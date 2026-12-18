# =====================================================================
# service_manager.py —— 服务生命周期管理器
# ---------------------------------------------------------------------
# 职责：
#   1. 统一管理 Agent 内各“服务”实例的创建、启动、停止与清理；
#   2. 服务按依赖顺序启动 / 按逆序停止，保证资源生命周期正确；
#   3. 对外提供稳定的启动、停止、查询接口，屏蔽具体服务实现细节。
#
# 设计说明：
#   - 本模块属于 core 层（核心业务协调），只依赖标准库与 config，
#     不感知 protobuf / MQTT / 蓝牙等具体技术细节；
#   - 具体服务对象通过 register() 注入，由上层（application.py）完成装配；
#   - 每个服务通过 start / stop 两阶段管理，支持异步启动（协程）。
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# 服务定义：描述一个可被管理的服务
# ---------------------------------------------------------------------

# 服务生命周期回调签名
#   start: 启动服务，返回 None 或 awaitable
#   stop:  停止服务，返回 None 或 awaitable
StartCallable = Callable[[], Optional[Awaitable[None]]]
StopCallable = Callable[[], Optional[Awaitable[None]]]


@dataclass
class ManagedService:
    """受管理的服务描述。

    一个服务由「名称 + 启动回调 + 停止回调 + 依赖的服务名」构成。
    ServiceManager 依据依赖关系决定启动与停止顺序。
    """

    # 服务唯一名称（用于标识与依赖声明）
    name: str
    # 启动回调：负责建立连接 / 启动循环等初始化工作
    start: StartCallable
    # 停止回调：负责断开连接 / 释放资源等清理工作
    stop: Optional[StopCallable] = None
    # 该服务依赖的其它服务名（依赖必须先于本服务启动）
    depends_on: tuple[str, ...] = ()
    # 是否已成功启动
    started: bool = field(default=False, init=False)

    # 任意扩展字段（供上层附加具体服务实例引用）
    instance: Any = field(default=None, init=False, repr=False)


class ServiceManager:
    """服务生命周期管理器。

    典型用法：

        manager = ServiceManager()
        manager.register("bluetooth", start=ble.start, stop=ble.stop)
        manager.register("mqtt", start=mqtt.start, stop=mqtt.stop, depends_on=("bluetooth",))
        await manager.start_all()
        ...
        await manager.stop_all()
    """

    def __init__(self) -> None:
        # 服务注册表：按名称 -> ManagedService
        self._services: dict[str, ManagedService] = {}
        # 记录启动顺序，停止时逆序执行，保证资源先创建后释放
        self._startup_order: list[str] = []

    # ------------------------------------------------------------------
    # 注册
    # ------------------------------------------------------------------

    def register(
        self,
        name: str,
        start: StartCallable,
        stop: Optional[StopCallable] = None,
        depends_on: tuple[str, ...] = (),
    ) -> ManagedService:
        """注册一个服务。

        Args:
            name: 服务唯一名称。
            start: 启动回调。
            stop: 停止回调（可选）。
            depends_on: 依赖的其它服务名，依赖项会先于本服务启动。

        Returns:
            注册成功的服务描述对象，便于上层继续挂载实例引用。

        Raises:
            ValueError: 服务名重复注册。
        """
        if name in self._services:
            raise ValueError(f"服务已注册，不允许重复：{name}")

        service = ManagedService(
            name=name,
            start=start,
            stop=stop,
            depends_on=depends_on,
        )
        self._services[name] = service
        logger.debug("已注册服务：%s（依赖：%s）", name, depends_on or "无")
        return service

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    def get(self, name: str) -> Optional[ManagedService]:
        """按名称获取服务描述，未注册返回 None。"""
        return self._services.get(name)

    def names(self) -> list[str]:
        """返回所有已注册服务的名称（按注册顺序）。"""
        return list(self._services.keys())

    def is_started(self, name: str) -> bool:
        """判断指定服务是否已启动。"""
        service = self._services.get(name)
        return bool(service and service.started)

    # ------------------------------------------------------------------
    # 启动 / 停止
    # ------------------------------------------------------------------

    async def start_all(self) -> None:
        """按依赖顺序启动全部已注册服务。

        启动顺序：先启动被依赖的服务，再启动依赖方；
        使用拓扑排序保证顺序稳定，且不依赖注册先后。

        Raises:
            RuntimeError: 存在未注册的依赖项，或某个服务启动失败。
        """
        if not self._services:
            logger.warning("服务管理器未注册任何服务，跳过启动")
            return

        # 1. 校验依赖完整性
        self._validate_dependencies()

        # 2. 计算拓扑序（被依赖者在前）
        order = self._topological_order()

        # 3. 依序启动
        self._startup_order = []
        for name in order:
            await self._start_one(name)

        logger.info("全部服务启动完成，共 %d 个：%s", len(self._startup_order), self._startup_order)

    async def stop_all(self) -> None:
        """按启动逆序停止全部已启动服务。

        停止顺序与启动顺序相反，保证“先创建的资源后释放”。
        单个服务停止失败仅记录错误，不中断其余服务的清理。
        """
        for name in reversed(self._startup_order):
            await self._stop_one(name)

        self._startup_order = []

    async def start_one(self, name: str) -> None:
        """单独启动一个服务（会先确保其依赖已启动）。"""
        self._validate_dependencies()
        if name not in self._services:
            raise ValueError(f"服务未注册：{name}")

        # 递归保证依赖先启动
        for dep in self._services[name].depends_on:
            if not self._services[dep].started:
                await self.start_one(dep)

        if not self._services[name].started:
            await self._start_one(name)

    async def stop_one(self, name: str) -> None:
        """单独停止一个服务。"""
        if name not in self._services:
            raise ValueError(f"服务未注册：{name}")

        if self._services[name].started:
            await self._stop_one(name)

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    def _validate_dependencies(self) -> None:
        """校验所有服务的依赖项均已注册，否则抛出异常。"""
        missing: list[str] = []
        for service in self._services.values():
            for dep in service.depends_on:
                if dep not in self._services:
                    missing.append(f"{service.name} -> {dep}")
        if missing:
            raise RuntimeError(f"存在未注册的依赖项：{missing}")

    def _topological_order(self) -> list[str]:
        """返回服务的拓扑排序，被依赖者排在前面。

        使用深度优先遍历，同时检测循环依赖。
        """
        visited: set[str] = set()
        in_progress: set[str] = set()
        order: list[str] = []

        def visit(name: str) -> None:
            if name in visited:
                return
            if name in in_progress:
                raise RuntimeError(f"检测到循环依赖：{name}")

            in_progress.add(name)
            for dep in self._services[name].depends_on:
                visit(dep)
            in_progress.discard(name)
            visited.add(name)
            order.append(name)

        for name in self._services:
            visit(name)

        return order

    async def _start_one(self, name: str) -> None:
        """启动单个服务并记录启动顺序。"""
        service = self._services[name]
        if service.started:
            return

        logger.info("正在启动服务：%s", name)
        try:
            result = service.start()
            # 兼容同步与异步两种启动回调
            if result is not None and asyncio.iscoroutine(result):
                await result
            service.started = True
            self._startup_order.append(name)
            logger.info("服务启动成功：%s", name)
        except Exception as exc:
            # 启动失败时回滚本次已启动的依赖，避免留下半初始化状态
            logger.exception("服务启动失败：%s", name)
            await self.stop_all()
            raise RuntimeError(f"服务启动失败：{name}") from exc

    async def _stop_one(self, name: str) -> None:
        """停止单个服务（失败仅记录，不阻断其它服务清理）。"""
        service = self._services[name]
        if not service.started:
            return

        logger.info("正在停止服务：%s", name)
        try:
            if service.stop is not None:
                result = service.stop()
                if result is not None and asyncio.iscoroutine(result):
                    await result
        except Exception:
            logger.exception("服务停止异常：%s", name)
        finally:
            service.started = False
            logger.info("服务已停止：%s", name)
