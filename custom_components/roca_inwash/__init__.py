"""Roca InWash Smart Toilet integration for Home Assistant."""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers import config_validation as cv

from .ble_client import RocaInWashClient
from .const import DOMAIN
from .coordinator import RocaInWashCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.BUTTON,
]

type RocaInWashConfigEntry = ConfigEntry[RocaInWashCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: RocaInWashConfigEntry) -> bool:
    address = entry.data[CONF_ADDRESS]
    client = RocaInWashClient(address)
    coordinator = RocaInWashCoordinator(hass, client, entry)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    _register_services(hass, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RocaInWashConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator: RocaInWashCoordinator = entry.runtime_data
        await coordinator.client.disconnect()
    return unload_ok


def _register_services(hass: HomeAssistant, coordinator: RocaInWashCoordinator) -> None:
    if hass.services.has_service(DOMAIN, "read_register"):
        return

    async def _ensure_connected() -> bool:
        if not coordinator.client.is_connected:
            try:
                await coordinator.client.connect()
                if not await coordinator.client.authenticate():
                    return False
                coordinator.client.set_notification_handler(
                    coordinator._handle_notification
                )
            except Exception:
                return False
        return True

    async def handle_read_register(call: ServiceCall) -> ServiceResponse:
        node = call.data["node_address"].upper()
        register = call.data["register_address"].upper()
        count = call.data.get("count", 1)

        if not await _ensure_connected():
            return {"error": "Could not connect/authenticate"}

        try:
            values = await coordinator.client.read_register(node, register, count)
        except Exception as err:
            return {"error": str(err)}

        result = {
            "node": node,
            "register": register,
            "count": count,
            "values_decimal": values,
            "values_hex": [format(v, "04X") for v in values],
        }
        _LOGGER.info("Read register result: %s", result)
        return result

    async def handle_write_register(call: ServiceCall) -> None:
        node = call.data["node_address"].upper()
        register = call.data["register_address"].upper()
        value = int(call.data["value"])

        success = await coordinator.async_write_register(node, register, value)
        _LOGGER.info(
            "Write register node=%s reg=%s val=%d success=%s",
            node, register, value, success,
        )

    async def handle_scan_registers(call: ServiceCall) -> ServiceResponse:
        node = call.data["node_address"].upper()
        start = call.data.get("start_register", "0000").upper()
        count = call.data.get("count", 32)
        start_int = int(start, 16)

        results: dict[str, dict] = {}
        for i in range(count):
            reg_hex = format(start_int + i, "04X")
            try:
                values = await coordinator.client.read_register(node, reg_hex, 1)
                val = values[0] if values else None
                if val is not None:
                    results[f"0x{reg_hex}"] = {
                        "decimal": val,
                        "hex": format(val, "04X"),
                    }
                    _LOGGER.info(
                        "SCAN node=0x%s reg=0x%s → %d (0x%04X)",
                        node, reg_hex, val, val,
                    )
            except Exception as err:
                _LOGGER.debug("SCAN node=0x%s reg=0x%s → error: %s", node, reg_hex, err)

        return {"node": node, "start": start, "count": count, "registers": results}

    hass.services.async_register(
        DOMAIN,
        "read_register",
        handle_read_register,
        schema=vol.Schema({
            vol.Required("node_address"): cv.string,
            vol.Required("register_address"): cv.string,
            vol.Optional("count", default=1): vol.All(int, vol.Range(min=1, max=8)),
        }),
        supports_response=SupportsResponse.OPTIONAL,
    )

    hass.services.async_register(
        DOMAIN,
        "write_register",
        handle_write_register,
        schema=vol.Schema({
            vol.Required("node_address"): cv.string,
            vol.Required("register_address"): cv.string,
            vol.Required("value"): vol.Coerce(int),
        }),
    )

    hass.services.async_register(
        DOMAIN,
        "scan_registers",
        handle_scan_registers,
        schema=vol.Schema({
            vol.Required("node_address"): cv.string,
            vol.Optional("start_register", default="0000"): cv.string,
            vol.Optional("count", default=32): vol.All(int, vol.Range(min=1, max=64)),
        }),
        supports_response=SupportsResponse.OPTIONAL,
    )
