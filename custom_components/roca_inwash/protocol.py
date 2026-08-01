"""BLE protocol helpers for Roca InWash devices."""

from __future__ import annotations

from .const import CMD_ACTION, CMD_READ, CMD_WRITE


def hex_to_buffer(hex_str: str) -> bytes:
    return bytes.fromhex(hex_str)


def encode_message(command_key: str, payload: str = "") -> bytes:
    return hex_to_buffer(command_key + payload)


def build_read_command(node_addr: str, start_register: str, count: int = 1) -> bytes:
    return encode_message(
        CMD_READ + node_addr.ljust(2, "0") + start_register + format(count, "02x")
    )


def build_write_command(
    node_addr: str, start_register: str, values: list[int]
) -> bytes:
    count = len(values)
    payload = "".join(format(v, "04x") for v in values)
    return encode_message(
        CMD_WRITE
        + node_addr.ljust(2, "0")
        + start_register
        + format(count, "02x")
        + payload
    )


def build_action_command(node_addr: str, action_key: str) -> bytes:
    raw = CMD_ACTION + node_addr.ljust(2, "0") + action_key
    raw = raw.ljust(26, "0")
    return encode_message(raw)


def parse_state_flags(first_byte: int) -> dict[str, bool]:
    return {
        "command_pending": bool(first_byte & (1 << 0)),
        "exec_ok": bool(first_byte & (1 << 1)),
        "exec_error": bool(first_byte & (1 << 2)),
        "data_notify": bool(first_byte & (1 << 3)),
        "status_notify": bool(first_byte & (1 << 4)),
    }


def parse_read_response(data_hex: str, register_count: int) -> list[int]:
    payload = data_hex[8:]
    values = []
    for i in range(register_count):
        offset = i * 4
        if offset + 4 <= len(payload):
            values.append(int(payload[offset : offset + 4], 16))
    return values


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
