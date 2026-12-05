"""Notify entity attached to a native AWTRIX NG device."""

from __future__ import annotations

from typing import Any

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_DEFAULT_ALERT_SETTINGS
from .entity import AwtrixEntity, async_setup_clock_entities
from .payload import apply_defaults, build_payload
from .transport import CMD_DISMISS, CMD_NOTIFY


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep one notify entity per native clock."""
    await async_setup_clock_entities(
        hass, entry, async_add_entities, Platform.NOTIFY, AwtrixNotifyEntity
    )


class AwtrixNotifyEntity(AwtrixEntity, NotifyEntity):
    """Notifications of one clock."""

    _attr_name = "Notifications"
    _attr_supported_features = NotifyEntityFeature.TITLE

    unique_id_suffix = "_notify"
    commands = (CMD_NOTIFY, CMD_DISMISS)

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
