"""BLE client for Roca InWash smart toilet."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

from bleak import BleakClient
from bleak.backends.characteristic import BleakGATTCharacteristic

from .challenge import decrypt_challenge, derive_key, encrypt_challenge
from .const import (
    BLE_AUTH_TIMEOUT,
    BLE_COMMAND_TIMEOUT,
    CHAR_COMMAND_WRITE,
    CHAR_DATA_NOTIFY,
    CHAR_STATE_NOTIFY,
    CMD_CHALLENGE_APP,
    CMD_CHALLENGE_DEVICE,
    CMD_GET_PRODUCT_INFO,
    CMD_GET_STATUS,
    CMD_GET_VERSION,
    SERVICE_UUID,
)
from .protocol import (
    build_read_command,
    build_write_command,
    encode_message,
    hex_to_buffer,
    parse_state_flags,
)

_LOGGER = logging.getLogger(__name__)

OUR_CHALLENGE_PLAINTEXT = "1111111111111111"


class RocaInWashClient:
    """BLE client that handles connection, authentication, and data exchange."""

    def __init__(self, address: str) -> None:
        self._address = address
        self._client: BleakClient | None = None
        self._authenticated = False
        self._mac: str | None = None
        self._aes_key: bytes | None = None

        self._state_data: bytes = b""
        self._response_data: str = ""
        self._response_event = asyncio.Event()
        self._state_event = asyncio.Event()

        self._on_notification: Callable[[str, list[int]], None] | None = None

    @property
    def is_connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated

    async def connect(self) -> None:
        self._client = BleakClient(self._address)
        await self._client.connect()
        _LOGGER.info("Connected to %s", self._address)

        await self._client.start_notify(
            CHAR_STATE_NOTIFY, self._on_state_notification
        )
        await self._client.start_notify(
            CHAR_DATA_NOTIFY, self._on_data_notification
        )

    async def disconnect(self) -> None:
        if self._client and self._client.is_connected:
            try:
                await self._client.stop_notify(CHAR_STATE_NOTIFY)
                await self._client.stop_notify(CHAR_DATA_NOTIFY)
            except Exception:
                pass
            await self._client.disconnect()
        self._client = None
        self._authenticated = False
        _LOGGER.info("Disconnected from %s", self._address)

    async def authenticate(self) -> bool:
        _LOGGER.debug("Starting challenge authentication")

        # Step 1: Request MAC
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_GET_PRODUCT_INFO))
        await self._wait_for_exec_ok()
        mac_response = await self._wait_for_data()

        self._mac = mac_response[8:20] if len(mac_response) >= 20 else None
        if not self._mac:
            _LOGGER.error("Failed to get device MAC")
            return False

        _LOGGER.debug("Device MAC: %s", self._mac)
        self._aes_key = derive_key(self._mac)

        # Step 2: Request challenge (no parameter)
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_CHALLENGE_APP))
        await self._wait_for_exec_ok()
        challenge_encrypted = await self._wait_for_data()

        # Step 3: Decrypt and send back
        decrypted = decrypt_challenge(challenge_encrypted[:32], self._aes_key)
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_CHALLENGE_APP, decrypted))
        await self._wait_for_exec_ok()

        # Step 4: Send our challenge to device
        encrypted_our = encrypt_challenge(OUR_CHALLENGE_PLAINTEXT, self._aes_key)
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_CHALLENGE_DEVICE, encrypted_our))
        await self._wait_for_exec_ok()
        device_response = await self._wait_for_data()

        if OUR_CHALLENGE_PLAINTEXT in device_response:
            self._authenticated = True
            _LOGGER.info("Authentication successful")
            return True

        _LOGGER.error("Authentication failed - device response mismatch")
        return False

    async def read_register(
        self, node_addr: str, register: str, count: int = 1
    ) -> list[int]:
        cmd = build_read_command(node_addr, register, count)
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(cmd)
        await self._wait_for_exec_ok()
        data = await self._wait_for_data()

        values = []
        payload = data[8:] if len(data) > 8 else data
        for i in range(count):
            offset = i * 4
            if offset + 4 <= len(payload):
                values.append(int(payload[offset : offset + 4], 16))
        return values

    async def write_register(
        self, node_addr: str, register: str, values: list[int]
    ) -> bool:
        cmd = build_write_command(node_addr, register, values)
        self._response_data = ""
        self._state_event.clear()
        await self._write_command(cmd)
        return await self._wait_for_exec_ok()

    async def execute_action(self, node_addr: str, action_key: str) -> bool:
        from .protocol import build_action_command

        cmd = build_action_command(node_addr, action_key)
        self._state_event.clear()
        await self._write_command(cmd)
        return await self._wait_for_exec_ok()

    async def read_firmware_version(self) -> str | None:
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_GET_VERSION))
        await self._wait_for_exec_ok()
        data = await self._wait_for_data()
        if data:
            major = int(data[0:2], 16)
            minor = int(data[2:4], 16)
            return f"{major}.{minor}"
        return None

    async def read_bus_tree(self) -> list[dict[str, Any]]:
        self._response_data = ""
        self._response_event.clear()
        await self._write_command(encode_message(CMD_GET_STATUS))
        await self._wait_for_exec_ok()
        data = await self._wait_for_data()

        if not data:
            return []

        component_count = int(data[0:2], 16)
        components = []

        for idx in range(component_count):
            self._response_data = ""
            self._response_event.clear()
            payload = format(idx, "02x")
            await self._write_command(encode_message("0300", payload))
            await self._wait_for_exec_ok()
            comp_data = await self._wait_for_data()

            if comp_data and len(comp_data) >= 16:
                components.append(
                    {
                        "node_addr": int(comp_data[0:2], 16),
                        "smart_component": int(comp_data[2:6], 16),
                        "hw_version": f"{int(comp_data[6:8], 16)}.{int(comp_data[8:10], 16)}",
                        "sw_version": f"{int(comp_data[10:12], 16)}.{int(comp_data[12:14], 16)}",
                        "bus_speed": int(comp_data[14:18], 16) if len(comp_data) >= 18 else 0,
                    }
                )

        return components

    def set_notification_handler(
        self, handler: Callable[[str, list[int]], None]
    ) -> None:
        self._on_notification = handler

    async def _write_command(self, data: bytes) -> None:
        if not self._client or not self._client.is_connected:
            raise ConnectionError("Not connected")
        _LOGGER.debug("BLE WRITE: %s", data.hex().upper())
        await self._client.write_gatt_char(CHAR_COMMAND_WRITE, data, response=True)

    def _on_state_notification(
        self, _characteristic: BleakGATTCharacteristic, data: bytearray
    ) -> None:
        hex_data = data.hex().upper()
        _LOGGER.debug("STATE received: %s", hex_data)
        self._state_data = bytes(data)
        self._state_event.set()

        if len(data) > 0:
            flags = parse_state_flags(data[0])

            if flags["status_notify"] and self._authenticated and self._on_notification:
                notify_cmd = hex_data[2:6]
                notify_payload = hex_data[6:]
                values = []
                for i in range(len(notify_payload) // 4):
                    values.append(int(notify_payload[i * 4 : i * 4 + 4], 16))
                self._on_notification(notify_cmd, values)

    def _on_data_notification(
        self, _characteristic: BleakGATTCharacteristic, data: bytearray
    ) -> None:
        hex_data = data.hex().upper()
        _LOGGER.debug("DATA received: %s", hex_data)
        self._response_data = hex_data
        self._response_event.set()

    async def _wait_for_exec_ok(self, timeout: float = BLE_COMMAND_TIMEOUT) -> bool:
        self._state_event.clear()
        try:
            await asyncio.wait_for(self._state_event.wait(), timeout)
        except asyncio.TimeoutError:
            _LOGGER.warning("Timeout waiting for state response")
            return False

        if len(self._state_data) > 0:
            flags = parse_state_flags(self._state_data[0])
            if flags["exec_ok"]:
                return True
            if flags["exec_error"]:
                _LOGGER.warning("Command execution error")
                return False
        return True

    async def _wait_for_data(self, timeout: float = BLE_COMMAND_TIMEOUT) -> str:
        if self._response_data:
            return self._response_data

        self._response_event.clear()
        try:
            await asyncio.wait_for(self._response_event.wait(), timeout)
        except asyncio.TimeoutError:
            _LOGGER.warning("Timeout waiting for data response")
            return ""
        return self._response_data
