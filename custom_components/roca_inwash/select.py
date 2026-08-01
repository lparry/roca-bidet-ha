"""Select platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NODE_WASH
from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

WASH_TYPES = {
    0: "Off",
    1: "Rear Wash",
    2: "Front Wash",
    3: "Oscillating",
    4: "Pulsating",
}

SELECTS: list[tuple[str, str, str, str, dict[int, str], str | None]] = [
    ("rear_wash_type", "Rear Wash Type", NODE_WASH, "0017", WASH_TYPES, "mdi:water-sync"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashSelect(coordinator, key, name, node, register, options, icon)
        for key, name, node, register, options, icon in SELECTS
    )


class RocaInWashSelect(RocaInWashEntity, SelectEntity):
    """Select entity for enum-type Roca InWash parameters."""

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        node: str,
        register: str,
        options_map: dict[int, str],
        icon: str | None,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._node = node
        self._register = register
        self._options_map = options_map
        self._reverse_map = {v: k for k, v in options_map.items()}
        self._attr_options = list(options_map.values())
        if icon:
            self._attr_icon = icon

    @property
    def current_option(self) -> str | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get(self._key)
        if val is None:
            return None
        return self._options_map.get(val, f"Unknown ({val})")

    async def async_select_option(self, option: str) -> None:
        value = self._reverse_map.get(option)
        if value is not None:
            await self.coordinator.async_write_register(
                self._node, self._register, value
            )
