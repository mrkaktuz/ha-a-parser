"""Diagnostics for A-Parser (password redacted)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_PASSWORD, CONF_URL, DOMAIN

INFO_KEYS = (
    "version",
    "engine",
    "canEditJS",
    "parsersCount",
    "activeThreads",
    "activeProxyCheckerThreads",
    "workingTasks",
    "tasksInQueue",
    "statusBar",
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return coordinator data for troubleshooting."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    data = dict(coordinator.data or {})
    info = data.get("info")
    if isinstance(info, dict):
        # Whitelist: unknown server.info fields may hold owner/license data.
        data["info"] = {k: info[k] for k in INFO_KEYS if k in info}
    return {
        "entry": async_redact_data(dict(entry.data), {CONF_PASSWORD, CONF_URL}),
        "options": dict(entry.options),
        "data": data,
    }
