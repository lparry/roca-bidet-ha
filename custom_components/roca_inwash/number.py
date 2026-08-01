"""Number platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NODE_WASH
from .coordinator import RocaInWashCoordinator, _f_to_c
from .entity import RocaInWashEntity

# Only registers on node 0x0A that are confirmed present.
# WARNING: writing to unknown registers may cause unexpected behavior.
# Temperature values written as Fahrenheit (device native unit).
NUMBERS: list[tuple[str, str, str, str, str, float, float, float, str | None]] = [
    # (key, name, node, register, raw_data_key, min_celsius, max_celsius, step, icon)
    ("set_water_temperature", "Water Temperature Setpoint", NODE_WASH, "0010", "raw_water_temperature", 30.0, 42.0, 0.5, "mdi:thermometer-water"),
    ("set_air_temperature", "Air Temperature Setpoint", NODE_WASH, "0011", "raw_air_temperature", 20.0, 65.0, 0.5, "mdi:thermometer"),
]


def _c_to_f(celsius: float) -> int:
    return round(celsius * 9 / 5 + 32)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashNumber(coordinator, key, name, node, register, raw_key, mn, mx, step, icon)
        for key, name, node, register, raw_key, mn, mx, step, icon in NUMBERS
    )


class RocaInWashNumber(RocaInWashEntity, NumberEntity):

    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        node: str,
        register: str,
        raw_data_key: str,
        min_value: float,
        max_value: float,
        step: float,
        icon: str | None,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._node = node
        self._register = register
        self._raw_data_key = raw_data_key
        self._attr_native_min_value = min_value
        self._attr_native_max_value = max_value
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
