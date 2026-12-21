"""Base entity for Roca devices."""

from __future__ import annotations

from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RocaCoordinator


class RocaEntity(CoordinatorEntity[RocaCoordinator]):
    """Base entity: one device per config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: RocaCoordinator, desc) -> None:
        super().__init__(coordinator)
        self.desc = desc
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{desc.key}"
        self._attr_name = desc.name
        if getattr(desc, "icon", None):
            self._attr_icon = desc.icon
        if hasattr(desc, "control") and not desc.control:
            self._attr_entity_category = EntityCategory.CONFIG
        if getattr(desc, "diagnostic", False):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        c = self.coordinator
        return DeviceInfo(
            identifiers={(DOMAIN, c.config_entry.entry_id)},
            connections={(CONNECTION_BLUETOOTH, c.address)},
            name=f"Roca {c.profile.name}",
            manufacturer="Roca",
            model=c.profile.name,
            model_id=c.reference or None,
            serial_number=c.serial or None,
            sw_version=c.firmware_version,
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data is not None
