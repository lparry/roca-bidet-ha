"""Sensor platform (status, time remaining)."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [RocaSensor(coordinator, d) for d in coordinator.profile.sensors]
        + [RocaStatusSensor(coordinator, d) for d in coordinator.profile.status_sensors]
    )


class RocaSensor(RocaEntity, SensorEntity):
    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        self._attr_native_unit_of_measurement = desc.unit
        if desc.unit == "s":
            self._attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        value = self.desc.field.get(self.coordinator.data or {})
        if value is not None and self.desc.options:
            return self.desc.options.get(value, str(value))
        return value


class RocaStatusSensor(RocaEntity, SensorEntity):
    """What the seat is doing right now."""

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        self._attr_options = list(dict.fromkeys([desc.idle, *(n for n, _ in desc.states)]))

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data or {}
        values = [(name, f.get(data)) for name, f in self.desc.states]
        if all(v is None for _, v in values):
            return None
        return next((name for name, v in values if v), self.desc.idle)
