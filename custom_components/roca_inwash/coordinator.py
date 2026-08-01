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


def _f_to_c(fahrenheit: int | None) -> float | None:
    """Convert Fahrenheit raw value to Celsius."""
    if fahrenheit is None:
        return None
    return round((fahrenheit - 32) * 5 / 9, 1)


# Registers confirmed present on node 0x0A (smart component 39)
REGISTERS_NODE_0A: list[tuple[str, str, str, bool]] = [
    # (name, register, description, is_temperature_f)
    ("cold_water_inlet", "000F", "Cold Water Inlet", True),
    ("water_temperature", "0010", "Water Temperature", True),
    ("air_temperature", "0011", "Air/Ambient Temperature", True),
    ("rear_pressure", "0012", "Rear Wash Pressure", False),
    ("front_pressure", "0013", "Front Wash Pressure", False),
    ("rear_position", "0014", "Rear Nozzle Position", False),
    ("front_position", "0015", "Front Nozzle Position", False),
    ("airdry_level", "0016", "Air Dryer Level", False),
    ("wash_mode", "0017", "Wash Mode", False),
    ("reg_001E", "001E", "Register 0x001E", False),
    ("reg_001F", "001F", "Register 0x001F", False),
]

# Registers on node 0x00 (main controller)
REGISTERS_NODE_00: list[tuple[str, str, str, bool]] = [
    ("sys_000F", "000F", "System 0x000F", False),
    ("sys_0010", "0010", "System 0x0010", False),
]


class RocaInWashCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator that polls the Roca InWash device over BLE."""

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

        for name, register, _desc, is_temp_f in REGISTERS_NODE_0A:
            try:
                values = await self.client.read_register(NODE_WASH, register, 1)
                raw = values[0] if values else None
                data[f"raw_{name}"] = raw
                if is_temp_f:
                    data[name] = _f_to_c(raw)
                else:
                    data[name] = raw
            except Exception as err:
                _LOGGER.debug("Failed to read %s: %s", name, err)
                data[name] = None
                data[f"raw_{name}"] = None

        for name, register, _desc, _is_temp in REGISTERS_NODE_00:
            try:
                values = await self.client.read_register("00", register, 1)
                data[name] = values[0] if values else None
            except Exception as err:
                _LOGGER.debug("Failed to read %s: %s", name, err)
                data[name] = None

        return data

    def _handle_notification(self, command: str, values: list[int]) -> None:
        _LOGGER.debug("Notification: cmd=%s values=%s", command, values)
        if self.data is not None:
            self.async_set_updated_data(self.data)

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
