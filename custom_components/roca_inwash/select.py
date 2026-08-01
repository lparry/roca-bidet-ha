"""Select platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

OSCILLATING_SELECTS: list[tuple[str, str, str, int, str | None]] = [
    ("rear_oscillating", "Rear Oscillating", "rear_oscillating", 13, "mdi:sine-wave"),
    ("front_oscillating", "Front Oscillating", "front_oscillating", 12, "mdi:sine-wave"),
    ("rear_pulsating", "Rear Pulsating", "rear_pulsating", 9, "mdi:pulse"),
    ("front_pulsating", "Front Pulsating", "front_pulsating", 8, "mdi:pulse"),
    ("dryer_oscillating", "Dryer Oscillating", "dryer_oscillating", 14, "mdi:fan"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaOscillatingSelect(coordinator, key, name, data_key, bit_pos, icon)
        for key, name, data_key, bit_pos, icon in OSCILLATING_SELECTS
    )


class RocaOscillatingSelect(RocaInWashEntity, SelectEntity):

    _attr_options = ["On", "Off"]

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        data_key: str,
        bit_pos: int,
        icon: str | None,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._data_key = data_key
        self._bit_pos = bit_pos
        if icon:
            self._attr_icon = icon

    @property
    def current_option(self) -> str | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get(self._data_key)
        if val is None:
            return None
        return "On" if val else "Off"

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_oscillating_flag(
            self._bit_pos, option == "On"
        )
