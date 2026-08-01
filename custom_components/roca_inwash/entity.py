"""Base entity for Roca InWash."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RocaInWashCoordinator


class RocaInWashEntity(CoordinatorEntity[RocaInWashCoordinator]):
    """Base entity for Roca InWash devices."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: RocaInWashCoordinator,
        key: str,
        name: str,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_name = name

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name="Roca InWash",
            manufacturer="Roca",
            model="InWash Smart Toilet",
            sw_version=self.coordinator.firmware_version,
        )
