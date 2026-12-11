# =====================================================================
# BLE 扫描器
# ---------------------------------------------------------------------
# 职责：
#   1. 按 scan_id 管理一次扫描任务（开始 / 进度 / 完成 / 失败 / 停止）
#   2. 支持 Service UUID、设备名前缀过滤
#   3. 支持 allow_duplicates：重复广播是发 device_updated 还是忽略
#   4. 渐进式上报：每次广播回调即时发 device_discovered / device_updated
#
# 说明：
#   底层使用 bleak.BleakScanner 的 detection_callback，
#   因此无需等到扫描结束才拿到设备列表。
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from main.bluetooth.events import BluetoothEvent
from main.bluetooth.exceptions import BluetoothScanException
from main.bluetooth.models import ScannedDevice, utc_now

logger = logging.getLogger(__name__)

# 事件发布器：由 BluetoothManager 注入 EventBus.publish_async
EventPublisher = Callable[[BluetoothEvent], Any]


class ScanContext:
    """一次扫描任务的上下文"""

    def __init__(
        self,
        scan_id: str,
        *,
        duration_seconds: float,
        service_uuids: list[str],
        name_prefix: str,
        allow_duplicates: bool,
        adapter_id: str,
        target_mac: str = "",
        auto_connect: bool = False,
    ) -> None:
        self.scan_id = scan_id
        self.duration_seconds = duration_seconds
        self.service_uuids = service_uuids
        self.name_prefix = name_prefix
        self.allow_duplicates = allow_duplicates
        self.adapter_id = adapter_id
        # 目标 MAC 过滤：非空时只上报地址匹配的设备（精准定位）
        self.target_mac = target_mac
        # 扫描结束后是否自动连接信号强度最高的设备
        self.auto_connect = auto_connect

        self.started_at: datetime = utc_now()
        # 本次扫描发现的设备（地址 → 记录），用于去重与统计
        self.devices: dict[str, ScannedDevice] = {}
        # bleak 扫描器实例
        self.scanner: Optional[BleakScanner] = None
        # 扫描协程任务
        self.task: Optional[asyncio.Task] = None
        # 进度上报任务
        self.progress_task: Optional[asyncio.Task] = None
        # 是否已请求停止
        self.stopping = False

    @property
    def discovered_count(self) -> int:
        """本次扫描累计发现的设备数（按地址去重）"""
        return len(self.devices)


class BleScanner:
    """BLE 扫描器：管理扫描生命周期并发布领域事件"""

    def __init__(self, publish: EventPublisher, progress_interval: float = 2.0) -> None:
        # 事件发布器
        self._publish = publish
        # 进度事件间隔
        self.progress_interval = progress_interval
        # 当前活跃扫描（通常同时只有 1 个，受适配器限制）
        self._active: Optional[ScanContext] = None
        # 最近一次扫描的结果缓存（scan_id → 设备列表），供扫描结束后查询
        self._last_results: dict[str, list[ScannedDevice]] = {}
        # 保护并发 start/stop
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    @property
    def active_scan_id(self) -> str:
        """当前进行中的扫描 ID，无则空串"""
        return self._active.scan_id if self._active else ""

    @property
    def is_scanning(self) -> bool:
        """是否有扫描正在进行"""
        return self._active is not None and not self._active.stopping

    def active_scan_ids(self) -> list[str]:
        """当前活跃扫描 ID 列表（协议层 AgentStatusReport 使用）"""
        return [self._active.scan_id] if self._active and not self._active.stopping else []

    def get_scan_result(self, scan_id: str) -> list[ScannedDevice]:
        """
        查询一次扫描发现的所有设备（按地址去重）。

        用于扫描结束后的后续编排，例如「自动连接信号最强的设备」。
        优先取结果缓存（扫描已结束后仍可查询）；扫描进行中则取当前活跃上下文。
        若 scan_id 不存在，返回空列表。
        """
        cached = self._last_results.get(scan_id)
        if cached is not None:
            return list(cached)
        context = self._active
        if context is not None and context.scan_id == scan_id:
            return list(context.devices.values())
        return []

    # ------------------------------------------------------------------
    # 开始扫描
    # ------------------------------------------------------------------

    async def start_scan(
        self,
        scan_id: str,
        *,
        duration_seconds: float = 10.0,
        service_uuids: Optional[list[str]] = None,
        name_prefix: str = "",
        allow_duplicates: bool = False,
        adapter_id: str = "default",
        target_mac: str = "",
        auto_connect: bool = False,
    ) -> ScanContext:
        """
        启动一次扫描任务。

        :raises BluetoothScanException: 已有扫描在运行
        """
        async with self._lock:
            if self._active is not None and not self._active.stopping:
                raise BluetoothScanException(f"扫描正在运行: {self._active.scan_id}")

            context = ScanContext(
                scan_id=scan_id,
                duration_seconds=duration_seconds,
                service_uuids=list(service_uuids or []),
                name_prefix=name_prefix,
                allow_duplicates=allow_duplicates,
                adapter_id=adapter_id,
                target_mac=target_mac or "",
                auto_connect=bool(auto_connect),
            )
            self._active = context

            # 启动扫描协程（不在此处 await，让 start_scan 快速返回）
            context.task = asyncio.create_task(self._run_scan(context))
            return context

    # ------------------------------------------------------------------
    # 停止扫描
    # ------------------------------------------------------------------

    async def stop_scan(self, scan_id: str) -> None:
        """
        停止指定扫描。

        :raises BluetoothScanException: 扫描未运行或 scan_id 不匹配
        """
        async with self._lock:
            context = self._active
            if context is None or context.scan_id != scan_id:
                raise BluetoothScanException(f"扫描未运行: {scan_id}")

            context.stopping = True

            # 停止进度上报
            if context.progress_task is not None:
                context.progress_task.cancel()

            # 停止 bleak 扫描器
            if context.scanner is not None:
                try:
                    await context.scanner.stop()
                except Exception:
                    logger.exception("停止扫描器时出错: %s", scan_id)

            # 取消扫描协程（若仍在 sleep 等待）
            if context.task is not None and not context.task.done():
                context.task.cancel()
                try:
                    await context.task
                except (asyncio.CancelledError, Exception):
                    pass

            await self._emit_completed(context)
            self._active = None

    # ------------------------------------------------------------------
    # 扫描主流程
    # ------------------------------------------------------------------

    async def _run_scan(self, context: ScanContext) -> None:
        """扫描协程：启动 bleak 扫描 → 等待时长 → discover 兜底 → 正常收尾

        双保险策略：
          1. detection_callback 实时逐条上报（满足"设备及时返回 Web"）；
          2. 扫描结束时用 BleakScanner.discover 兜底，把回调漏掉的设备补上。
             Windows 上 detection_callback 存在不可靠的情况，discover 是稳定兜底。
        """

        def on_detection(device: BLEDevice, adv: AdvertisementData) -> None:
            # bleak 回调是同步函数，内部再调度异步处理
            asyncio.create_task(self._on_advertisement(context, device, adv))

        try:
            # service_uuids 传给系统层可减少无关广播（平台支持时）
            scanner_kwargs: dict[str, Any] = {"detection_callback": on_detection}
            if context.service_uuids:
                scanner_kwargs["service_uuids"] = context.service_uuids

            context.scanner = BleakScanner(**scanner_kwargs)
            await context.scanner.start()

            # 发布“扫描开始”
            await self._publish(
                BluetoothEvent(
                    event="scan_started",
                    scan_id=context.scan_id,
                    message=f"扫描开始，计划时长 {context.duration_seconds} 秒",
                    data={"adapter_id": context.adapter_id, "started_at": context.started_at},
                )
            )

            # 启动周期性进度上报
            context.progress_task = asyncio.create_task(self._report_progress(context))

            # 等待扫描时长
            await asyncio.sleep(context.duration_seconds)

            # 自然结束
            try:
                await context.scanner.stop()
            except Exception:
                logger.exception("扫描结束时停止扫描器出错: %s", context.scan_id)

            # ---------- discover 兜底：补齐 detection_callback 漏掉的设备 ----------
            # Windows 上 detection_callback 可能不触发，用一次性 discover 保证设备能被发现
            await self._discover_fallback(context)

            if context.progress_task is not None:
                context.progress_task.cancel()

            await self._emit_completed(context)
            if self._active is context:
                self._active = None

        except asyncio.CancelledError:
            # stop_scan 主动取消：完成事件由 stop_scan 负责发送
            raise

        except Exception as exc:
            logger.exception("扫描失败: %s", context.scan_id)
            context.stopping = True
            if context.progress_task is not None:
                context.progress_task.cancel()

            await self._publish(
                BluetoothEvent(
                    event="scan_failed",
                    scan_id=context.scan_id,
                    message=str(exc),
                    data={"error": exc, "failed_at": utc_now()},
                )
            )
            if self._active is context:
                self._active = None

    async def _discover_fallback(self, context: ScanContext) -> None:
        """
        discover 兜底扫描：用 BleakScanner.discover 一次性发现设备，
        把 detection_callback 漏掉（或 Windows 上未触发）的设备补进结果并逐条上报。

        只上报尚未被记录（按地址去重）的设备，避免与回调上报重复。
        """
        try:
            # 短超时兜底，避免显著拉长总扫描时长
            found = await BleakScanner.discover(
                timeout=min(float(context.duration_seconds), 5.0),
                return_adv=True,
            )
        except Exception as exc:
            logger.warning("discover 兜底扫描失败: %s", exc)
            return

        for address, (device, adv) in found.items():
            if context.stopping:
                return
            # 已通过回调记录过的设备跳过，避免重复上报
            if address in context.devices:
                continue

            name = device.name or (adv.local_name if adv else "") or ""
            now = utc_now()
            record = ScannedDevice(
                device_id=address,
                address=address,
                name=name,
                rssi=int((adv.rssi if adv and adv.rssi is not None else 0) or 0),
                service_uuids=[str(u) for u in (adv.service_uuids if adv else []) or []],
                first_seen_at=now,
                last_seen_at=now,
            )
            context.devices[address] = record
            await self._publish(
                BluetoothEvent(
                    event="device_discovered",
                    address=address,
                    scan_id=context.scan_id,
                    data=record.to_dict(),
                    message=name or "未命名设备",
                    timestamp=now,
                )
            )
        logger.info("discover 兜底补齐 %s 台设备 scan_id=%s", len(found), context.scan_id)

    # ------------------------------------------------------------------
    # 广播处理
    # ------------------------------------------------------------------

    async def _on_advertisement(
        self,
        context: ScanContext,
        device: BLEDevice,
        adv: AdvertisementData,
    ) -> None:
        """处理一条 BLE 广播：过滤 → 去重 → 发现/更新事件"""
        if context.stopping:
            return

        # ---------- 名称前缀过滤 ----------
        name = device.name or adv.local_name or ""
        if context.name_prefix and not name.startswith(context.name_prefix):
            return

        # ---------- 目标 MAC 过滤 ----------
        # 精准定位：仅上报地址匹配的设备（mac 归一化后比较）
        if context.target_mac:
            target = context.target_mac.lower().replace("-", "").replace(":", "")
            actual = (device.address or "").lower().replace("-", "").replace(":", "")
            if target and actual and target != actual:
                return

        # ---------- Service UUID 过滤 ----------
        # 系统层过滤未必生效（平台差异），这里再兜底一次
        if context.service_uuids:
            adv_uuids = {str(u).lower() for u in (adv.service_uuids or [])}
            want = {u.lower() for u in context.service_uuids}
            if adv_uuids and want.isdisjoint(adv_uuids):
                return

        address = device.address
        now = utc_now()

        # 组装本次广播的设备记录
        record = ScannedDevice(
            device_id=address,
            address=address,
            name=name,
            rssi=int(adv.rssi or 0),
            service_uuids=[str(u) for u in (adv.service_uuids or [])],
            manufacturer_data={
                int(k): bytes(v) for k, v in (adv.manufacturer_data or {}).items()
            },
            service_data={
                str(k): bytes(v) for k, v in (adv.service_data or {}).items()
            },
            first_seen_at=now,
            last_seen_at=now,
        )
        # TX Power（广播中可选）
        tx_power = getattr(adv, "tx_power", None)
        if tx_power is not None:
            record.tx_power = int(tx_power)

        existing = context.devices.get(address)

        if existing is None:
            # 首次发现
            context.devices[address] = record
            await self._publish(
                BluetoothEvent(
                    event="device_discovered",
                    address=address,
                    scan_id=context.scan_id,
                    data=record.to_dict(),
                    message=name or "未命名设备",
                    timestamp=now,
                )
            )
            return

        # 重复广播
        if not context.allow_duplicates:
            # 不允许重复事件：只刷新时间与 RSSI，不发事件
            existing.last_seen_at = now
            existing.rssi = record.rssi
            return

        # 允许重复：字段有变化时发 device_updated
        changed = existing.diff_fields(record)
        existing.last_seen_at = now
        existing.rssi = record.rssi
        existing.name = record.name or existing.name
        existing.service_uuids = record.service_uuids or existing.service_uuids
        existing.manufacturer_data = record.manufacturer_data or existing.manufacturer_data
        existing.service_data = record.service_data or existing.service_data

        if changed:
            await self._publish(
                BluetoothEvent(
                    event="device_updated",
                    address=address,
                    scan_id=context.scan_id,
                    data={
                        "device": existing.to_dict(),
                        "changed_fields": changed,
                    },
                    message=f"设备信息更新: {changed}",
                    timestamp=now,
                )
            )

    # ------------------------------------------------------------------
    # 进度 / 完成
    # ------------------------------------------------------------------

    async def _report_progress(self, context: ScanContext) -> None:
        """按固定间隔发布 ScanProgressEvent"""
        try:
            while True:
                await asyncio.sleep(self.progress_interval)
                if context.stopping:
                    return
                await self._publish(
                    BluetoothEvent(
                        event="scan_progress",
                        scan_id=context.scan_id,
                        data={
                            "discovered_count": context.discovered_count,
                            "reported_at": utc_now(),
                        },
                        message=f"扫描进度：已发现 {context.discovered_count} 个设备",
                    )
                )
        except asyncio.CancelledError:
            return

    async def _emit_completed(self, context: ScanContext) -> None:
        """发布扫描完成事件（stop_scan 与自然结束共用）"""
        finished_at = utc_now()

        # 把本次扫描结果缓存，供扫描结束后的自动连接等编排查询
        self._last_results[context.scan_id] = list(context.devices.values())

        await self._publish(
            BluetoothEvent(
                event="scan_completed",
                scan_id=context.scan_id,
                data={
                    "discovered_count": context.discovered_count,
                    "started_at": context.started_at,
                    "finished_at": finished_at,
                },
                message=f"扫描完成，共发现 {context.discovered_count} 个设备",
                timestamp=finished_at,
            )
        )
