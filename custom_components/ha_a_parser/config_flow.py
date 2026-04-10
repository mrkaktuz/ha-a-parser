"""Config flow for A-Parser."""

from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlparse

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .api import AParserApi, AParserApiError, AParserAuthError, normalize_api_url
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
)

def _unique_id_from_url(url: str) -> str:
    norm = normalize_api_url(url).rstrip("/").lower()
    return hashlib.sha256(norm.encode()).hexdigest()[:24]


def _title_from_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = parsed.hostname or parsed.netloc or url.strip()
    return f"A-Parser {host}"


class AParserConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for A-Parser."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """First step: URL, password, scan interval."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip()
            password = user_input[CONF_PASSWORD]
            scan_raw = user_input[CONF_SCAN_INTERVAL]
            try:
                scan = int(float(scan_raw))
            except (TypeError, ValueError):
                errors["base"] = "invalid_scan_interval"
            else:
                if not url.startswith(("http://", "https://")):
                    errors["base"] = "invalid_url"
                elif scan < MIN_SCAN_INTERVAL:
                    errors["base"] = "invalid_scan_interval"
                else:
                    api = AParserApi(normalize_api_url(url), password)
                    try:
                        pong = await api.async_request(self.hass, "ping")
                    except AParserAuthError:
                        errors["base"] = "invalid_auth"
                    except AParserApiError:
                        errors["base"] = "cannot_connect"
                    else:
                        if pong != "pong":
                            errors["base"] = "cannot_connect"
                        else:
                            data = {
                                CONF_URL: url,
                                CONF_PASSWORD: password,
                                CONF_SCAN_INTERVAL: scan,
                            }
                            await self.async_set_unique_id(_unique_id_from_url(url))
                            self._abort_if_unique_id_configured(updates=data)
                            return self.async_create_entry(
                                title=_title_from_url(url),
                                data=data,
                            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=DEFAULT_SCAN_INTERVAL,
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=86400,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="s",
                        )
                    ),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> AParserOptionsFlowHandler:
        return AParserOptionsFlowHandler(config_entry)


class AParserOptionsFlowHandler(config_entries.OptionsFlow):
    """Options: polling interval."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            try:
                scan = int(float(user_input[CONF_SCAN_INTERVAL]))
            except (TypeError, ValueError):
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(),
                    errors={"base": "invalid_scan_interval"},
                )
            if scan < MIN_SCAN_INTERVAL:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(),
                    errors={"base": "invalid_scan_interval"},
                )
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(step_id="init", data_schema=self._schema())

    def _schema(self) -> vol.Schema:
        cur = int(
            self.config_entry.options.get(
                CONF_SCAN_INTERVAL,
                self.config_entry.data.get(
                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                ),
            )
        )
        return vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=cur): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=86400,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="s",
                    )
                ),
            }
        )
