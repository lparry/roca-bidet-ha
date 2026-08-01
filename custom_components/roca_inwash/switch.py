"""Switch platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

# No switches defined — nodes 0x17 (light) and 0x16 (deodorizer) do not exist
# on this device model. If future models have these components, add entries
# dynamically based on bus_tree discovery.
SWITCHES: list[tuple[str, str, str, str, str | None]] = []


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashSwitch(coordinator, key, name, node, register, icon)
        for key, name, node, register, icon in SWITCHES
    )


class RocaInWashSwitch(RocaInWashEntity, SwitchEntity):

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        node: str,
        register: str,
        icon: str | None,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._node = node
        self._register = register
        if icon:
            self._attr_icon = icon

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        val = self.coordinator.data.get(self._key)
        return bool(val) if val is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_write_register(self._node, self._register, 1)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write_register(self._node, self._register, 0)
