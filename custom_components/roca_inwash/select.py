"""Select platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

WASH_TYPES = {
    0: "Soft",
    1: "Intense",
    2: "Massage",
}

# Wash type is index 7 in the INUSE register block
WASH_TYPE_INUSE_INDEX = 7


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities([RocaInWashWashTypeSelect(coordinator)])


class RocaInWashWashTypeSelect(RocaInWashEntity, SelectEntity):

    def __init__(self, coordinator: RocaInWashCoordinator) -> None:
        super().__init__(coordinator, "wash_type", "Wash Type")
        self._attr_options = list(WASH_TYPES.values())
        self._attr_icon = "mdi:water-sync"
        self._reverse_map = {v: k for k, v in WASH_TYPES.items()}

    @property
    def current_option(self) -> str | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get("inuse_wash_type")
        if val is None:
            return None
        return WASH_TYPES.get(val, f"Unknown ({val})")

    async def async_select_option(self, option: str) -> None:
        value = self._reverse_map.get(option)
        if value is not None:
            await self.coordinator.async_write_inuse(WASH_TYPE_INUSE_INDEX, value)
