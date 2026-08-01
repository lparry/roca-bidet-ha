"""Button platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NODE_WASH
from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

# Only actions on node 0x0A (wash module) — flush node (0x18) doesn't exist
# on this device model.
BUTTONS: list[tuple[str, str, str, str, str | None]] = [
    ("rear_wash", "Rear Wash", NODE_WASH, "0001", "mdi:water"),
    ("front_wash", "Front Wash", NODE_WASH, "0002", "mdi:water-outline"),
    ("stop_wash", "Stop Wash", NODE_WASH, "0000", "mdi:stop-circle"),
    ("dry", "Air Dry", NODE_WASH, "0003", "mdi:fan"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: RocaInWashCoordinator = entry.runtime_data
    async_add_entities(
        RocaInWashButton(coordinator, key, name, node, action_key, icon)
        for key, name, node, action_key, icon in BUTTONS
    )


class RocaInWashButton(RocaInWashEntity, ButtonEntity):

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
        node: str,
        action_key: str,
        icon: str | None,
    ) -> None:
        super().__init__(coordinator, key, name)
        self._node = node
        self._action_key = action_key
        if icon:
            self._attr_icon = icon

    async def async_press(self) -> None:
        await self.coordinator.async_execute_action(self._node, self._action_key)
