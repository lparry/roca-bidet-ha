"""Diagnostics for Roca InWash — dumps bus tree and raw register scans."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .coordinator import RocaInWashCoordinator

_LOGGER = logging.getLogger(__name__)

SCAN_REGISTER_COUNT = 64


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    client = coordinator.client

    diag: dict[str, Any] = {
        "firmware_version": coordinator.firmware_version,
        "bus_tree": coordinator.bus_tree,
        "current_data": coordinator.data,
        "register_scan": {},
    }

    if not client.is_connected or not client.is_authenticated:
        diag["error"] = "Not connected or not authenticated"
        return diag

    discovered_nodes = set()
    for comp in coordinator.bus_tree:
        node_hex = format(comp["node_addr"], "02X")
        discovered_nodes.add(node_hex)

    for node in sorted(discovered_nodes):
        node_data: dict[str, int | None] = {}
        for reg_idx in range(SCAN_REGISTER_COUNT):
            reg_hex = format(reg_idx, "04X")
            try:
                values = await client.read_register(node, reg_hex, 1)
                if values:
                    node_data[f"0x{reg_hex}"] = values[0]
            except Exception:
                pass

        diag["register_scan"][f"node_0x{node}"] = node_data

    return diag
