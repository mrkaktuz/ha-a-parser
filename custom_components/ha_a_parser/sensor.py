"""Sensor platform for A-Parser."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import AParserCoordinator
from .helpers import AParserEntity, setup_dynamic_entities

STATS_MAX_LEN = 500

# server.info fields copied to the Version sensor attributes.
INFO_ATTRS = (
    "tasksInQueue",
    "workingTasks",
    "activeThreads",
    "activeProxyCheckerThreads",
    "parsersCount",
    "pid",
    "engine",
)


def _info(data: dict[str, Any]) -> dict[str, Any]:
    info = data.get("info")
    return info if isinstance(info, dict) else {}


def _status_bar(data: dict[str, Any]) -> dict[str, Any]:
    bar = _info(data).get("statusBar")
    return bar if isinstance(bar, dict) else {}


@dataclass(frozen=True, kw_only=True)
class AParserSensorDescription(SensorEntityDescription):
    """Sensor read from coordinator data."""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _proxies(data: dict[str, Any]) -> dict[str, Any] | None:
    p = data.get("proxies")
    return p if isinstance(p, dict) else None


def _completed(data: dict[str, Any]) -> dict[str, Any] | None:
    c = data.get("completed")
    return c if isinstance(c, dict) else None


def _scheduler(data: dict[str, Any]) -> dict[str, Any] | None:
    s = data.get("scheduler")
    return s if isinstance(s, dict) else None


SENSORS: tuple[AParserSensorDescription, ...] = (
    AParserSensorDescription(
        key="active_threads",
        translation_key="active_threads",
        icon="mdi:cog-transfer",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _info(d).get("activeThreads"),
    ),
    AParserSensorDescription(
        key="proxy_checker_threads",
        translation_key="proxy_checker_threads",
        icon="mdi:server-network",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _info(d).get("activeProxyCheckerThreads"),
    ),
    AParserSensorDescription(
        key="server_working_tasks",
        translation_key="server_working_tasks",
        icon="mdi:play-circle-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _info(d).get("workingTasks"),
    ),
    AParserSensorDescription(
        key="tasks_in_queue",
        translation_key="tasks_in_queue",
        icon="mdi:tray-full",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _info(d).get("tasksInQueue"),
    ),
    AParserSensorDescription(
        key="parsers_count",
        translation_key="parsers_count",
        icon="mdi:puzzle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: _info(d).get("parsersCount"),
    ),
    AParserSensorDescription(
        key="load",
        translation_key="load",
        icon="mdi:gauge",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _status_bar(d).get("load"),
        attrs_fn=lambda d: {"state": _status_bar(d).get("state")},
    ),
    AParserSensorDescription(
        key="proxies_alive",
        translation_key="proxies_alive",
        icon="mdi:shield-check-outline",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (_proxies(d) or {}).get("alive"),
        attrs_fn=lambda d: {
            "total": (_proxies(d) or {}).get("total"),
            "active_checkers": (_proxies(d) or {}).get("active_checkers"),
            "checkers": (_proxies(d) or {}).get("checkers"),
        },
    ),
    AParserSensorDescription(
        key="completed_tasks",
        translation_key="completed_tasks",
        icon="mdi:check-circle-outline",
        value_fn=lambda d: (_completed(d) or {}).get("total"),
        attrs_fn=lambda d: {"last": (_completed(d) or {}).get("last")},
    ),
    AParserSensorDescription(
        key="scheduler_active",
        translation_key="scheduler_active",
        icon="mdi:calendar-clock",
        value_fn=lambda d: (
            None
            if _scheduler(d) is None
            else sum(1 for s in _scheduler(d).values() if s.get("active"))
        ),
        attrs_fn=lambda d: {
            "total": None if _scheduler(d) is None else len(_scheduler(d)),
            "schedules": list((_scheduler(d) or {}).values()),
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors and dynamic task sensors."""
    coordinator: AParserCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    entities: list[SensorEntity] = [
        AParserVersionSensor(coordinator, entry),
        AParserActiveTasksCountSensor(coordinator, entry),
    ]
    entities += [AParserInfoSensor(coordinator, entry, d) for d in SENSORS]
    async_add_entities(entities)

    setup_dynamic_entities(
        hass,
        entry,
        coordinator,
        async_add_entities,
        domain="sensor",
        key_prefix="task_",
        current_ids=lambda d: d.get("task_ids") if d.get("tasks_ok") else None,
        factory=lambda uid: AParserTaskSensor(coordinator, entry, uid),
    )


class AParserInfoSensor(AParserEntity, SensorEntity):
    """Sensor described by AParserSensorDescription."""

    entity_description: AParserSensorDescription
    # Large attributes that change often: keep them out of the recorder.
    _unrecorded_attributes = frozenset({"checkers", "schedules", "last"})

    def __init__(self, coordinator, entry, description: AParserSensorDescription) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description
        # Stable Latin entity_id regardless of UI language.
        self.entity_id = f"sensor.a_parser_{description.key}"

    @property
    def native_value(self) -> Any:
        data = self.coordinator.data or {}
        if not data.get("connected"):
            return None
        return self.entity_description.value_fn(data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        data = self.coordinator.data or {}
        if fn is None or not data.get("connected"):
            return None
        return fn(data)


class AParserVersionSensor(AParserEntity, SensorEntity):
    """Current server version; channel versions and server.info in attributes."""

    _attr_translation_key = "version_info"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # Fast-changing counters: separate sensors record them.
    _unrecorded_attributes = frozenset(
        {"tasksInQueue", "workingTasks", "activeThreads", "activeProxyCheckerThreads", "pid"}
    )

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "version_info")

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data or {}
        if not data.get("connected"):
            return None
        ver = data.get("server_version")
        return str(ver) if ver is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        ch = data.get("channels") or {}
        attrs: dict[str, Any] = {
            "stable": ch.get("stable"),
            "beta": ch.get("beta"),
            "alpha": ch.get("alpha"),
            "api": "v2",
        }
        info = _info(data)
        for key in INFO_ATTRS:
            if key in info:
                attrs[key] = info[key]
        lic = info.get("license")
        if isinstance(lic, str):
            attrs["license"] = lic[:32]  # only the type, e.g. "enterprise"
        if "canEditJS" in info:
            attrs["canEditJS"] = bool(info["canEditJS"])
        return attrs


class AParserActiveTasksCountSensor(AParserEntity, SensorEntity):
    """Number of tasks in the active queue (unknown while the list is unknown)."""

    _attr_translation_key = "active_tasks_count"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry, "active_tasks_count")

    @property
    def native_value(self) -> int | None:
        data = self.coordinator.data or {}
        if not data.get("connected") or not data.get("tasks_ok"):
            return None
        return len(data.get("task_ids") or [])


class AParserTaskSensor(AParserEntity, SensorEntity):
    """One active task."""

    _attr_translation_key = "task"

    def __init__(self, coordinator, entry, task_uid: str) -> None:
        super().__init__(coordinator, entry, f"task_{task_uid}")
        self._task_uid = task_uid
        self._attr_translation_placeholders = {"task_id": task_uid}

    def _task(self) -> dict[str, Any] | None:
        data = self.coordinator.data or {}
        if not data.get("tasks_ok"):
            return None
        task = (data.get("tasks") or {}).get(self._task_uid)
        return task if isinstance(task, dict) else None

    @property
    def native_value(self) -> str | None:
        task = self._task()
        if not task or task.get("status") is None:
            return None
        return str(task["status"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = self._task()
        if not task:
            return {}
        attrs: dict[str, Any] = {"task_id": int(self._task_uid)}
        attrs.update(task.get("state") or {})
        attrs["parsers"] = list(task.get("parsers") or [])
        stats = task.get("stats")
        if isinstance(stats, str) and stats:
            attrs["stats"] = stats if len(stats) <= STATS_MAX_LEN else stats[:STATS_MAX_LEN] + "…"
        return attrs
