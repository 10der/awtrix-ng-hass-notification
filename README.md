# AWTRIX NG Notify

Text and voice notifications for AWTRIX NG clocks. Adds a `notify` entity and a speaker (`media_player`) to each clock that the firmware's own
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

## Voice

The speaker plays what `tts.speak` or `media_player.play_media` gives it:

```yaml
action: tts.speak
target:
  entity_id: tts.google_translate_en_com
data:
  media_player_entity_id: media_player.awtrix_bedroom_tc002_speaker
  language: uk
  message: Перевірка голосових сповіщень
```

`language` is optional: pick one your TTS engine knows. Take the speaker entity id from your own list.

- Needs a clock that plays an MP3 from an address (TC002). Other clocks reject the command.
- MP3 only, up to 4 MB. The clock downloads the whole file, then plays it.
- The Home Assistant URL must be reachable by the clock; with https it must trust the certificate.
- The clock waits about 5 seconds for data. A slower TTS engine (long text, not cached) is not
  played; the action still succeeds and the reason is only a warning in the log.
- `playing` and `stop` cover every alert sound of the clock, notification sounds included.
- Volume is set with the clock's own volume entities.

## Limits

- A command over 8192 bytes (topic included) is refused.
- An offline clock is `unavailable`, and Home Assistant skips it without raising an error.
- The clock's answer has no request id: another sender publishing to the same clock at the same
  moment can be mistaken for it.
- An `icon` URL must be reachable by the clock. TC002 only.
