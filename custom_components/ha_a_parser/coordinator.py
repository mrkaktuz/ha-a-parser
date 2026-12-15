"""DataUpdateCoordinator for A-Parser (API v2)."""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import AParserApi, AParserApiError, AParserAuthError, AParserLicenseError
from .const import (
    COMPLETED_REFRESH_SECONDS,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DEFAULT_SCAN_INTERVAL,
    MAX_TASK_PAGES,
    MIN_SCAN_INTERVAL,
    PROXIES_REFRESH_SECONDS,
    SCHEDULER_REFRESH_SECONDS,
)
from .version_channels import async_get_channel_versions

_LOGGER = logging.getLogger(__name__)

# Task state fields exposed as attributes (whitelist: no paths/configs/proxies).
TASK_STATE_KEYS = (
    "queriesCount",
    "queriesDoneCount",
    "resultsCount",
    "runTime",
    "startTime",
    "changeTime",
    "avgSpeed",
    "activeThreads",
    "totalFail",
    "lastTotalFail",
    "totalWaitProxyThreads",
    "httpRequests",
    "error",
)

# Docs show both "work" (tasks.list) and "working" (tasks.get); keep "work".
_STATUS_ALIASES = {"working": "work"}


def _scan_interval_seconds(entry: ConfigEntry) -> int:
    stored = int(
        entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
    )
    return max(MIN_SCAN_INTERVAL, stored)


class AParserCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll A-Parser: server.info + active tasks every scan; the rest less often."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.config_entry = entry
        self.api = AParserApi(entry.data[CONF_URL], entry.data[CONF_PASSWORD])
        self._problem: str | None = None
        # secondary data cache: key -> (fetched ts, value, last attempt ts)
        self._cache: dict[str, tuple[float, Any, float]] = {}
        self._refreshed_this_poll = False
        self._mismatch_polls = 0
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(seconds=_scan_interval_seconds(entry)),
        )

    def update_interval_from_entry(self) -> None:
        """Apply scan interval from config entry data/options."""
        self.update_interval = timedelta(seconds=_scan_interval_seconds(self.config_entry))

    def invalidate_secondary(self) -> None:
        """Force proxies/scheduler/completed to be re-read on the next poll."""
        self._cache.clear()

    def _log_problem(self, problem: str | None) -> None:
        """Warn once per distinct problem; note recovery once."""
        if problem == self._problem:
            return
        if problem is None:
            _LOGGER.info("A-Parser: OK again (was: %s)", self._problem)
        else:
            _LOGGER.warning("A-Parser: %s", problem)
        self._problem = problem

    async def _async_update_data(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "connected": False,
            "channels": await async_get_channel_versions(self.hass),
            "server_version": None,
            "info": None,
            "task_ids": [],
            "tasks": {},
            # False until the task list was read completely: entities must not
            # treat a failed read as "no tasks" (would drop task sensors and
            # make a working-tasks counter 0 for restart automations).
            "tasks_ok": False,
            "proxies": None,
            "scheduler": None,
            "completed": None,
        }

        try:
            info = await self.api.async_request(self.hass, "server.info")
        except AParserLicenseError as err:
            self._log_problem(f"API v2 needs an Enterprise license ({err})")
            return result
        except AParserAuthError as err:
            self._log_problem(f"auth failed ({err})")
            return result
        except AParserApiError as err:
            # offline / restarting: not a log-worthy problem
            _LOGGER.debug("server.info failed: %s", err)
            return result
        if not isinstance(info, dict):
            self._log_problem("server.info: unexpected response")
            return result

        result["connected"] = True
        result["info"] = info
        result["server_version"] = info.get("version")
        await self._read_tasks_into(result, info)
        await self._read_secondary(result)
        return result

    async def _read_tasks_into(self, result: dict[str, Any], info: dict[str, Any]) -> None:
        """Active tasks; result["tasks_ok"] only when the list is complete."""
        try:
            tasks = await self._read_tasks()
        except AParserApiError as err:
            self._log_problem(f"task list failed ({err})")
            return

        # Completeness check: the list must hold at least as many tasks as the
        # server reports (tasksInQueue may or may not include working ones, so
        # take the larger counter, not the sum).
        counters = [
            v
            for v in (info.get("workingTasks"), info.get("tasksInQueue"))
            if isinstance(v, int)
        ]
        if not counters:
            self._log_problem("server.info has no task counters")
            return
        busy = max(counters)
        if len(tasks) < busy:
            # Usually a task starting/finishing between the two requests:
            # warn only if it persists.
            self._mismatch_polls += 1
            msg = f"server reports {busy} tasks, but the task list has {len(tasks)}"
            if self._mismatch_polls >= 3:
                self._log_problem("task list stays shorter than server.info reports")
            else:
                _LOGGER.debug("%s (poll %s)", msg, self._mismatch_polls)
            return
        self._mismatch_polls = 0

        result["tasks"] = tasks
        result["task_ids"] = list(tasks)
        result["tasks_ok"] = True
        self._log_problem(None)

    async def _read_secondary(self, result: dict[str, Any]) -> None:
        """Proxies, scheduler, completed: at most one refresh per poll."""
        self._refreshed_this_poll = False
        result["proxies"] = await self._cached(
            "proxies", PROXIES_REFRESH_SECONDS, self._read_proxies
        )
        result["scheduler"] = await self._cached(
            "scheduler", SCHEDULER_REFRESH_SECONDS, self._read_scheduler
        )
        result["completed"] = await self._cached(
            "completed", COMPLETED_REFRESH_SECONDS, self._read_completed
        )

    async def _cached(self, key: str, max_age: float, reader) -> Any:
        """Return cached value if fresh, else re-read.

        At most one refresh per poll; a failed attempt also waits `max_age`
        (backoff); a value not refreshed for 5 x `max_age` becomes None.
        """
        now = time.monotonic()
        hit = self._cache.get(key)
        value = None
        if hit is not None:
            fetched, value, attempted = hit
            if now - fetched > max_age * 5:
                value = None  # stale: show unknown, not old data
            if now - attempted < max_age:
                return value
            if self._refreshed_this_poll and value is not None:
                return value
        self._refreshed_this_poll = True
        try:
            new = await reader()
        except AParserApiError as err:
            _LOGGER.debug("%s refresh failed: %s", key, err)
            fetched = hit[0] if hit else now - max_age * 5 - 1
            self._cache[key] = (fetched, value, now)
            return value
        self._cache[key] = (now, new, now)
        return new

    async def _read_tasks(self) -> dict[str, dict[str, Any]]:
        tasks: dict[str, dict[str, Any]] = {}
        page = 1
        while page <= MAX_TASK_PAGES:
            data = await self.api.async_request(
                self.hass, "tasks.list", {"status": "active", "page": page}
            )
            items = data.get("items") if isinstance(data, dict) else None
            pages = data.get("pagesCount") if isinstance(data, dict) else None
            if not isinstance(items, list) or not isinstance(pages, int):
                raise AParserApiError("tasks.list: unexpected response")
            for item in items:
                if not isinstance(item, dict) or item.get("taskId") is None:
                    raise AParserApiError("tasks.list: item without taskId")
                tasks[str(item["taskId"])] = _normalize_task(item)
            if page >= pages:
                return tasks
            page += 1
        raise AParserApiError(f"tasks.list: more than {MAX_TASK_PAGES} pages")

    async def _read_completed(self) -> dict[str, Any] | None:
        data = await self.api.async_request(
            self.hass, "tasks.list", {"status": "completed", "page": 1}
        )
        if not isinstance(data, dict):
            return None
        items = data.get("items") if isinstance(data.get("items"), list) else []
        last = [
            {
                "task_id": i.get("taskId"),
                "status": _STATUS_ALIASES.get(i.get("status"), i.get("status")),
                "parsers": _parser_names(i.get("stats")),
            }
            for i in items[:5]
            if isinstance(i, dict)
        ]
        return {"total": data.get("total"), "last": last}

    async def _read_proxies(self) -> dict[str, Any] | None:
        data = await self.api.async_request(self.hass, "proxies.listCheckers")
        status = data.get("status") if isinstance(data, dict) else None
        if not isinstance(status, dict):
            return None
        glob = status.get("global") if isinstance(status.get("global"), dict) else {}
        checkers = {
            str(c["name"]): {
                "active": bool(c.get("active")),
                "alive": c.get("totalaliveproxy"),
            }
            for c in status.get("checkers") or []
            if isinstance(c, dict) and c.get("name") is not None
        }
        return {
            "alive": glob.get("totalAlive"),
            "total": glob.get("totalCount"),
            "active_checkers": glob.get("activeCheckers"),
            "checkers": checkers,
        }

    async def _read_scheduler(self) -> dict[str, dict[str, Any]] | None:
        data = await self.api.async_request(self.hass, "scheduler.list")
        items = data.get("schedule") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return None
        out: dict[str, dict[str, Any]] = {}
        for s in items:
            if not isinstance(s, dict) or s.get("id") is None:
                continue
            out[str(s["id"])] = {
                "name": s.get("name"),
                "preset": s.get("config"),
                "active": bool(s.get("active")),
                "next_run": s.get("nextRun"),
                "interval": s.get("interval"),
                "limit": s.get("limit"),
            }
        return out


def _parser_names(stats: Any) -> list[str]:
    if not isinstance(stats, dict):
        return []
    parsers = [p for p in stats.get("parsers") or [] if isinstance(p, dict)]
    parsers.sort(key=lambda p: p.get("index") or 0)
    return [str(p["parser"]) for p in parsers if p.get("parser")]


def _normalize_task(item: dict[str, Any]) -> dict[str, Any]:
    """Task shape for entities: status, state (flat attrs), parsers, stats text."""
    status = item.get("status")
    status = _STATUS_ALIASES.get(status, status)
    state = _pick_state(item.get("state"))
    stats = item.get("stats") if isinstance(item.get("stats"), dict) else {}
    if "runTime" not in state and isinstance(stats.get("runtimeSeconds"), (int, float)):
        state["runTime"] = stats["runtimeSeconds"]
    if isinstance(stats.get("httpRequests"), (int, float)):
        state.setdefault("httpRequests", stats["httpRequests"])
    overall = stats.get("overall") if isinstance(stats.get("overall"), dict) else {}
    text = "; ".join(f"{k}: {v}" for k, v in overall.items())
    return {
        "status": status,
        "state": state,
        "parsers": _parser_names(stats),
        "stats": text,
    }


def _pick_state(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {}
    for key in TASK_STATE_KEYS:
        val = raw.get(key)
        if isinstance(val, (int, float, bool)):
            out[key] = val
        elif isinstance(val, str):
            out[key] = val[:200]
    return out
