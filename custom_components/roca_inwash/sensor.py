"""Sensor platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

WASH_TYPE_MAP = {0: "Soft", 1: "Intense", 2: "Massage"}

SENSOR_DESCRIPTIONS: list[tuple[str, str, str | None, bool]] = [
    # (data_key, name, icon, enabled_default)

    # Active wash type status (read-only)
    ("inuse_wash_type", "Wash Type", "mdi:water-sync", True),

    # DEFAULT register values (diagnostic)
    ("default_water_temperature", "Default Water Temp Level", "mdi:thermometer-water", False),
    ("default_air_temperature", "Default Air Temp Level", "mdi:thermometer", False),
    ("default_rear_pressure", "Default Rear Pressure", "mdi:water-pump", False),
    ("default_front_pressure", "Default Front Pressure", "mdi:water-pump", False),
    ("default_rear_position", "Default Rear Position", "mdi:arrow-left-right", False),
    ("default_front_position", "Default Front Position", "mdi:arrow-left-right", False),
    ("default_airdry_pressure", "Default Air Dryer", "mdi:fan", False),
    ("default_wash_type", "Default Wash Type", "mdi:water-sync", False),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    entities: list[SensorEntity] = []

    for key, name, icon, enabled in SENSOR_DESCRIPTIONS:
        if key == "inuse_wash_type":
            entities.append(RocaWashTypeSensor(coordinator, key, name, icon, enabled))
        else:
            entities.append(RocaInWashSensor(coordinator, key, name, icon, enabled))

    async_add_entities(entities)


class RocaInWashSensor(RocaInWashEntity, SensorEntity):

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        icon: str | None,
        enabled_default: bool,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._attr_entity_registry_enabled_default = enabled_default
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> float | int | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._key)


class RocaWashTypeSensor(RocaInWashEntity, SensorEntity):

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        icon: str | None,
        enabled_default: bool,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._attr_entity_registry_enabled_default = enabled_default
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get(self._key)
        if val is None:
            return None
        return WASH_TYPE_MAP.get(val, f"Unknown ({val})")
