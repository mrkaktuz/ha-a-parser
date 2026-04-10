"""Shared cache for stable/beta/alpha versions from a-parser.com."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.util.dt as dt_util

from .const import CHANNEL_VERSIONS_REFRESH_SECONDS, DOMAIN, VERSIONS_URL

_LOGGER = logging.getLogger(__name__)

_KEY_DATA = "channel_versions_map"
_KEY_TS = "channel_versions_ts"
_KEY_LOCK = "channel_versions_lock"


async def async_get_channel_versions(hass: HomeAssistant) -> dict[str, str | None]:
    """Return stable/beta/alpha; refresh at most once per 60s globally."""
    root: dict[str, Any] = hass.data.setdefault(DOMAIN, {})
    lock: asyncio.Lock = root.setdefault(_KEY_LOCK, asyncio.Lock())

    async with lock:
        now = dt_util.utcnow()
        ts = root.get(_KEY_TS)
        cached = root.get(_KEY_DATA)
        if (
            isinstance(cached, dict)
            and isinstance(ts, datetime)
            and (now - ts) < timedelta(seconds=CHANNEL_VERSIONS_REFRESH_SECONDS)
        ):
            return dict(cached)

        session = async_get_clientsession(hass)
        timeout = aiohttp.ClientTimeout(total=30)
        merged: dict[str, str | None] = (
            dict(cached) if isinstance(cached, dict) else {}
        )
        try:
            async with session.get(VERSIONS_URL, timeout=timeout) as resp:
                resp.raise_for_status()
                body = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            _LOGGER.debug("Channel versions fetch failed: %s", err)
            return {k: merged.get(k) for k in ("stable", "beta", "alpha")}

        if not isinstance(body, dict):
            return merged

        merged = {
            "stable": body.get("lastVersion"),
            "beta": body.get("lastBetaVersion"),
            "alpha": body.get("lastAlphaVersion"),
        }
        root[_KEY_DATA] = merged
        root[_KEY_TS] = now
        return dict(merged)
