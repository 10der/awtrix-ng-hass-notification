# AWTRIX NG Notify

Notifications for AWTRIX NG clocks. Adds a `notify` entity to each clock that the firmware's own
MQTT discovery has already added to Home Assistant. No IP, no password, no polling.

## Requirements

- Home Assistant 2026.12 with the MQTT integration.
- `haDiscovery` enabled on the clock (Web UI: System, MQTT).

## Install

1. In HACS (Marketplace), add `https://github.com/10der/awtrix-ng-hass-notification` as a custom
   repository of type Integration, and download it.
2. Restart Home Assistant.
3. Add "AWTRIX NG Notify" (it also shows up under Discovered).

## Use

```yaml
action: notify.send_message
target:
  entity_id: notify.awtrix_hall_notifications
data:
  message: Doorbell
```

```yaml
action: awtrix_ng_notify.notify
target:
  entity_id: notify.awtrix_hall_notifications
data:
  message: Doorbell
  data:
    icon: "87"
    textColor: "#00AAFF"
```

An empty `message` dismisses the active notification. The native clock device can be targeted too.

The default settings (integration options) apply to `notify.send_message` only. A `layout` in them
may use `{{ message }}` and `{{ title }}`. See [EXAMPLES.md](EXAMPLES.md).

## Limits

- A command over 8192 bytes (topic included) is refused.
- An offline clock is `unavailable`, and Home Assistant skips it without raising an error.
- The clock's answer has no request id: another sender publishing to the same clock at the same
  moment can be mistaken for it.
- An `icon` URL must be reachable by the clock. TC002 only.
