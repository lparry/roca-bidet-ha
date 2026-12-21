"""Data update coordinator for Roca smart toilets / shower seats."""

from __future__ import annotations

import logging
import time
from datetime import timedelta

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .ble_client import RocaBleClient, RocaCommandError
from .const import DOMAIN, POLL_INTERVAL, STATUS_POLL_INTERVAL
from .models import NODE_SYSTEM, NODE_WASH, Field, ModelProfile, pick_profile

_LOGGER = logging.getLogger(__name__)


def _ascii(words: list[int]) -> str:
    raw = b"".join(w.to_bytes(2, "big") for w in words).replace(b"\x00", b"")
    if not all(32 <= b < 127 for b in raw):
        return ""
    return raw.decode("ascii").strip()


class RocaCoordinator(DataUpdateCoordinator[dict[int, int]]):
    """Polls the device; data is {register: value} for the wash node."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, ble_device) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=STATUS_POLL_INTERVAL),
            config_entry=entry,
        )
        self.address: str = entry.data[CONF_ADDRESS]
        self.client = RocaBleClient(ble_device, on_disconnect=self._on_disconnect)
        self.client.set_status_callback(self._on_status)
        self.profile: ModelProfile | None = None
        self.firmware_version: str | None = None
        self.system_id: str | None = None
        self.reference: str | None = None
        self.serial: str | None = None
        self.bus_tree: list[dict] = []
        self._last_full_poll = 0.0

    # ── setup / identification ──────────────────────────────────────────────

    async def async_identify(self) -> None:
        """Connect once and work out which model this is."""
        await self._ensure_connected()
        self.firmware_version = await self.client.read_firmware_version()
        self.bus_tree = await self.client.read_bus_tree()
        try:
            self.system_id = _ascii(await self.client.read_registers(NODE_WASH, 0x016B, 1))
        except RocaCommandError as err:
            _LOGGER.debug("Could not read system id: %s", err)
        # Product reference / serial (ASCII). Read from the system node (0x00);
        # on the M4 the wash node returns the same reference.
        try:
            self.reference = _ascii(await self.client.read_registers(NODE_SYSTEM, 0x0123, 8)) or None
            self.serial = _ascii(await self.client.read_registers(NODE_SYSTEM, 0x0133, 5)) or None
        except RocaCommandError as err:
            _LOGGER.debug("Could not read product reference: %s", err)
        self.profile = pick_profile(self.system_id, self.reference)
        _LOGGER.info(
            "Roca device %s: system id %s, reference %s, FW %s -> %s profile",
            self.address, self.system_id, self.reference, self.firmware_version, self.profile.name,
        )

    async def _ensure_connected(self) -> None:
        if self.client.is_ready:
            return
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if ble_device is not None:
            self.client.set_ble_device(ble_device)
        await self.client.connect()

    @callback
    def _on_disconnect(self) -> None:
        _LOGGER.debug("Lost connection to %s; will reconnect on next poll", self.address)

    @callback
    def _on_status(self, node: str, values: dict[int, int]) -> None:
        """Pushed live status (0x0701-0x070A) after every command."""
        if node != f"{NODE_WASH:02X}" or self.data is None:
            return
        changed = {r: v for r, v in values.items() if self.data.get(r) != v}
        if not changed:
            return
        new = dict(self.data)
        new.update(values)
        # 0x0703 mirrors settings 0x021F
        if 0x0703 in values:
            new[0x021F] = values[0x0703]
        self.async_set_updated_data(new)

    # ── polling ─────────────────────────────────────────────────────────────

    async def _async_update_data(self) -> dict[int, int]:
        assert self.profile is not None
        try:
            await self._ensure_connected()
            full = (
                self.data is None
                or not self.profile.fast_poll
                or time.monotonic() - self._last_full_poll >= POLL_INTERVAL
            )
            data: dict[int, int] = {} if full else dict(self.data)
            for block in self.profile.poll if full else self.profile.fast_poll:
                data.update(await self.client.read_block(NODE_WASH, block.start, block.count))
            if full:
                self._last_full_poll = time.monotonic()
            else:
                # 0x0703 / 0x0704 mirror settings 0x021F / 0x0220 (checked on the seat)
                for mirror, reg in ((0x0703, 0x021F), (0x0704, 0x0220)):
                    if mirror in data and reg in data:
                        data[reg] = data[mirror]
        except (RocaCommandError, TimeoutError, OSError) as err:
            await self.client.disconnect()
            raise UpdateFailed(f"Error talking to {self.address}: {err}") from err
        except Exception as err:  # bleak raises assorted errors
            await self.client.disconnect()
            raise UpdateFailed(f"Error talking to {self.address}: {err}") from err
        return data

    # ── writes ──────────────────────────────────────────────────────────────

    async def async_write_fields(self, updates: list[tuple[Field, int]]) -> None:
        """Read-modify-write the block(s) holding these fields."""
        assert self.profile is not None
        try:
            await self._ensure_connected()
            blocks = {}
            for fld, _ in updates:
                block = self.profile.block_for(fld.register)
                blocks[(block.start, block.count)] = block
            new_data = dict(self.data or {})
            for block in blocks.values():
                current = await self.client.read_block(NODE_WASH, block.start, block.count)
                for fld, value in updates:
                    if block.contains(fld.register):
                        current[fld.register] = fld.put(current[fld.register], value)
                words = [current[block.start + i] for i in range(block.count)]
                await self.client.write_registers(NODE_WASH, block.start, words)
                new_data.update(current)
                mb = self.profile.mirror_block
                if mb is not None and mb.contains(block.start):
                    await self.client.write_registers(
                        NODE_WASH, block.start + self.profile.mirror_offset, words
                    )
        except (RocaCommandError, TimeoutError, OSError) as err:
            raise HomeAssistantError(f"Roca write failed: {err}") from err
        self.async_set_updated_data(new_data)
        await self.async_request_refresh()

    async def async_action(self, action_key: str) -> None:
        try:
            await self._ensure_connected()
            await self.client.execute_action(NODE_WASH, action_key)
        except (RocaCommandError, TimeoutError, OSError) as err:
            raise HomeAssistantError(f"Roca action {action_key} failed: {err}") from err
        await self.async_request_refresh()

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        await self.client.disconnect()
