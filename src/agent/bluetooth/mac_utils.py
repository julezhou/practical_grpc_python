# =====================================================================
# mac_utils.py —— BLE MAC 地址归一化工具
# ---------------------------------------------------------------------
# 职责：
#   统一 Web / Java / bleak 三方传入的 MAC 地址写法，避免因大小写、
#   分隔符（冒号 / 横杠 / 无分隔符）不同导致连接池查找失败。
#
# 注意：
#   数据库主键（19 位雪花 ID）不会通过这里的校验，防止被误当作 BLE 地址。
# =====================================================================

from __future__ import annotations

import re

# 归一化后的 MAC：12 位十六进制字符（不含分隔符）
_COMPACT_MAC_PATTERN = re.compile(r"^[0-9A-F]{12}$")


def normalize_mac(address: str) -> str:
    """把 MAC 地址归一化为 12 位大写十六进制字符串（不含分隔符）。

    例如 ``aa-bb:cc.dd ee:ff`` → ``AABBCCDDEEFF``。
    无法识别为 MAC（含数据库主键等）时返回空字符串。

    :param address: 原始设备地址
    :return: 12 位大写十六进制字符串，或空字符串
    """
    if not address:
        return ""

    cleaned = re.sub(r"[\s:._-]", "", str(address).strip()).upper()
    return cleaned if _COMPACT_MAC_PATTERN.match(cleaned) else ""


def format_mac(address: str) -> str:
    """把 MAC 地址标准化为 ``AA:BB:CC:DD:EE:FF`` 形式。

    与 bleak 在 Windows 上返回的 MAC 写法一致，可作为连接池统一键；
    非 MAC 字符串（例如数据库主键）原样返回，便于错误信息保留现场。

    :param address: 原始设备地址
    :return: 标准化 MAC，或原字符串
    """
    compact = normalize_mac(address)
    if not compact:
        return str(address or "").strip()
    return ":".join(compact[index:index + 2] for index in range(0, 12, 2))
