"""Number platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NODE_WASH
from .coordinator import RocaInWashCoordinator, _f_to_c
from .entity import RocaInWashEntity


def _c_to_f(celsius: float) -> int:
    return round(celsius * 9 / 5 + 32)


# Temperature setpoints (display Celsius, write Fahrenheit)
TEMP_NUMBERS: list[tuple[str, str, str, str, str, float, float, float, str | None]] = [
    # (key, name, node, register, raw_data_key, min_c, max_c, step, icon)
    ("set_water_temperature", "Water Temperature Setpoint", NODE_WASH, "0010", "raw_water_temperature", 30.0, 42.0, 0.5, "mdi:thermometer-water"),
    ("set_air_temperature", "Air Temperature Setpoint", NODE_WASH, "0011", "raw_air_temperature", 20.0, 65.0, 0.5, "mdi:thermometer"),
]

# Raw value controls (read/write as-is)
RAW_NUMBERS: list[tuple[str, str, str, str, str, float, float, float, str | None]] = [
    # (key, name, node, register, data_key, min, max, step, icon)
    ("set_rear_pressure", "Rear Wash Pressure", NODE_WASH, "0012", "rear_pressure", 0, 255, 1, "mdi:water-pump"),
    ("set_front_pressure", "Front Wash Pressure", NODE_WASH, "0013", "front_pressure", 0, 255, 1, "mdi:water-pump"),
    ("set_rear_position", "Rear Nozzle Position", NODE_WASH, "0014", "rear_position", 0, 255, 1, "mdi:arrow-left-right"),
    ("set_front_position", "Front Nozzle Position", NODE_WASH, "0015", "front_position", 0, 255, 1, "mdi:arrow-left-right"),
    ("set_airdry_level", "Air Dryer Level", NODE_WASH, "0016", "airdry_level", 0, 20, 1, "mdi:fan"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    entities: list[NumberEntity] = []

    for key, name, node, register, raw_key, mn, mx, step, icon in TEMP_NUMBERS:
        entities.append(
            RocaInWashTempNumber(coordinator, key, name, node, register, raw_key, mn, mx, step, icon)
        )
    for key, name, node, register, data_key, mn, mx, step, icon in RAW_NUMBERS:
        entities.append(
            RocaInWashRawNumber(coordinator, key, name, node, register, data_key, mn, mx, step, icon)
        )

    async_add_entities(entities)


class RocaInWashTempNumber(RocaInWashEntity, NumberEntity):
    """Temperature setpoint — displays Celsius, writes Fahrenheit."""

    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key, name, node, register, raw_data_key, min_val, max_val, step, icon):
        super().__init__(coordinator, key, name)
        self._node = node
        self._register = register
        self._raw_data_key = raw_data_key
        self._attr_native_min_value = min_val
        self._attr_native_max_value = max_val
        self._attr_native_step = step
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        raw = self.coordinator.data.get(self._raw_data_key)
        if raw is None:
            return None
        return _f_to_c(raw)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_register(
            self._node, self._register, _c_to_f(value)
        )


class RocaInWashRawNumber(RocaInWashEntity, NumberEntity):
    """Raw value control — reads and writes integer values directly."""

    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key, name, node, register, data_key, min_val, max_val, step, icon):
        super().__init__(coordinator, key, name)
        self._node = node
        self._register = register
        self._data_key = data_key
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
        await self.coordinator.async_write_register(
            self._node, self._register, int(value)
        )
