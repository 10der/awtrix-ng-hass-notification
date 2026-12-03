"""Config and options flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.service_info.mqtt import MqttServiceInfo
from homeassistant.util.json import json_loads

from .const import CONF_DEFAULT_ALERT_SETTINGS, DEFAULT_ALERT_SETTINGS, DOMAIN


class AwtrixNotifyConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry for all clocks, nothing to ask."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AwtrixNotifyOptionsFlow:
        """Return the options flow."""
        return AwtrixNotifyOptionsFlow()

    async def async_step_mqtt(self, discovery_info: MqttServiceInfo) -> ConfigFlowResult:
        """Offer the integration when MQTT discovery announces an AWTRIX NG clock."""
        if not _is_awtrix(discovery_info.payload):
            return self.async_abort(reason="not_awtrix")
        # Several clocks announce themselves, one offer is enough.
        await self.async_set_unique_id(DOMAIN)
        self.context["title_placeholders"] = {"name": "AWTRIX NG Notify"}
        return await self.async_step_confirm()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual setup."""
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the setup."""
        if user_input is not None:
            return self.async_create_entry(title="AWTRIX NG Notify", data={})
        self._set_confirm_only()
        return self.async_show_form(step_id="confirm")


def _is_awtrix(payload: Any) -> bool:
    """Return if a device discovery document describes an AWTRIX NG clock."""
    try:
        device = json_loads(payload)["dev"]
        return device["mf"] == "Blueforcer" and device["mdl"] == "AWTRIX NG"
    except (ValueError, KeyError, TypeError):
        return False


class AwtrixNotifyOptionsFlow(OptionsFlowWithReload):
    """Default notification settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the settings used by notify.send_message."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if isinstance(user_input.get(CONF_DEFAULT_ALERT_SETTINGS, {}), dict):
                return self.async_create_entry(data=user_input)
            errors[CONF_DEFAULT_ALERT_SETTINGS] = "not_a_dict"

        current = self.config_entry.options.get(
            CONF_DEFAULT_ALERT_SETTINGS, DEFAULT_ALERT_SETTINGS
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_DEFAULT_ALERT_SETTINGS, default=current
                    ): selector.ObjectSelector()
                }
            ),
            errors=errors,
        )
