"""Data update coordinator for Roca InWash."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .ble_client import RocaInWashClient
from .const import DOMAIN, NODE_WASH, POLL_INTERVAL

_LOGGER = logging.getLogger(__name__)

# Settings registers at DEFAULT base (0x0500+offset) — persistent saved preferences.
SETTING_PARAMS: list[tuple[str, int]] = [
    ("water_temperature", 0),
    ("air_temperature", 1),
    ("rear_pressure", 2),
    ("front_pressure", 3),
    ("rear_position", 4),
    ("front_position", 5),
    ("airdry_pressure", 6),
    ("wash_type", 7),
]

DEFAULT_BASE = 0x0500
INUSE_BASE = 0x050C

# Oscillating/pulsating mode register (0x056D) — bit flags
OSCILLATING_REGISTER = "056D"
OSCILLATING_FLAGS: list[tuple[str, int]] = [
    ("rear_oscillating", 13),
    ("front_oscillating", 12),
    ("dryer_oscillating", 14),
    ("rear_pulsating", 9),
    ("front_pulsating", 8),
]


class RocaInWashCoordinator(DataUpdateCoordinator[dict[str, Any]]):

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: RocaInWashClient,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=POLL_INTERVAL),
            config_entry=entry,
        )
        self.client = client
        self._bus_tree: list[dict] = []
        self._firmware_version: str | None = None
        # self._debounce_cancel: CALLBACK_TYPE | None = None

    @property
    def firmware_version(self) -> str | None:
        return self._firmware_version

    @property
    def bus_tree(self) -> list[dict]:
        return self._bus_tree

    async def _async_connect(self) -> None:
        await self.client.connect()
        if not await self.client.authenticate():
            raise UpdateFailed("Authentication failed")
        # self.client.set_notification_handler(self._handle_notification)
        if not self._firmware_version:
            self._firmware_version = await self.client.read_firmware_version()
            self._bus_tree = await self.client.read_bus_tree()
            _LOGGER.info(
                "Device setup complete: FW %s, %d bus components",
                self._firmware_version,
                len(self._bus_tree),
            )

    async def _async_update_data(self) -> dict[str, Any]:
        if not self.client.is_connected:
            try:
                await self._async_connect()
            except Exception as err:
                raise UpdateFailed(f"Connection failed: {err}") from err

        data: dict[str, Any] = {}

        for key, offset in SETTING_PARAMS:
            val = await self._read_setting(offset)
            data[key] = val

        try:
            values = await self.client.read_register(
                NODE_WASH, OSCILLATING_REGISTER, 1
            )
            osc_val = values[0] if values else 0
            data["_oscillating_raw"] = osc_val
            for flag_key, bit_pos in OSCILLATING_FLAGS:
                data[flag_key] = bool((osc_val >> bit_pos) & 1)
        except Exception as err:
            _LOGGER.debug("Failed to read oscillating register: %s", err)
            data["_oscillating_raw"] = 0
            for flag_key, _ in OSCILLATING_FLAGS:
                data[flag_key] = None

        return data

    async def _read_setting(self, offset: int) -> int | None:
        """Read a setting from the DEFAULT register (persistent preferences)."""
        reg = format(DEFAULT_BASE + offset, "04X")
        try:
            values = await self.client.read_register(NODE_WASH, reg, 1)
            if values and values[0] is not None:
                return values[0]
        except Exception:
            pass
        return None

    # Disabled: toilet doesn't send BLE notifications on physical changes.
    # Kept for future use if firmware adds support.
    # def _handle_notification(self, command: str, values: list[int]) -> None:
    #     _LOGGER.debug("Notification: cmd=%s values=%s", command, values)
    #     if self._debounce_cancel:
    #         self._debounce_cancel()
    #     self._debounce_cancel = async_call_later(
    #         self.hass, 1, self._on_device_changed
    #     )
    #
    # async def _on_device_changed(self, _now: Any = None) -> None:
    #     self._debounce_cancel = None
    #     _LOGGER.debug("Refreshing data after device notification")
    #     await self.async_request_refresh()

    async def async_write_setting(self, offset: int, value: int) -> bool:
        """Write to INUSE (immediate effect) and DEFAULT (persistent)."""
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        inuse_reg = format(INUSE_BASE + offset, "04X")
        default_reg = format(DEFAULT_BASE + offset, "04X")
        result = await self.client.write_register(NODE_WASH, inuse_reg, [value])
        await self.client.write_register(NODE_WASH, default_reg, [value])
        if result:
            for key, off in SETTING_PARAMS:
                if off == offset:
                    if self.data is not None:
                        self.data[key] = value
                        self.async_set_updated_data(self.data)
                    break
        return result

    async def async_set_oscillating_flag(self, bit_pos: int, on: bool) -> bool:
        """Set or clear a single bit in the oscillating register 0x056D."""
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        current = (self.data or {}).get("_oscillating_raw", 0) or 0
        if on:
            new_val = current | (1 << bit_pos)
        else:
            new_val = current & ~(1 << bit_pos)
        result = await self.client.write_register(
            NODE_WASH, OSCILLATING_REGISTER, [new_val]
        )
        if result and self.data is not None:
            self.data["_oscillating_raw"] = new_val
            for flag_key, bp in OSCILLATING_FLAGS:
                self.data[flag_key] = bool((new_val >> bp) & 1)
            self.async_set_updated_data(self.data)
        return result

    async def async_write_register(
        self, node: str, register: str, value: int
    ) -> bool:
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        result = await self.client.write_register(node, register, [value])
        if result:
            await self.async_request_refresh()
        return result

    async def async_execute_action(self, node: str, action_key: str) -> bool:
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        return await self.client.execute_action(node, action_key)
