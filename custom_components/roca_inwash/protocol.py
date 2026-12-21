"""BLE advertisement helpers for Roca devices."""

from __future__ import annotations


def parse_manufacturer_data(data: bytes) -> dict | None:
    hex_str = data.hex()
    if len(hex_str) == 58:
        return {
            "company_id": hex_str[0:4],
            "reference": _hex_to_ascii(hex_str[4:36]),
            "serial_number": _hex_to_ascii(hex_str[36:56]),
        }
    if len(hex_str) == 56:
        return {
            "company_id": hex_str[0:4],
            "reference": _hex_to_ascii(hex_str[4:34]),
            "serial_number": _hex_to_ascii(hex_str[34:54]),
        }
    return None


def _hex_to_ascii(hex_str: str) -> str:
    result = ""
    for i in range(0, len(hex_str), 2):
        code = int(hex_str[i : i + 2], 16)
        if code:
            result += chr(code)
    return result.replace("\x00", "").strip()
