"""Roca smart toilet / shower seat integration (In-Wash, Multiclean M4)."""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .ble_client import RocaCommandError
from .const import DOMAIN
from .coordinator import RocaCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type RocaConfigEntry = ConfigEntry[RocaCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RocaConfigEntry) -> bool:
    address = entry.data[CONF_ADDRESS]
    ble_device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if ble_device is None:
        raise ConfigEntryNotReady(f"{address} not seen by any Bluetooth adapter or proxy")

    coordinator = RocaCoordinator(hass, entry, ble_device)
    try:
        await coordinator.async_identify()
    except Exception as err:  # noqa: BLE001
        await coordinator.client.disconnect()
        raise ConfigEntryNotReady(f"Could not connect to {address}: {err}") from err

    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    _remove_stale_entities(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RocaConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.client.disconnect()
    return unload_ok


def _remove_stale_entities(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: RocaCoordinator
) -> None:
    """Drop entities from older versions / other model profiles."""
    p = coordinator.profile
    groups = {
        "number": p.numbers,
        "switch": (*p.switches, *p.activity_switches),
        "light": p.lights,
        "select": p.selects,
        "button": p.buttons,
        "binary_sensor": p.binary_sensors,
        "sensor": (*p.sensors, *p.status_sensors),
    }
    # (domain, unique_id): a key can move platform (e.g. night light switch -> light)
    wanted = {
        (domain, f"{entry.entry_id}_{d.key}") for domain, descs in groups.items() for d in descs
    }
    registry = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (ent.domain, ent.unique_id) not in wanted:
            _LOGGER.info("Removing stale entity %s", ent.entity_id)
            registry.async_remove(ent.entity_id)


def _coordinator(hass: HomeAssistant, entry_id: str | None) -> RocaCoordinator:
    entries = [
        e for e in hass.config_entries.async_loaded_entries(DOMAIN)
        if entry_id is None or e.entry_id == entry_id
    ]
    if not entries:
        raise HomeAssistantError("No loaded Roca device")
    return entries[0].runtime_data


def _hex(value: str) -> int:
    return int(str(value), 16)


def _register_services(hass: HomeAssistant) -> None:
    base = {vol.Optional("config_entry_id"): cv.string}

    async def read_register(call: ServiceCall) -> ServiceResponse:
        c = _coordinator(hass, call.data.get("config_entry_id"))
        node, reg, count = _hex(call.data["node_address"]), _hex(call.data["register_address"]), call.data["count"]
        try:
            await c._ensure_connected()
            values = await c.client.read_registers(node, reg, count)
        except (RocaCommandError, TimeoutError, OSError) as err:
            raise HomeAssistantError(str(err)) from err
        return {
            "node": f"{node:02X}",
            "register": f"{reg:04X}",
            "count": count,
            "values_decimal": values,
            "values_hex": [f"{v:04X}" for v in values],
        }

    async def write_register(call: ServiceCall) -> None:
        c = _coordinator(hass, call.data.get("config_entry_id"))
        node, reg = _hex(call.data["node_address"]), _hex(call.data["register_address"])
        values = call.data["value"]
        values = values if isinstance(values, list) else [values]
        try:
            await c._ensure_connected()
            await c.client.write_registers(node, reg, [int(v) for v in values])
        except (RocaCommandError, TimeoutError, OSError) as err:
            raise HomeAssistantError(str(err)) from err
        await c.async_request_refresh()

    async def scan_registers(call: ServiceCall) -> ServiceResponse:
        c = _coordinator(hass, call.data.get("config_entry_id"))
        node, start, count = _hex(call.data["node_address"]), _hex(call.data.get("start_register", "0000")), call.data["count"]
        try:
            await c._ensure_connected()
            values = await c.client.read_block(node, start, count)
        except (RocaCommandError, TimeoutError, OSError) as err:
            raise HomeAssistantError(str(err)) from err
        return {
            "node": f"{node:02X}",
            "registers": {f"0x{r:04X}": {"decimal": v, "hex": f"{v:04X}"} for r, v in values.items()},
        }

    hass.services.async_register(
        DOMAIN, "read_register", read_register,
        schema=vol.Schema({
            **base,
            vol.Required("node_address"): cv.string,
            vol.Required("register_address"): cv.string,
            vol.Optional("count", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
        }),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, "write_register", write_register,
        schema=vol.Schema({
            **base,
            vol.Required("node_address"): cv.string,
            vol.Required("register_address"): cv.string,
            vol.Required("value"): vol.Any(
                vol.All(vol.Coerce(int), vol.Range(min=0, max=0xFFFF)),
                [vol.All(vol.Coerce(int), vol.Range(min=0, max=0xFFFF))],
            ),
        }),
    )
    hass.services.async_register(
        DOMAIN, "scan_registers", scan_registers,
        schema=vol.Schema({
            **base,
            vol.Required("node_address"): cv.string,
            vol.Optional("start_register", default="0000"): cv.string,
            vol.Optional("count", default=32): vol.All(vol.Coerce(int), vol.Range(min=1, max=64)),
        }),
        supports_response=SupportsResponse.ONLY,
    )
