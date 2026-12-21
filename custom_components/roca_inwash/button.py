"""Button platform (wash, dry, stop, cleaning actions)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RocaButton(coordinator, d) for d in coordinator.profile.buttons)


class RocaButton(RocaEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.coordinator.async_action(self.desc.action)
