"""Binary sensor platform (live status)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RocaBinarySensor(coordinator, d) for d in coordinator.profile.binary_sensors)


class RocaBinarySensor(RocaEntity, BinarySensorEntity):
    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        if desc.device_class:
            self._attr_device_class = BinarySensorDeviceClass(desc.device_class)

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data or {}
        values = [f.get(data) for f in self.desc.fields]
        if all(v is None for v in values):
            return None
        return any(v for v in values if v)

    @property
    def extra_state_attributes(self) -> dict | None:
        profile = self.coordinator.profile
        if self.desc.key != "problem" or profile.error_register is None:
            return None
        word = (self.coordinator.data or {}).get(profile.error_register) or 0
        return {"errors": [name for bit, name in profile.errors.items() if word >> bit & 1]}
