"""BLE client for Roca smart toilets / shower seats (In-Wash, Multiclean)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .challenge import decrypt_challenge, derive_key, encrypt_challenge
from .const import (
    BLE_COMMAND_TIMEOUT,
    CHAR_COMMAND_WRITE,
    CHAR_DATA_NOTIFY,
    CHAR_STATE_NOTIFY,
    CMD_ACTION,
    CMD_CHALLENGE_APP,
    CMD_CHALLENGE_DEVICE,
    CMD_GET_PRODUCT_INFO,
    CMD_GET_STATUS,
    CMD_GET_VERSION,
    CMD_READ,
    CMD_WRITE,
    MAX_REGISTERS_PER_COMMAND,
)

_LOGGER = logging.getLogger(__name__)

OUR_CHALLENGE_PLAINTEXT = "1111111111111111"

# State characteristic, first byte flags
FLAG_PENDING = 1 << 0
FLAG_EXEC_OK = 1 << 1
FLAG_EXEC_ERROR = 1 << 2
FLAG_STATUS = 1 << 4

# A state notification with FLAG_STATUS carries "<node 2B><10 words>": the
# live status registers 0x0701-0x070A of that node.
STATUS_FIRST_REGISTER = 0x0701


class RocaCommandError(Exception):
    """A command was rejected by the device or timed out."""


class RocaBleClient:
    """Connection, authentication and serialised command exchange.

    All commands go through a single lock: the device answers on shared
    notify characteristics, so two commands in flight would get each other's
    replies (which is what happened in the original client).
    """

    def __init__(
        self,
        ble_device: BLEDevice,
        on_disconnect: Callable[[], None] | None = None,
    ) -> None:
        self._ble_device = ble_device
        self._client: BleakClientWithServiceCache | None = None
        self._authenticated = False
        self._lock = asyncio.Lock()
        self._on_disconnect = on_disconnect

        self._expect_header: str | None = None
        self._data: str | None = None
        self._data_event = asyncio.Event()
        self._result_flags: int | None = None
        self._result_event = asyncio.Event()

        self._status_callback: Callable[[str, dict[int, int]], None] | None = None

    # ── connection ──────────────────────────────────────────────────────────

    def set_ble_device(self, ble_device: BLEDevice) -> None:
        self._ble_device = ble_device

    def set_status_callback(
        self, callback: Callable[[str, dict[int, int]], None] | None
    ) -> None:
        self._status_callback = callback

    @property
    def is_connected(self) -> bool:
        return self._client is not None and self._client.is_connected

    @property
    def is_ready(self) -> bool:
        return self.is_connected and self._authenticated

    async def connect(self) -> None:
        """Connect and authenticate (no-op if already done)."""
        async with self._lock:
            if self.is_ready:
                return
            await self._disconnect_locked()
            self._client = await establish_connection(
                BleakClientWithServiceCache,
                self._ble_device,
                self._ble_device.name or self._ble_device.address,
                disconnected_callback=self._handle_disconnect,
            )
            await self._client.start_notify(CHAR_STATE_NOTIFY, self._on_state)
            await self._client.start_notify(CHAR_DATA_NOTIFY, self._on_data)
            if not await self._authenticate():
                await self._disconnect_locked()
                raise RocaCommandError("Authentication failed")
            _LOGGER.debug("Connected and authenticated to %s", self._ble_device.address)

    async def disconnect(self) -> None:
        async with self._lock:
            await self._disconnect_locked()

    async def _disconnect_locked(self) -> None:
        client, self._client = self._client, None
        self._authenticated = False
        if client is not None and client.is_connected:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001
                pass

    def _handle_disconnect(self, _client) -> None:
        _LOGGER.debug("Disconnected from %s", self._ble_device.address)
        self._authenticated = False
        self._client = None
        if self._on_disconnect:
            self._on_disconnect()

    # ── notifications ───────────────────────────────────────────────────────

    def _on_state(self, _char: BleakGATTCharacteristic, data: bytearray) -> None:
        if not data:
            return
        flags = data[0]
        _LOGGER.debug("STATE %s", data.hex().upper())
        if flags & FLAG_STATUS and len(data) >= 3 and self._status_callback:
            node = data[1:3].hex().upper()[-2:]
            words = data[3:]
            values = {
                STATUS_FIRST_REGISTER + i: int.from_bytes(words[i * 2 : i * 2 + 2], "big")
                for i in range(len(words) // 2)
            }
            try:
                self._status_callback(node, values)
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Status callback failed")
        if flags & (FLAG_EXEC_OK | FLAG_EXEC_ERROR):
            self._result_flags = flags
            self._result_event.set()

    def _on_data(self, _char: BleakGATTCharacteristic, data: bytearray) -> None:
        hex_data = data.hex().upper()
        _LOGGER.debug("DATA %s", hex_data)
        if self._expect_header is None or hex_data.startswith(self._expect_header):
            self._data = hex_data
            self._data_event.set()

    # ── command exchange ────────────────────────────────────────────────────

    async def _exchange(
        self, payload: bytes, expect_header: str | None, want_data: bool
    ) -> str | None:
        """Send one command and wait for its result (and data, if wanted).

        Must be called with the lock held.
        """
        if not self.is_connected:
            raise RocaCommandError("Not connected")
        self._expect_header = expect_header
        self._data = None
        self._data_event.clear()
        self._result_flags = None
        self._result_event.clear()
        _LOGGER.debug("WRITE %s", payload.hex().upper())
        await self._client.write_gatt_char(CHAR_COMMAND_WRITE, payload, response=True)
        try:
            async with asyncio.timeout(BLE_COMMAND_TIMEOUT):
                await self._result_event.wait()
                if self._result_flags & FLAG_EXEC_ERROR:
                    raise RocaCommandError(f"Device rejected {payload.hex().upper()}")
                if want_data:
                    await self._data_event.wait()
        except TimeoutError as err:
            raise RocaCommandError(f"Timeout on {payload.hex().upper()}") from err
        return self._data

    async def _command(
        self, hex_cmd: str, expect_header: str | None = None, want_data: bool = False
    ) -> str | None:
        async with self._lock:
            return await self._exchange(bytes.fromhex(hex_cmd), expect_header, want_data)

    async def _authenticate(self) -> bool:
        """AES challenge handshake. Called with the lock held."""
        info = await self._exchange(bytes.fromhex(CMD_GET_PRODUCT_INFO), None, True)
        mac = info[8:20] if info and len(info) >= 20 else None
        if not mac:
            _LOGGER.error("Could not read device MAC during authentication")
            return False
        key = derive_key(mac)

        challenge = await self._exchange(bytes.fromhex(CMD_CHALLENGE_APP), None, True)
        decrypted = decrypt_challenge(challenge[:32], key)
        await self._exchange(bytes.fromhex(CMD_CHALLENGE_APP + decrypted), None, False)

        ours = encrypt_challenge(OUR_CHALLENGE_PLAINTEXT, key)
        answer = await self._exchange(bytes.fromhex(CMD_CHALLENGE_DEVICE + ours), None, True)
        if answer and OUR_CHALLENGE_PLAINTEXT in answer:
            self._authenticated = True
            return True
        _LOGGER.error("Authentication failed: device response mismatch")
        return False

    # ── public API ──────────────────────────────────────────────────────────

    async def read_registers(self, node: int, register: int, count: int = 1) -> list[int]:
        """Read up to MAX_REGISTERS_PER_COMMAND consecutive registers."""
        if not 1 <= count <= MAX_REGISTERS_PER_COMMAND:
            raise ValueError("count out of range")
        header = f"{node:02X}{register:04X}{count:02X}"
        data = await self._command(CMD_READ + header, expect_header=header, want_data=True)
        payload = data[len(header) :]
        if len(payload) < count * 4:
            raise RocaCommandError(f"Short reply for {header}: {data}")
        return [int(payload[i * 4 : i * 4 + 4], 16) for i in range(count)]

    async def read_block(self, node: int, register: int, count: int) -> dict[int, int]:
        """Read any number of registers, in chunks."""
        out: dict[int, int] = {}
        offset = 0
        while offset < count:
            n = min(MAX_REGISTERS_PER_COMMAND, count - offset)
            values = await self.read_registers(node, register + offset, n)
            for i, value in enumerate(values):
                out[register + offset + i] = value
            offset += n
        return out

    async def write_registers(self, node: int, register: int, values: list[int]) -> None:
        payload = "".join(f"{v & 0xFFFF:04X}" for v in values)
        await self._command(f"{CMD_WRITE}{node:02X}{register:04X}{len(values):02X}{payload}")

    async def execute_action(self, node: int, action_key: str) -> None:
        raw = f"{CMD_ACTION}{node:02X}{action_key}".ljust(26, "0")
        await self._command(raw)

    async def read_firmware_version(self) -> str | None:
        data = await self._command(CMD_GET_VERSION, want_data=True)
        if data and len(data) >= 4:
            return f"{int(data[0:2], 16)}.{int(data[2:4], 16)}"
        return None

    async def read_bus_tree(self) -> list[dict]:
        data = await self._command(CMD_GET_STATUS, want_data=True)
        if not data:
            return []
        components = []
        for idx in range(int(data[0:2], 16)):
            comp = await self._command(f"0300{idx:02X}", want_data=True)
            if comp and len(comp) >= 16:
                components.append(
                    {
                        "node_addr": int(comp[0:2], 16),
                        "smart_component": int(comp[2:6], 16),
                        "hw_version": f"{int(comp[6:8], 16)}.{int(comp[8:10], 16)}",
                        "sw_version": f"{int(comp[10:12], 16)}.{int(comp[12:14], 16)}",
                    }
                )
        return components
