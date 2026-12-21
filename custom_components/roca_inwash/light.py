"""Light platform (night light)."""

from __future__ import annotations

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(RocaLight(coordinator, d) for d in coordinator.profile.lights)


class RocaLight(RocaEntity, LightEntity):
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    @property
    def is_on(self) -> bool | None:
        value = self.desc.field.get(self.coordinator.data or {})
        return None if value is None else bool(value)

    async def _set(self, on: bool) -> None:
        updates = [(self.desc.field, 1 if on else 0)]
        if on:
            data = self.coordinator.data or {}
            updates += [(f, v) for f, v in self.desc.on_extra if f.get(data) != v]
        await self.coordinator.async_write_fields(updates)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(False)
