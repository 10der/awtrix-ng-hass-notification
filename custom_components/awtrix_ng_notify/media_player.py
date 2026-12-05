"""Speaker entity: voice notifications on a native AWTRIX NG device."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import media_source, mqtt
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    async_process_play_media_url,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.json import json_loads

from .entity import AwtrixEntity, async_setup_clock_entities
from .transport import CMD_AUDIO_PLAY, CMD_AUDIO_STOP

_LOGGER = logging.getLogger(__name__)

STATE_TOPIC = "state/audio"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep one speaker per native clock."""
    await async_setup_clock_entities(
        hass, entry, async_add_entities, Platform.MEDIA_PLAYER, AwtrixSpeakerEntity
    )


class AwtrixSpeakerEntity(AwtrixEntity, MediaPlayerEntity):
    """The alert sound of one clock."""

    _attr_name = "Speaker"
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY_MEDIA | MediaPlayerEntityFeature.STOP
    )
    _attr_state = MediaPlayerState.IDLE

    unique_id_suffix = "_speaker"
    commands = (CMD_AUDIO_PLAY, CMD_AUDIO_STOP)

    _state_prefix: str | None = None
    _state_unsubscribe: CALLBACK_TYPE | None = None
    # None until the first message: the retained error is old news.
    _last_error: str | None = None

    async def async_added_to_hass(self) -> None:
        """Drop the state subscription together with the entity."""
        self.async_on_remove(self._async_unsubscribe_state)
        await super().async_added_to_hass()

    async def _async_prefix_ready(self, prefix: str) -> None:
        """Follow the audio state under this prefix."""
        if prefix == self._state_prefix:
            return
        self._async_unsubscribe_state()
        self._state_unsubscribe = await mqtt.async_subscribe(
            self.hass, f"{prefix}/{STATE_TOPIC}", self._async_audio_state
        )
        self._state_prefix = prefix

    @callback
    def _async_unsubscribe_state(self) -> None:
        """Unsubscribe once: HA raises on a second call."""
        if self._state_unsubscribe is not None:
            self._state_unsubscribe()
        self._state_unsubscribe = None
        self._state_prefix = None
        self._last_error = None

    @callback
    def _async_audio_state(self, message: mqtt.ReceiveMessage) -> None:
        try:
            audio = json_loads(message.payload)
        except ValueError:
            return
        alert = audio.get("alert") if isinstance(audio, dict) else None
        if not isinstance(alert, dict):
            return

        error = str(alert.get("error") or "")
        if error and self._last_error is not None and error != self._last_error:
            _LOGGER.warning("%s could not play the sound: %s", self.entity_id, error)
        self._last_error = error

        self._attr_state = (
            MediaPlayerState.PLAYING
            if alert.get("playing") is True
            else MediaPlayerState.IDLE
        )
        self.async_write_ha_state()

    async def async_play_media(
        self, media_type: MediaType | str, media_id: str, **kwargs: Any
    ) -> None:
        """Let the clock download and play an MP3."""
        if media_source.is_media_source_id(media_id):
            media = await media_source.async_resolve_media(
                self.hass, media_id, self.entity_id
            )
            media_id = media.url
        url = async_process_play_media_url(self.hass, media_id)
        if not url.startswith(("http://", "https://")):
            raise HomeAssistantError(f"The clock can only play an http(s) URL: {url}")
        await self._commander.async_play(url)

    async def async_media_stop(self) -> None:
        """Stop the alert sound."""
        await self._commander.async_stop_alert()
