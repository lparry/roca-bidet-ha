"""Switch platform (settings bits, and wash/dryer on while running)."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import RocaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [RocaSwitch(coordinator, d) for d in coordinator.profile.switches]
        + [RocaActivitySwitch(coordinator, d) for d in coordinator.profile.activity_switches]
    )


class RocaSwitch(RocaEntity, SwitchEntity):
    @property
    def is_on(self) -> bool | None:
        value = self.desc.field.get(self.coordinator.data or {})
        return None if value is None else bool(value)

    async def _set(self, on: bool) -> None:
        updates = [(self.desc.field, 1 if on else 0)]
        updates += [(f, 0) for f in self.desc.clear_on_write]
        await self.coordinator.async_write_fields(updates)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(False)


class RocaActivitySwitch(RocaEntity, SwitchEntity):
    """On while the function runs; turning on/off starts/stops it."""

    @property
    def is_on(self) -> bool | None:
        value = self.desc.state.get(self.coordinator.data or {})
        return None if value is None else bool(value)

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_action(self.desc.on_action)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_action(self.desc.off_action)
