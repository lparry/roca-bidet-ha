"""Sensor platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

SENSOR_DESCRIPTIONS: list[tuple[str, str, str | None, str | None, str | None, bool]] = [
    # (data_key, name, device_class, unit, icon, enabled_default)
    ("water_temperature", "Water Temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, None, True),
    ("air_temperature", "Air Temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, None, True),
    ("cold_water_inlet", "Cold Water Inlet", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, None, True),
    ("rear_pressure", "Rear Wash Pressure", None, None, "mdi:water-pump", True),
    ("front_pressure", "Front Wash Pressure", None, None, "mdi:water-pump", True),
    ("rear_position", "Rear Nozzle Position", None, None, "mdi:arrow-left-right", True),
    ("front_position", "Front Nozzle Position", None, None, "mdi:arrow-left-right", True),
    ("airdry_level", "Air Dryer Level", None, None, "mdi:fan", True),
    ("wash_mode", "Wash Mode", None, None, "mdi:water-sync", True),
    # Raw Fahrenheit values for debugging (disabled by default)
    ("raw_water_temperature", "Water Temp (raw °F)", None, None, "mdi:thermometer", False),
    ("raw_air_temperature", "Air Temp (raw °F)", None, None, "mdi:thermometer", False),
    ("raw_cold_water_inlet", "Cold Water Inlet (raw °F)", None, None, "mdi:thermometer", False),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashSensor(coordinator, key, name, device_class, unit, icon, enabled)
        for key, name, device_class, unit, icon, enabled in SENSOR_DESCRIPTIONS
    )


class RocaInWashSensor(RocaInWashEntity, SensorEntity):

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        device_class: str | None,
        unit: str | None,
        icon: str | None,
        enabled_default: bool,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_entity_registry_enabled_default = enabled_default
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> float | int | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._key)
