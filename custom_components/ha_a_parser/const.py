"""Constants for the A-Parser integration."""

from typing import Final

DOMAIN: Final = "ha_a_parser"

CONF_URL: Final = "url"
CONF_PASSWORD: Final = "password"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_SCAN_INTERVAL: Final = 10
MIN_SCAN_INTERVAL: Final = 1

CHANNEL_VERSIONS_REFRESH_SECONDS: Final = 60
VERSIONS_URL: Final = "https://a-parser.com/members/versions"

API_TIMEOUT_DEFAULT: Final = 45
API_TIMEOUT_UPDATE: Final = 200
