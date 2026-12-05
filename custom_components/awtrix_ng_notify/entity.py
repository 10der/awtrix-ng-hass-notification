"""What every entity of one clock shares."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .discovery import NativeDevice, async_find_native_devices
from .transport import AwtrixCommander

_LOGGER = logging.getLogger(__name__)


class AwtrixEntity(Entity):
    """An entity attached to a native AWTRIX NG device."""

    _attr_has_entity_name = True

    unique_id_suffix: str
    # The commands this entity sends, each answered on <topic>/result.
    commands: tuple[str, ...]

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, native: NativeDevice
    ) -> None:
        """Attach to the native device without owning it."""
        self.native = native
        self._entry = entry
        self._commander = AwtrixCommander(hass, self.commands)
        self._attr_unique_id = f"{native.uid}{self.unique_id_suffix}"
        self._attr_available = False
        self.device_entry = dr.async_get(hass).async_get(native.device_id)

    async def async_added_to_hass(self) -> None:
        """Follow the native prefix sensor."""
        await super().async_added_to_hass()
        self.async_on_remove(self._commander.async_unsubscribe)
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self.native.prefix_entity_id], self._async_prefix_changed
            )
        )
        await self._async_update_prefix()

    async def _async_prefix_changed(self, event: Event) -> None:
        await self._async_update_prefix()
        self.async_write_ha_state()

    async def _async_update_prefix(self) -> None:
        """Take the MQTT prefix and the availability from the native sensor."""
        state = self.hass.states.get(self.native.prefix_entity_id)
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            self._attr_available = False
            return
        try:
            await self._commander.async_set_prefix(state.state)
            await self._async_prefix_ready(state.state)
        except HomeAssistantError as err:
            _LOGGER.error("Cannot subscribe to %s: %s", state.state, err)
            self._attr_available = False
            return
        self._attr_available = True

    async def _async_prefix_ready(self, prefix: str) -> None:
        """Subscribe to whatever else the entity needs under this prefix."""


async def async_setup_clock_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    domain: str,
    entity_class: type[AwtrixEntity],
) -> None:
    """Keep one entity of this class per native clock."""
    entities: dict[str, AwtrixEntity] = {}
    lock = asyncio.Lock()
    suffix = entity_class.unique_id_suffix

    async def async_sync() -> None:
        async with lock:
            found = async_find_native_devices(hass)

            for uid, entity in list(entities.items()):
                native = found.get(uid)
                if native == entity.native:
                    continue
                # A disabled entity was never added and cannot be removed.
                if native is not None and entity.hass is not None:
                    await entity.async_remove()
                del entities[uid]

            registry = er.async_get(hass)
            for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
                # The config entry also holds the entities of the other platforms.
                if (
                    registered.domain == domain
                    and registered.unique_id.endswith(suffix)
                    and registered.unique_id.removesuffix(suffix) not in found
                ):
                    registry.async_remove(registered.entity_id)

            new = {
                uid: entity_class(hass, entry, native)
                for uid, native in found.items()
                if uid not in entities
            }
            entities.update(new)
            async_add_entities(new.values())

    @callback
    def async_registry_updated(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        if event.data["entity_id"].startswith("sensor."):
            # Not eager: HA must first finish updating our entry after a device removal.
            entry.async_create_task(hass, async_sync(), eager_start=False)

    entry.async_on_unload(
        hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, async_registry_updated)
    )
    await async_sync()
