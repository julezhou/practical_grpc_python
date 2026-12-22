# =====================================================================
# handle_command_characteristic.py —— GATT 特征值读写命令处理
# ---------------------------------------------------------------------
# 职责：
#   1. read_characteristic ：读取特征并返回 CharacteristicReadResult；
#   2. write_characteristic：写入特征并返回 CharacteristicWriteResult。
#
# 返回值约定：
#   返回 (result_field, result_body) 二元组，由 handle_command.CommandHandler
#   统一封装成 CommandResult 上行，避免重复发送回执。
# =====================================================================

from __future__ import annotations

import logging

from proto.agent_pb2 import (
    CharacteristicReadResult,
    CharacteristicWriteResult,
    ReadCharacteristicCommand,
    WriteCharacteristicCommand,
)

from agent.bluetooth.connect_ble import connect_ble

logger = logging.getLogger(__name__)


class CommandCharacteristicHandler:
    """GATT 特征值命令处理器。"""

    async def read_characteristic(self, message: ReadCharacteristicCommand):
        """读取指定设备的特征值。"""
        logger.info(
            "Reading characteristic... device=%s service=%s char=%s",
            message.device_id,
            message.service_uuid,
            message.characteristic_uuid,
        )
        ok, data = await connect_ble.read_data(
            message.device_id,
            message.characteristic_uuid,
        )
        if not ok:
            raise RuntimeError(str(data))

        result = CharacteristicReadResult()
        result.device_id = message.device_id
        result.service_uuid = message.service_uuid
        result.characteristic_uuid = message.characteristic_uuid
        result.data = data if isinstance(data, (bytes, bytearray)) else b""
        return "characteristic_read", result

    async def write_characteristic(self, message: WriteCharacteristicCommand):
        """向指定设备的特征值写入二进制数据。"""
        logger.info(
            "Writing characteristic... device=%s service=%s char=%s bytes=%d",
            message.device_id,
            message.service_uuid,
            message.characteristic_uuid,
            len(message.data),
        )
        ok, detail = await connect_ble.write_data(
            message.device_id,
            message.characteristic_uuid,
            message.data,
            response=message.with_response,
        )
        if not ok:
            raise RuntimeError(detail)

        result = CharacteristicWriteResult()
        result.device_id = message.device_id
        result.service_uuid = message.service_uuid
        result.characteristic_uuid = message.characteristic_uuid
        result.bytes_written = len(message.data)
        return "characteristic_write", result


handle = CommandCharacteristicHandler()
