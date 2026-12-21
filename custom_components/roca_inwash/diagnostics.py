"""Diagnostics: identity, bus tree and the polled registers."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    c = entry.runtime_data
    return {
        "profile": c.profile.name if c.profile else None,
        "system_id": c.system_id,
        "reference": c.reference,
        "firmware_version": c.firmware_version,
        "bus_tree": c.bus_tree,
        "registers": {f"0x{r:04X}": f"0x{v:04X}" for r, v in sorted((c.data or {}).items())},
    }
