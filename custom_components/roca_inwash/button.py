"""Button platform for Roca InWash."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NODE_WASH
from .coordinator import RocaInWashCoordinator
from .entity import RocaInWashEntity

# Action codes extracted from Roca Connect APK (node 0x0A)
# Full command = 0400 + 0A + action_code + zero padding to 13 bytes
BUTTONS: list[tuple[str, str, str, str, str | None]] = [
    # (key, name, node, action_code, icon)
    ("rear_wash", "Rear Wash", NODE_WASH, "0400", "mdi:water"),
    ("front_wash", "Front Wash", NODE_WASH, "0500", "mdi:water-outline"),
    ("stop", "Stop All", NODE_WASH, "0003", "mdi:stop-circle"),
    ("dry", "Air Dry", NODE_WASH, "0600", "mdi:fan"),
    ("nozzle_manual_clean", "Nozzle Manual Clean", NODE_WASH, "040C", "mdi:spray"),
    ("nozzle_auto_clean", "Nozzle Auto Clean", NODE_WASH, "040D", "mdi:auto-fix"),
    ("cleaning_mode", "Cleaning Mode", NODE_WASH, "000C", "mdi:broom"),
    ("descaling", "Descaling", NODE_WASH, "000D", "mdi:water-remove"),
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
