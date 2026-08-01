"""Sensor platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

WASH_TYPE_MAP = {0: "Soft", 1: "Intense", 2: "Massage"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities([RocaWashTypeSensor(coordinator)])


class RocaWashTypeSensor(RocaInWashEntity, SensorEntity):

    def __init__(self, coordinator: RocaInWashCoordinator) -> None:
        super().__init__(coordinator, "wash_type", "Wash Type")
        self._attr_icon = "mdi:water-sync"

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get("wash_type")
        if val is None:
            return None
        return WASH_TYPE_MAP.get(val, f"Unknown ({val})")
