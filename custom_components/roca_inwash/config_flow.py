"""Config flow for Roca InWash integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS

from .const import DOMAIN, MANUFACTURER_ID
from .protocol import parse_manufacturer_data

_LOGGER = logging.getLogger(__name__)


class RocaInWashConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Roca InWash."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_devices: dict[str, BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        mfr_data = discovery_info.manufacturer_data.get(MANUFACTURER_ID)
        name = "Roca InWash"
        if mfr_data:
            info = parse_manufacturer_data(mfr_data)
            if info and info.get("serial_number"):
                name = f"Roca InWash {info['serial_number'][-4:]}"

        self.context["title_placeholders"] = {"name": name}
        self._discovered_devices[discovery_info.address] = discovery_info
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            address = list(self._discovered_devices.keys())[0]
            return self.async_create_entry(
                title=self.context.get("title_placeholders", {}).get(
                    "name", "Roca InWash"
                ),
                data={CONF_ADDRESS: address},
            )
        return self.async_show_form(
            step_id="confirm",
            description_placeholders=self.context.get("title_placeholders", {}),
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"Roca InWash ({address[-5:]})",
                data={CONF_ADDRESS: address},
            )

        discovered = async_discovered_service_info(self.hass)
        roca_devices: dict[str, str] = {}
        for info in discovered:
            if MANUFACTURER_ID in info.manufacturer_data:
                mfr_data = info.manufacturer_data[MANUFACTURER_ID]
                parsed = parse_manufacturer_data(mfr_data)
                label = info.address
                if parsed and parsed.get("serial_number"):
                    label = f"Roca InWash {parsed['serial_number'][-4:]} ({info.address})"
                roca_devices[info.address] = label

        if not roca_devices:
            return self.async_show_form(
                step_id="user",
                data_schema=vol.Schema(
                    {vol.Required(CONF_ADDRESS): str}
                ),
                errors={"base": "no_devices_found"} if user_input is not None else {},
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): vol.In(roca_devices)}
            ),
            errors=errors,
        )
