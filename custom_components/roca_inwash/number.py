"""Number platform (wash/dryer levels and times)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RocaNumber(coordinator, d) for d in coordinator.profile.numbers)


class RocaNumber(RocaEntity, NumberEntity):
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        self._attr_native_min_value = desc.min
        self._attr_native_max_value = desc.max
        self._attr_native_step = desc.step
        self._attr_native_unit_of_measurement = desc.unit

    @property
    def native_value(self) -> float | None:
        return self.desc.field.get(self.coordinator.data or {})

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_fields([(self.desc.field, int(value))])
