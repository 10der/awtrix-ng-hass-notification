"""Finding the clocks that the native MQTT discovery already added."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

PREFIX_SUFFIX = "_prefix"


@dataclass(frozen=True)
class NativeDevice:
    """A native AWTRIX NG device and its "MQTT prefix" sensor."""

    uid: str
    device_id: str
    prefix_entity_id: str


@callback
def async_find_native_devices(hass: HomeAssistant) -> dict[str, NativeDevice]:
    """Return the native clocks keyed by uid."""
    devices = dr.async_get(hass)
    found: dict[str, NativeDevice] = {}

    for entity in er.async_get(hass).entities.values():
        if (
            entity.platform != "mqtt"
            or entity.domain != "sensor"
            or not entity.unique_id.endswith(PREFIX_SUFFIX)
            or entity.device_id is None
        ):
            continue
        uid = entity.unique_id.removesuffix(PREFIX_SUFFIX)
        device = devices.async_get(entity.device_id)
        if (
            device is None
            or ("mqtt", uid) not in device.identifiers
            or device.manufacturer != "Blueforcer"
            or device.model != "AWTRIX NG"
        ):
            continue
        found[uid] = NativeDevice(uid, entity.device_id, entity.entity_id)

    return found
