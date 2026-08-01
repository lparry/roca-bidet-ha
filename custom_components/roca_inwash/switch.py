"""Switch platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

# Bit-flag switches in oscillating register 0x056D
OSCILLATING_SWITCHES: list[tuple[str, str, str, int, str | None]] = [
    # (key, name, data_key, bit_position, icon)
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
        RocaOscillatingSwitch(coordinator, key, name, data_key, bit_pos, icon)
        for key, name, data_key, bit_pos, icon in OSCILLATING_SWITCHES
    )


class RocaOscillatingSwitch(RocaInWashEntity, SwitchEntity):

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
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._data_key)

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_oscillating_flag(self._bit_pos, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_oscillating_flag(self._bit_pos, False)
