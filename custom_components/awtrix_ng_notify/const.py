"""Constants for AWTRIX NG Notify."""

from typing import Final

DOMAIN: Final = "awtrix_ng_notify"

CONF_DEFAULT_ALERT_SETTINGS: Final = "default_alert_settings"
DEFAULT_ALERT_SETTINGS: Final = {"sound": "18", "textColor": "#FF0000", "repeat": 2}

SERVICE_NOTIFY: Final = "notify"

RESULT_TIMEOUT: Final = 5.0
# The firmware silently drops bigger commands (topic and MQTT headers included).
MAX_COMMAND_BYTES: Final = 8192
MQTT_OVERHEAD_BYTES: Final = 8
