"""HTTP client for the A-Parser API v2 (POST /API/v2, Bearer auth)."""

from __future__ import annotations

import json
import logging
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import API_TIMEOUT_DEFAULT

_LOGGER = logging.getLogger(__name__)


class AParserApiError(Exception):
    """API returned an error or an invalid payload."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class AParserAuthError(AParserApiError):
    """Wrong or missing password."""


class AParserLicenseError(AParserApiError):
    """API v2 needs an A-Parser Enterprise license."""


def normalize_base_url(url: str) -> str:
    """Server root without a trailing /API or /API/v2."""
    base = url.strip().rstrip("/")
    low = base.lower()
    if low.endswith("/api/v2"):
        base = base[:-7]
    elif low.endswith("/api"):
        base = base[:-4]
    return base.rstrip("/")


def normalize_api_url(url: str) -> str:
    """Server root + /API; basis of the config entry unique_id (kept since 0.1)."""
    return f"{normalize_base_url(url)}/API"


class AParserApi:
    """Low-level JSON API v2."""

    def __init__(self, url: str, password: str) -> None:
        self._url = f"{normalize_base_url(url)}/API/v2"
        self._password = password

    async def async_request(
        self,
        hass: HomeAssistant,
        action: str,
        data: dict[str, Any] | None = None,
        *,
        timeout_seconds: float = API_TIMEOUT_DEFAULT,
    ) -> Any:
        """Call `action`; return the response `data` or raise."""
        payload: dict[str, Any] = {"action": action}
        if data is not None:
            payload["data"] = data
        headers = {"Content-Type": "application/json"}
        if self._password:
            headers["Authorization"] = f"Bearer {self._password}"

        session = async_get_clientsession(hass)
        try:
            async with session.post(
                self._url,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
                allow_redirects=False,  # never resend the password elsewhere
            ) as resp:
                status = resp.status
                text = await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AParserApiError(str(err) or type(err).__name__) from err

        try:
            body = json.loads(text)
        except ValueError:
            # e.g. nginx 502 HTML page while A-Parser restarts
            _LOGGER.debug("%s: non-JSON response (HTTP %s): %s", action, status, text[:300])
            body = None

        if not isinstance(body, dict):
            if status == 401:
                raise AParserAuthError("HTTP 401", "AUTH_REQUIRED")
            raise AParserApiError(f"HTTP {status}: invalid response")
        if body.get("success") is True:
            return body.get("data")

        err = body.get("error") if isinstance(body.get("error"), dict) else {}
        code = err.get("code")
        msg = f"{code or f'HTTP {status}'}: {err.get('message') or 'error'}"
        if code == "AUTH_REQUIRED" or status == 401:
            raise AParserAuthError(msg, code)
        if code == "LICENSE_REQUIRED":
            raise AParserLicenseError(msg, code)
        raise AParserApiError(msg, code)
