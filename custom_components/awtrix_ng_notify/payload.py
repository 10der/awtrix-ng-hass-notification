"""Building the AWTRIX notification payload."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, template


def build_payload(message: str, data: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return the payload for a non-empty message."""
    payload = dict(data or {})
    payload.pop("device_id", None)

    # The firmware rejects top-level text next to a layout, which carries its own.
    if "layout" not in payload:
        payload["text"] = message

    # The firmware needs strings; templates may render numbers.
    if payload.get("icon") is not None:
        payload["icon"] = str(payload["icon"])
    text = payload.get("text")
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        payload["text"] = str(text)

    return payload


def apply_defaults(
    defaults: Mapping[str, Any], message: str, title: str | None
) -> dict[str, Any]:
    """Return the default settings, with {{ message }} / {{ title }} in the layout."""
    data = dict(defaults)
    if message and "layout" in data:
        try:
            layout = cv.template_complex(data["layout"])
        except vol.Invalid as err:
            raise HomeAssistantError(str(err)) from err
        data["layout"] = template.render_complex(
            layout,
            {"message": message, "title": title or ""},
            parse_result=False,
        )
    return data
