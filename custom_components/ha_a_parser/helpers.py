"""Shared helpers for A-Parser entities."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN


def a_parser_device_info(
    entry: ConfigEntry, server_version: str | None
) -> DeviceInfo:
    """DeviceInfo for one A-Parser server."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="kaktuz",
        model="A-Parser",
        sw_version=server_version,
    )
