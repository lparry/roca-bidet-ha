"""Data update coordinator for Roca InWash."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .ble_client import RocaInWashClient
from .const import DOMAIN, NODE_WASH, POLL_INTERVAL

_LOGGER = logging.getLogger(__name__)

# INUSE registers (0x050C-0x0513) — active settings (levels 0-5)
INUSE_REGISTER_START = "050C"
INUSE_REGISTER_COUNT = 8
INUSE_KEYS = [
    "inuse_water_temperature",
    "inuse_air_temperature",
    "inuse_rear_pressure",
    "inuse_front_pressure",
    "inuse_rear_position",
    "inuse_front_position",
    "inuse_airdry_pressure",
    "inuse_wash_type",
]

# DEFAULT registers (0x0500-0x0507) — saved user preferences
DEFAULT_REGISTER_START = "0500"
DEFAULT_REGISTER_COUNT = 8
DEFAULT_KEYS = [
    "default_water_temperature",
    "default_air_temperature",
    "default_rear_pressure",
    "default_front_pressure",
    "default_rear_position",
    "default_front_position",
    "default_airdry_pressure",
    "default_wash_type",
]

# Oscillating/pulsating mode register (0x056D) — bit flags in a single 16-bit value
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

    @property
    def firmware_version(self) -> str | None:
        return self._firmware_version

    @property
    def bus_tree(self) -> list[dict]:
        return self._bus_tree

    async def async_setup(self) -> None:
        await self.client.connect()

        if not await self.client.authenticate():
            await self.client.disconnect()
            raise UpdateFailed("Authentication failed")

        self._firmware_version = await self.client.read_firmware_version()
        self._bus_tree = await self.client.read_bus_tree()
        _LOGGER.info(
            "Device setup complete: FW %s, %d bus components",
            self._firmware_version,
            len(self._bus_tree),
        )

        self.client.set_notification_handler(self._handle_notification)

    async def _async_update_data(self) -> dict[str, Any]:
        if not self.client.is_connected:
            try:
                await self.client.connect()
                if not await self.client.authenticate():
                    raise UpdateFailed("Re-authentication failed")
            except Exception as err:
                raise UpdateFailed(f"Connection failed: {err}") from err

        data: dict[str, Any] = {}

        try:
            values = await self.client.read_register(
                NODE_WASH, INUSE_REGISTER_START, INUSE_REGISTER_COUNT
            )
            for i, key in enumerate(INUSE_KEYS):
                data[key] = values[i] if i < len(values) else None
        except Exception as err:
            _LOGGER.debug("Failed to read INUSE registers: %s", err)
            for key in INUSE_KEYS:
                data[key] = None

        try:
            values = await self.client.read_register(
                NODE_WASH, DEFAULT_REGISTER_START, DEFAULT_REGISTER_COUNT
            )
            for i, key in enumerate(DEFAULT_KEYS):
                data[key] = values[i] if i < len(values) else None
        except Exception as err:
            _LOGGER.debug("Failed to read DEFAULT registers: %s", err)
            for key in DEFAULT_KEYS:
                data[key] = None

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

    def _handle_notification(self, command: str, values: list[int]) -> None:
        _LOGGER.debug("Notification: cmd=%s values=%s", command, values)
        if self.data is not None:
            self.async_set_updated_data(self.data)

    async def async_write_inuse(self, index: int, value: int) -> bool:
        """Write a single INUSE parameter by batch-writing all 8 registers."""
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        current = self._get_inuse_values()
        current[index] = value
        result = await self.client.write_register(
            NODE_WASH, INUSE_REGISTER_START, current
        )
        if result:
            await self.async_request_refresh()
        return result

    async def async_write_defaults(self, index: int, value: int) -> bool:
        """Write a single DEFAULT parameter by batch-writing all 8 registers."""
        if not self.client.is_connected or not self.client.is_authenticated:
            return False
        current = self._get_default_values()
        current[index] = value
        result = await self.client.write_register(
            NODE_WASH, DEFAULT_REGISTER_START, current
        )
        if result:
            await self.async_request_refresh()
        return result

    def _get_inuse_values(self) -> list[int]:
        """Get current INUSE values from last poll, defaulting to 0."""
        values = []
        for key in INUSE_KEYS:
            val = (self.data or {}).get(key, 0)
            values.append(val if val is not None else 0)
        return values

    def _get_default_values(self) -> list[int]:
        """Get current DEFAULT values from last poll, defaulting to 0."""
        values = []
        for key in DEFAULT_KEYS:
            val = (self.data or {}).get(key, 0)
            values.append(val if val is not None else 0)
        return values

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
        if result:
            await self.async_request_refresh()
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
