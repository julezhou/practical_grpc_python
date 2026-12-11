# =====================================================================
# 蓝牙管理器
# ---------------------------------------------------------------------
# 职责：
#   1. 设备注册表：扫描发现的设备（地址 → ScannedDevice + BLEDevice）
#   2. 连接池：多设备连接管理、数量限制
#   3. 扫描管理：委托 BleScanner，对外提供 start/stop 接口
#   4. GATT 操作路由：read / write / start_notify / stop_notify
#   5. 适配器信息查询
#
# 调用关系：
#   agent.handlers → runtime.submit(manager.xxx())  → 在蓝牙事件循环执行
#   manager.events ← scanner / connection 发布领域事件
#   agent.event_bridge 订阅 manager.events，转换后经 MQTT 上报
# =====================================================================

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Optional

from bleak import BleakScanner
from bleak.backends.device import BLEDevice

from main.bluetooth.connection import BluetoothConnection
from main.bluetooth.events import BluetoothEvent
from main.bluetooth.exceptions import (
    BluetoothConnectionLimitException,
    BluetoothDeviceNotFoundException,
    BluetoothScanException,
)
from main.bluetooth.models import AdapterInfo, ScannedDevice, utc_now
from main.bluetooth.scanner import BleScanner

logger = logging.getLogger(__name__)


class _EventBridge:
    """
    蓝牙包内事件门面：转发到全局 EventBus。

    connection / scanner 只依赖本类接口（publish / publish_async），
    不直接 import main.core.events，保持蓝牙包内低耦合。
    """

    def __init__(self, event_bus: Any) -> None:
        self._bus = event_bus

    def subscribe(self, callback: Callable) -> None:
        """订阅领域事件（由上层注册）"""
        self._bus.subscribe(callback)

    def unsubscribe(self, callback: Callable) -> None:
        """退订领域事件"""
        self._bus.unsubscribe(callback)

    async def publish_async(self, event: BluetoothEvent) -> None:
        """异步发布（蓝牙事件循环内调用）"""
        await self._bus.publish_async(event)

    def publish(self, event: BluetoothEvent) -> None:
        """同步发布（任意线程可调用）"""
        self._bus.publish(event)


class BluetoothManager:
    """BLE 能力门面：扫描 + 连接池 + GATT 操作"""

    def __init__(self, config: Any, event_bus: Optional[Any] = None) -> None:
        """
        :param config: 配置对象（app_info.info 或等价物）
        :param event_bus: 事件总线；默认使用 main.core.events.bus
        """
        self.config = config

        # 事件总线（延迟导入，避免循环依赖）
        if event_bus is None:
            from main.core.events import bus as default_bus

            event_bus = default_bus
        self.events = _EventBridge(event_bus)

        # ---------- 连接池 ----------
        self.max_connections = config.bluetooth_connect_max_count
        self.connections: dict[str, BluetoothConnection] = {}

        # ---------- 设备注册表（扫描发现） ----------
        self.devices: dict[str, BLEDevice] = {}
        self.device_records: dict[str, ScannedDevice] = {}

        # ---------- 扫描器 ----------
        self.scanner = BleScanner(
            publish=self.events.publish_async,
            progress_interval=float(config.bluetooth_scan_progress_interval),
        )

        # ---------- 锁 ----------
        self._connect_lock = asyncio.Lock()
        self._closed = False

    # ==================================================================
    # 适配器
    # ==================================================================

    def get_adapters(self) -> list[dict[str, Any]]:
        """
        查询蓝牙适配器信息。

        bleak 未提供跨平台适配器枚举 API，这里返回默认适配器的
        基本信息；available 根据能否创建扫描器推断。
        """
        try:
            # 能构造扫描器即认为适配器可用（不实际启动扫描）
            _ = BleakScanner
            available = True
        except Exception:
            available = False

        adapter = AdapterInfo(
            adapter_id="default",
            name="default",
            available=available,
            powered=available,
            address="",
        )
        return [adapter.to_dict()]

    # ==================================================================
    # 扫描
    # ==================================================================

    async def start_scan(
        self,
        scan_id: str,
        *,
        duration_seconds: Optional[float] = None,
        service_uuids: Optional[list[str]] = None,
        name_prefix: str = "",
        allow_duplicates: bool = False,
        adapter_id: str = "default",
        target_mac: str = "",
        auto_connect: bool = False,
    ) -> dict[str, Any]:
        """
        开始扫描。

        :return: {"scan_id", "started_at", "duration_seconds"}
        :raises BluetoothScanException: 已有扫描在运行
        """
        if self._closed:
            raise RuntimeError("蓝牙管理器已经关闭")

        duration = (
            float(duration_seconds)
            if duration_seconds
            else float(self.config.bluetooth_scan_timeout)
        )

        context = await self.scanner.start_scan(
            scan_id,
            duration_seconds=duration,
            service_uuids=service_uuids,
            name_prefix=name_prefix,
            allow_duplicates=allow_duplicates,
            adapter_id=adapter_id,
            target_mac=target_mac or "",
            auto_connect=bool(auto_connect),
        )

        logger.info(
            "扫描已启动 scan_id=%s duration=%ss filters=%s mac=%s auto_connect=%s",
            scan_id,
            duration,
            service_uuids,
            target_mac or "",
            auto_connect,
        )
        return {
            "scan_id": context.scan_id,
            "started_at": context.started_at,
            "duration_seconds": duration,
        }

    def get_scan_result(self, scan_id: str) -> list[ScannedDevice]:
        """查询一次扫描发现的设备列表（供扫描结束后的自动连接等编排）"""
        return self.scanner.get_scan_result(scan_id)

    async def stop_scan(self, scan_id: str) -> dict[str, Any]:
        """停止指定扫描任务"""
        await self.scanner.stop_scan(scan_id)
        logger.info("扫描已停止 scan_id=%s", scan_id)
        return {"scan_id": scan_id}

    def get_active_scan_ids(self) -> list[str]:
        """当前进行中的扫描 ID 列表"""
        return self.scanner.active_scan_ids()

    # ==================================================================
    # 设备解析
    # ==================================================================

    async def resolve_device(self, address: str) -> BLEDevice:
        """
        解析 BLE 设备对象。

        优先使用扫描缓存；找不到时主动查找一次。
        :raises BluetoothDeviceNotFoundException: 设备不存在
        """
        device = self.devices.get(address)
        if device is not None:
            return device

        device = await BleakScanner.find_device_by_address(
            address,
            timeout=float(self.config.bluetooth_scan_timeout),
        )
        if device is None:
            raise BluetoothDeviceNotFoundException(f"找不到蓝牙设备: {address}")

        self.devices[address] = device
        return device

    def get_device_record(self, device_id: str) -> Optional[ScannedDevice]:
        """查询设备扫描记录（用于状态展示）"""
        return self.device_records.get(device_id)

    # ==================================================================
    # 连接
    # ==================================================================

    async def connect_device(
        self,
        device_id: str,
        *,
        timeout_ms: int = 0,
        auto_subscribe_notifications: bool = False,
    ) -> dict[str, Any]:
        """
        连接指定设备。

        :param device_id: 设备标识（= BLE 地址）
        :param timeout_ms: 连接超时（毫秒）；0 使用配置默认值
        :param auto_subscribe_notifications: 连接后恢复此前的通知订阅
        :return: 连接状态字典
        """
        if self._closed:
            raise RuntimeError("蓝牙管理器已经关闭")

        address = device_id
        async with self._connect_lock:
            connection = self.connections.get(address)

            if connection is not None and connection.is_connected:
                return connection.get_status().to_dict()

            # 连接数量限制
            active_count = sum(
                1 for item in self.connections.values() if item.is_connected
            )
            reconnecting = connection is not None and not connection.is_connected
            if active_count >= self.max_connections and not reconnecting:
                raise BluetoothConnectionLimitException(
                    f"最多允许连接 {self.max_connections} 个设备"
                )

            device = await self.resolve_device(address)

            if connection is None:
                connection = BluetoothConnection(device=device, manager=self)
                connection.auto_reconnect = bool(self.config.bluetooth_reconnect_auto)
                connection.max_reconnect_attempts = int(
                    self.config.bluetooth_reconnect_attempt_max
                )
                connection.reconnect_interval = int(
                    self.config.bluetooth_reconnect_interval
                )
                connection.max_reconnect_interval = int(
                    self.config.bluetooth_reconnect_interval_max
                )
                self.connections[address] = connection
            else:
                connection.device = device

            # 本次连接超时（秒）：命令可临时覆盖，不修改全局配置
            connect_timeout = None
            if timeout_ms and timeout_ms > 0:
                connect_timeout = timeout_ms / 1000.0

            await connection.connect(timeout=connect_timeout)

            # 自动恢复通知订阅（若此前订阅过）
            if auto_subscribe_notifications:
                await connection._restore_notifications()

            return connection.get_status().to_dict()

    async def disconnect_device(self, device_id: str, reason: str = "主动断开蓝牙设备") -> dict[str, Any]:
        """断开指定设备"""
        connection = self.get_connection(device_id)
        await connection.disconnect(reason=reason)
        return connection.get_status().to_dict()

    async def disconnect_all(self) -> dict[str, Any]:
        """断开全部设备"""
        results = await asyncio.gather(
            *[item.disconnect() for item in self.connections.values()],
            return_exceptions=True,
        )
        errors = [str(r) for r in results if isinstance(r, Exception)]
        return {"success": not errors, "errors": errors}

    def get_connection(self, device_id: str) -> BluetoothConnection:
        """
        获取设备连接对象。

        :raises BluetoothDeviceNotFoundException: 设备未纳入连接管理
        """
        connection = self.connections.get(device_id)
        if connection is None:
            raise BluetoothDeviceNotFoundException(f"设备尚未纳入连接管理: {device_id}")
        return connection

    def is_connected(self, device_id: str) -> bool:
        """设备是否已连接"""
        connection = self.connections.get(device_id)
        return bool(connection and connection.is_connected)

    def list_connected(self) -> list[dict[str, Any]]:
        """已连接设备摘要列表（状态上报用）"""
        result = []
        for connection in self.connections.values():
            if not connection.is_connected:
                continue
            status = connection.get_status()
            result.append(
                {
                    "device_id": status.device_id,
                    "address": status.address,
                    "name": status.name,
                    "connected_at": connection.connected_at or utc_now(),
                }
            )
        return result

    def get_status(self) -> dict[str, Any]:
        """连接池整体状态"""
        return {
            "total": len(self.connections),
            "connected_count": sum(
                1 for item in self.connections.values() if item.is_connected
            ),
            "devices": [item.get_status().to_dict() for item in self.connections.values()],
        }

    # ==================================================================
    # GATT 操作
    # ==================================================================

    async def read_characteristic(
        self,
        device_id: str,
        characteristic_uuid: str,
        service_uuid: str = "",
    ) -> bytes:
        """读取特征值"""
        connection = self.get_connection(device_id)
        return await connection.read(characteristic_uuid)

    async def write_characteristic(
        self,
        device_id: str,
        characteristic_uuid: str,
        data: bytes,
        with_response: bool = True,
        service_uuid: str = "",
    ) -> int:
        """写入特征值，返回写入字节数"""
        connection = self.get_connection(device_id)
        return await connection.write(
            characteristic_uuid,
            data,
            with_response=with_response,
            service_uuid=service_uuid,
        )

    async def start_notify(
        self,
        device_id: str,
        characteristic_uuid: str,
        callback: Callable,
        service_uuid: str = "",
    ) -> None:
        """
        订阅特征值通知。

        :param callback: 收到通知时回调（由 agent 层注入，负责转 DeviceEvent）
        """
        connection = self.get_connection(device_id)
        await connection.start_notify(
            characteristic_uuid,
            callback,
            service_uuid=service_uuid,
        )

    async def stop_notify(self, device_id: str, characteristic_uuid: str) -> None:
        """取消订阅特征值通知"""
        connection = self.get_connection(device_id)
        await connection.stop_notify(characteristic_uuid)

    async def get_services(self, device_id: str) -> list[dict[str, Any]]:
        """列出设备 GATT 服务"""
        connection = self.get_connection(device_id)
        return await connection.get_services()

    # ==================================================================
    # 关闭
    # ==================================================================

    async def close(self) -> dict[str, Any]:
        """关闭管理器：停止扫描、断开全部连接"""
        self._closed = True

        # 停止可能进行中的扫描
        scan_id = self.scanner.active_scan_id
        if scan_id:
            try:
                await self.scanner.stop_scan(scan_id)
            except Exception:
                logger.exception("关闭时停止扫描失败: %s", scan_id)

        result = await self.disconnect_all()
        self.connections.clear()
        self.devices.clear()
        self.device_records.clear()
        return result
