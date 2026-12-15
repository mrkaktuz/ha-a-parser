"""Constants for the A-Parser integration."""

from typing import Final

DOMAIN: Final = "ha_a_parser"

CONF_URL: Final = "url"
CONF_PASSWORD: Final = "password"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_SCAN_INTERVAL: Final = 10
MIN_SCAN_INTERVAL: Final = 10

CHANNEL_VERSIONS_REFRESH_SECONDS: Final = 60
VERSIONS_URL: Final = "https://a-parser.com/members/versions"

API_TIMEOUT_DEFAULT: Final = 45
API_TIMEOUT_UPDATE: Final = 200

# Secondary data refreshed less often than the main poll.
PROXIES_REFRESH_SECONDS: Final = 60
SCHEDULER_REFRESH_SECONDS: Final = 60
COMPLETED_REFRESH_SECONDS: Final = 300

# Safety cap for tasks.list paging.
MAX_TASK_PAGES: Final = 20

TASK_COMMANDS: Final = ("start", "resume", "pause", "stop", "delete")
