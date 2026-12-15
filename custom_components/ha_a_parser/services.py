"""Admin-only services for A-Parser."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from .api import AParserApiError
from .const import API_TIMEOUT_UPDATE, DOMAIN, TASK_COMMANDS

_LOGGER = logging.getLogger(__name__)

ATTR_ENTRY = "config_entry_id"
_ACTION_RE = re.compile(r"^[A-Za-z]+\.[A-Za-z]+$")

_BASE = {vol.Optional(ATTR_ENTRY): cv.string}

SCHEMA_TASK_CONTROL = vol.Schema(
    {
        **_BASE,
        vol.Required("task_id"): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Required("command"): vol.In(TASK_COMMANDS),
    }
)
SCHEMA_TASK_RESULTS = vol.Schema(
    {
        **_BASE,
        vol.Required("task_id"): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Optional("max_lines", default=200): vol.All(vol.Coerce(int), vol.Range(min=1, max=5000)),
        vol.Optional("max_bytes", default=32768): vol.All(vol.Coerce(int), vol.Range(min=256, max=500000)),
    }
)
SCHEMA_REQUEST_RUN = vol.Schema(
    {
        **_BASE,
        vol.Required("parser"): cv.string,
        vol.Required("query"): cv.string,
        vol.Optional("preset", default="default"): cv.string,
        vol.Optional("config_preset", default="default"): cv.string,
        vol.Optional("raw_results", default=False): cv.boolean,
    }
)
SCHEMA_API_CALL = vol.Schema(
    {
        **_BASE,
        vol.Required("action"): vol.All(cv.string, vol.Match(_ACTION_RE)),
        vol.Optional("data"): dict,
    }
)

# Long-running actions.
_SLOW_ACTIONS = {"server.update", "server.restart"}


def _coordinator(hass: HomeAssistant, call: ServiceCall):
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    wanted = call.data.get(ATTR_ENTRY)
    if wanted:
        entries = [e for e in entries if e.entry_id == wanted]
    if len(entries) != 1:
        raise ServiceValidationError(
            "A-Parser: specify config_entry_id"
            if len(entries) > 1
            else "A-Parser: no such loaded server"
        )
    return hass.data[DOMAIN][entries[0].entry_id]["coordinator"]


async def _call(coordinator, action: str, data: dict[str, Any] | None, **kw) -> Any:
    try:
        return await coordinator.api.async_request(coordinator.hass, action, data, **kw)
    except AParserApiError as err:
        raise HomeAssistantError(f"A-Parser {action}: {err}") from err


def _as_response(data: Any) -> dict[str, Any]:
    return data if isinstance(data, dict) else {"result": data}


def async_setup_services(hass: HomeAssistant) -> None:
    """Register services once per HA run."""
    if hass.services.has_service(DOMAIN, "api_call"):
        return

    async def task_control(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass, call)
        task_id, command = call.data["task_id"], call.data["command"]
        _LOGGER.info("A-Parser: task %s -> %s", task_id, command)
        res = await _call(coord, "tasks.control", {"taskId": task_id, "command": command})
        await coord.async_request_refresh()
        return _as_response(res)

    async def task_results(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass, call)
        res = await _call(
            coord,
            "tasks.getResults",
            {
                "taskId": call.data["task_id"],
                "maxLines": call.data["max_lines"],
                "maxBytes": call.data["max_bytes"],
            },
        )
        return _as_response(res)

    async def request_run(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass, call)
        res = await _call(
            coord,
            "requests.run",
            {
                "parser": call.data["parser"],
                "query": call.data["query"],
                "preset": call.data["preset"],
                "configPreset": call.data["config_preset"],
                "rawResults": call.data["raw_results"],
            },
            timeout_seconds=API_TIMEOUT_UPDATE,
        )
        return _as_response(res)

    async def api_call(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass, call)
        action = call.data["action"]
        # Never log `data`: it may hold passwords, proxies or file contents.
        _LOGGER.info("A-Parser: api_call %s", action)
        res = await _call(
            coord,
            action,
            call.data.get("data"),
            **({"timeout_seconds": API_TIMEOUT_UPDATE} if action in _SLOW_ACTIONS else {}),
        )
        if not action.endswith((".list", ".get", ".getInfo", ".getConfig", ".info", ".ping")):
            coord.invalidate_secondary()
            await coord.async_request_refresh()
        return _as_response(res)

    for name, handler, schema, resp in (
        ("task_control", task_control, SCHEMA_TASK_CONTROL, SupportsResponse.OPTIONAL),
        ("task_results", task_results, SCHEMA_TASK_RESULTS, SupportsResponse.ONLY),
        ("request_run", request_run, SCHEMA_REQUEST_RUN, SupportsResponse.ONLY),
        ("api_call", api_call, SCHEMA_API_CALL, SupportsResponse.OPTIONAL),
    ):
        async_register_admin_service(
            hass, DOMAIN, name, handler, schema=schema, supports_response=resp
        )
