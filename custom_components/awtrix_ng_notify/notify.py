"""Notify entity attached to a native AWTRIX NG device."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_DEFAULT_ALERT_SETTINGS
from .discovery import NativeDevice, async_find_native_devices
from .payload import apply_defaults, build_payload
from .transport import AwtrixCommander

_LOGGER = logging.getLogger(__name__)

UNIQUE_ID_SUFFIX = "_notify"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep one notify entity per native clock."""
    entities: dict[str, AwtrixNotifyEntity] = {}
    lock = asyncio.Lock()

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
                if registered.unique_id.removesuffix(UNIQUE_ID_SUFFIX) not in found:
                    registry.async_remove(registered.entity_id)

            new = {
                uid: AwtrixNotifyEntity(hass, entry, native)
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


class AwtrixNotifyEntity(NotifyEntity):
    """Notifications of one clock."""

    _attr_has_entity_name = True
    _attr_name = "Notifications"
    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, native: NativeDevice
    ) -> None:
        """Attach to the native device without owning it."""
        self.native = native
        self._entry = entry
        self._commander = AwtrixCommander(hass)
        self._attr_unique_id = f"{native.uid}{UNIQUE_ID_SUFFIX}"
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
        except HomeAssistantError as err:
            _LOGGER.error("Cannot subscribe to %s: %s", state.state, err)
            self._attr_available = False
            return
        self._attr_available = True

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Handle notify.send_message: the default settings apply."""
        defaults = self._entry.options.get(CONF_DEFAULT_ALERT_SETTINGS, {})
        await self._async_send(message, apply_defaults(defaults, message, title))

    async def async_publish_message(
        self,
        message: str,
        title: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Handle awtrix_ng_notify.notify: only the given data is sent."""
        await self._async_send(message, data)
        self._async_record_notification()

    async def _async_send(self, message: str, data: dict[str, Any] | None) -> None:
        if not message:
            await self._commander.async_dismiss()
            return
        await self._commander.async_notify(build_payload(message, data))
