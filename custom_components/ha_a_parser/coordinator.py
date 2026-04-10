"""DataUpdateCoordinator for A-Parser."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import AParserApi, AParserApiError, normalize_api_url
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .version_channels import async_get_channel_versions

_LOGGER = logging.getLogger(__name__)


def _scan_interval_seconds(entry: ConfigEntry) -> int:
    return int(
        entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
    )


class AParserCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll A-Parser API and channel versions cache."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.config_entry = entry
        api_url = normalize_api_url(entry.data[CONF_URL])
        self.api = AParserApi(api_url, entry.data[CONF_PASSWORD])
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title,
            update_interval=timedelta(seconds=_scan_interval_seconds(entry)),
        )

    def update_interval_from_entry(self) -> None:
        """Apply scan interval from config entry data/options."""
        self.update_interval = timedelta(seconds=_scan_interval_seconds(self.config_entry))

    async def _async_update_data(self) -> dict[str, Any]:
        channels = await async_get_channel_versions(self.hass)
        result: dict[str, Any] = {
            "connected": False,
            "channels": channels,
            "server_version": None,
            "info": None,
            "task_ids": [],
            "tasks": {},
        }

        try:
            ping_data = await self.api.async_request(self.hass, "ping")
        except AParserApiError as err:
            _LOGGER.debug("Ping failed: %s", err)
            return result

        if ping_data != "pong":
            return result

        result["connected"] = True

        try:
            info = await self.api.async_request(self.hass, "info")
        except AParserApiError as err:
            _LOGGER.warning("info failed: %s", err)
            return result

        if isinstance(info, dict):
            result["info"] = info
            result["server_version"] = info.get("version")

        try:
            task_list = await self.api.async_request(self.hass, "getTasksList", {})
        except AParserApiError as err:
            _LOGGER.warning("getTasksList failed: %s", err)
            return result

        if not isinstance(task_list, list):
            return result

        task_ids = [str(t) for t in task_list]
        result["task_ids"] = task_ids

        if not task_ids:
            return result

        try:
            if len(task_ids) == 1:
                raw_state = await self.api.async_request(
                    self.hass,
                    "getTaskState",
                    {"taskUid": task_ids[0]},
                )
                tasks = _normalize_task_states(task_ids, raw_state)
            else:
                raw_state = await self.api.async_request(
                    self.hass,
                    "getTaskState",
                    {"taskUid": task_ids},
                )
                tasks = _normalize_task_states(task_ids, raw_state)
        except AParserApiError as err:
            _LOGGER.warning("getTaskState failed: %s", err)
            return result

        result["tasks"] = tasks
        return result


def _normalize_task_states(task_ids: list[str], raw_state: Any) -> dict[str, dict[str, Any]]:
    if isinstance(raw_state, list) and len(raw_state) == len(task_ids):
        return {uid: _as_task_dict(item) for uid, item in zip(task_ids, raw_state)}
    if isinstance(raw_state, dict) and len(task_ids) == 1:
        return {task_ids[0]: _as_task_dict(raw_state)}
    if isinstance(raw_state, dict):
        return {task_ids[0]: _as_task_dict(raw_state)} if task_ids else {}
    return {}


def _as_task_dict(item: Any) -> dict[str, Any]:
    return item if isinstance(item, dict) else {}
