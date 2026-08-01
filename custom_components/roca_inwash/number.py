"""Number platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

# INUSE registers are levels (0-5), written via batch command to 0x050C-0x0513.
# Index = position within the 8-register block.
NUMBERS: list[tuple[str, str, str, int, float, float, float, str | None]] = [
    # (key, name, inuse_data_key, index, min, max, step, icon)
    ("set_water_temperature", "Water Temperature Level", "inuse_water_temperature", 0, 0, 3, 1, "mdi:thermometer-water"),
    ("set_air_temperature", "Air Temperature Level", "inuse_air_temperature", 1, 0, 3, 1, "mdi:thermometer"),
    ("set_rear_pressure", "Rear Wash Pressure", "inuse_rear_pressure", 2, 1, 5, 1, "mdi:water-pump"),
    ("set_front_pressure", "Front Wash Pressure", "inuse_front_pressure", 3, 1, 5, 1, "mdi:water-pump"),
    ("set_rear_position", "Rear Nozzle Position", "inuse_rear_position", 4, 1, 5, 1, "mdi:arrow-left-right"),
    ("set_front_position", "Front Nozzle Position", "inuse_front_position", 5, 1, 5, 1, "mdi:arrow-left-right"),
    ("set_airdry_level", "Air Dryer Level", "inuse_airdry_pressure", 6, 1, 3, 1, "mdi:fan"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashNumber(coordinator, key, name, data_key, index, mn, mx, step, icon)
        for key, name, data_key, index, mn, mx, step, icon in NUMBERS
    )


class RocaInWashNumber(RocaInWashEntity, NumberEntity):

    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key, name, data_key, index, min_val, max_val, step, icon):
        super().__init__(coordinator, key, name)
        self._data_key = data_key
        self._index = index
        self._attr_native_min_value = min_val
        self._attr_native_max_value = max_val
        self._attr_native_step = step
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._data_key)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_inuse(self._index, int(value))
