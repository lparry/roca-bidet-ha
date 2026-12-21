"""Select platform (seat warmer level)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RocaSelect(coordinator, d) for d in coordinator.profile.selects)


class RocaSelect(RocaEntity, SelectEntity):
    def __init__(self, coordinator, desc) -> None:
        super().__init__(coordinator, desc)
        self._attr_options = list(desc.options.values())

    @property
    def current_option(self) -> str | None:
        value = self.desc.field.get(self.coordinator.data or {})
        return None if value is None else self.desc.options.get(value)

    async def async_select_option(self, option: str) -> None:
        value = next(k for k, v in self.desc.options.items() if v == option)
        await self.coordinator.async_write_fields([(self.desc.field, value)])
