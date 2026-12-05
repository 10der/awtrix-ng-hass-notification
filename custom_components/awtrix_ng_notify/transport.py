"""Request/response with one clock over MQTT."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components import mqtt
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.json import json_dumps
from homeassistant.util.json import json_loads

from .const import MAX_COMMAND_BYTES, MQTT_OVERHEAD_BYTES, RESULT_TIMEOUT

CMD_NOTIFY = "cmd/notify"
CMD_DISMISS = "cmd/notify/dismiss"
CMD_AUDIO_PLAY = "cmd/audio/play"
CMD_AUDIO_STOP = "cmd/audio/stop"


class AwtrixCommander:
    """Publish a command and wait for the clock's answer on <topic>/result."""

    def __init__(self, hass: HomeAssistant, commands: tuple[str, ...]) -> None:
        """Initialize."""
        self._hass = hass
        self._commands = commands
        self._prefix: str | None = None
        self._prefix_lock = asyncio.Lock()
        # The answer has no correlation id, so only one command may be in flight.
        self._command_lock = asyncio.Lock()
        self._unsubscribers: list[CALLBACK_TYPE] = []
        self._ready: dict[str, asyncio.Event] = {}
        self._pending: tuple[str, asyncio.Future[str]] | None = None

    async def async_set_prefix(self, prefix: str) -> None:
        """Subscribe to the result topics of this MQTT prefix."""
        async with self._prefix_lock:
            if prefix == self._prefix:
                return
            self.async_unsubscribe()
            for command in self._commands:
                topic = f"{prefix}/{command}/result"
                ready = asyncio.Event()
                self._unsubscribers.append(
                    await mqtt.async_subscribe(self._hass, topic, self._async_on_result)
                )
                self._unsubscribers.append(
                    mqtt.async_on_subscribe_done(self._hass, topic, 0, ready.set)
                )
                self._ready[topic] = ready
            self._prefix = prefix

    @callback
    def async_unsubscribe(self) -> None:
        """Drop the subscriptions."""
        while self._unsubscribers:
            self._unsubscribers.pop()()
        self._ready = {}
        self._prefix = None

    async def async_notify(self, payload: dict[str, Any]) -> None:
        """Show a notification."""
        await self._async_command(CMD_NOTIFY, json_dumps(payload))

    async def async_dismiss(self) -> None:
        """Dismiss the active notification."""
        await self._async_command(CMD_DISMISS, "")

    async def async_play(self, url: str) -> None:
        """Play an MP3 from the address."""
        await self._async_command(CMD_AUDIO_PLAY, json_dumps({"file": url}))

    async def async_stop_alert(self) -> None:
        """Stop the alert sound."""
        await self._async_command(CMD_AUDIO_STOP, json_dumps({"group": "alert"}))

    async def _async_command(self, command: str, payload: str) -> None:
        async with self._command_lock:
            if self._prefix is None:
                raise HomeAssistantError("The MQTT prefix of the clock is not known")
            topic = f"{self._prefix}/{command}"
            size = len(topic.encode()) + len(payload.encode()) + MQTT_OVERHEAD_BYTES
            if size > MAX_COMMAND_BYTES:
                raise HomeAssistantError(
                    f"Command is {size} bytes, the clock accepts {MAX_COMMAND_BYTES}"
                )

            result_topic = f"{topic}/result"
            ready = self._ready[result_topic]
            reply: asyncio.Future[str] = self._hass.loop.create_future()
            try:
                async with asyncio.timeout(RESULT_TIMEOUT):
                    # Publishing before the subscription exists would lose the answer.
                    await ready.wait()
                    self._pending = (result_topic, reply)
                    await mqtt.async_publish(self._hass, topic, payload)
                    answer = await reply
            except TimeoutError as err:
                raise HomeAssistantError(f"No answer from the clock on {topic}") from err
            finally:
                self._pending = None

        _check_answer(answer)

    @callback
    def _async_on_result(self, message: mqtt.ReceiveMessage) -> None:
        if self._pending is None:
            return
        topic, reply = self._pending
        if message.topic == topic and not reply.done():
            reply.set_result(str(message.payload))


def _check_answer(answer: str) -> None:
    """Raise unless the clock answered {"ok": true}."""
    try:
        result = json_loads(answer)
    except ValueError as err:
        raise HomeAssistantError(f"Invalid answer from the clock: {answer}") from err
    if not isinstance(result, dict):
        raise HomeAssistantError(f"Invalid answer from the clock: {answer}")
    if result.get("ok") is True:
        return

    error = result.get("error")
    error = error if isinstance(error, dict) else {}
    text = f"The clock rejected the command: {error.get('message') or answer}"
    if field := error.get("field"):
        text += f" (field: {field})"
    raise HomeAssistantError(text)
