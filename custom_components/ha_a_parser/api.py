"""HTTP API client for A-Parser."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import API_TIMEOUT_DEFAULT

_LOGGER = logging.getLogger(__name__)


class AParserApiError(Exception):
    """API returned success != 1 or invalid payload."""


class AParserAuthError(AParserApiError):
    """Authentication or permission failure."""


def normalize_api_url(url: str) -> str:
    """Strip whitespace and ensure path ends with /API."""
    base = url.strip().rstrip("/")
    if base.lower().endswith("/api"):
        return base
    return f"{base}/API"


class AParserApi:
    """Low-level JSON API."""

    def __init__(self, api_url: str, password: str) -> None:
        self._api_url = api_url
        self._password = password

    async def async_request(
        self,
        hass: HomeAssistant,
        action: str,
        data: dict[str, Any] | None = None,
        *,
        timeout_seconds: float = API_TIMEOUT_DEFAULT,
    ) -> Any:
        """POST to A-Parser API; return parsed `data` field on success."""
        session = async_get_clientsession(hass)
        payload: dict[str, Any] = {
            "password": self._password,
            "action": action,
        }
        if data is not None:
            payload["data"] = data

        timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        try:
            async with session.post(
                self._api_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=timeout,
            ) as resp:
                if resp.status in (401, 403):
                    raise AParserAuthError(f"HTTP {resp.status}")
                try:
                    body = await resp.json(content_type=None)
                except aiohttp.ContentTypeError:
                    text = await resp.text()
                    _LOGGER.debug("Non-JSON response: %s", text[:500])
                    raise AParserApiError("Invalid response") from None
        except aiohttp.ClientError as err:
            raise AParserApiError(str(err)) from err

        if not isinstance(body, dict):
            raise AParserApiError("Unexpected response shape")

        if body.get("success") != 1:
            msg = str(body.get("data") or body.get("error") or body)
            lower = msg.lower()
            if "password" in lower or "auth" in lower or "denied" in lower:
                raise AParserAuthError(msg)
            raise AParserApiError(msg)

        return body.get("data")

    async def async_ping(self, hass: HomeAssistant) -> bool:
        """Return True if server responds with pong."""
        try:
            data = await self.async_request(hass, "ping")
        except AParserApiError:
            return False
        return data == "pong"
