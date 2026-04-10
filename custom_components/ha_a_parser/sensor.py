"""Sensor platform for A-Parser."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AParserCoordinator
from .helpers import a_parser_device_info

STATS_MAX_LEN = 500


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors and dynamic task sensors."""
    coordinator: AParserCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    reg = er.async_get(hass)
    bucket: dict[str, Any] = hass.data[DOMAIN][entry.entry_id]
    task_map: dict[str, AParserTaskSensor] = bucket["task_entity_objects"]

    async def _async_sync_task_entities() -> None:
        data = coordinator.data or {}
        tasks: dict[str, Any] = data.get("tasks") or {}
        current = set(tasks)

        for uid in list(task_map):
            if uid not in current:
                sensor = task_map.pop(uid)
                entity_id = reg.async_get_entity_id(
                    "sensor", DOMAIN, sensor.unique_id
                )
                if entity_id:
                    reg.async_remove(entity_id)

        to_add: list[AParserTaskSensor] = []
        for uid in current:
            if uid not in task_map:
                sens = AParserTaskSensor(coordinator, entry, uid)
                task_map[uid] = sens
                to_add.append(sens)
        if to_add:
            async_add_entities(to_add)

    await _async_sync_task_entities()

    @callback
    def _on_coordinator_update() -> None:
        hass.async_create_task(_async_sync_task_entities())

    coordinator.async_add_listener(_on_coordinator_update)

    async_add_entities(
        [
            AParserVersionSensor(coordinator, entry),
            AParserActiveTasksCountSensor(coordinator, entry),
        ]
    )


class AParserVersionSensor(CoordinatorEntity[dict], SensorEntity):
    """Current server version and channel info."""

    _attr_has_entity_name = True
    _attr_translation_key = "version_info"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: AParserCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_version_info"

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        if not data or not data.get("connected"):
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
        }
        info = data.get("info")
        if isinstance(info, dict):
            for key in (
                "tasksInQueue",
                "workingTasks",
                "activeThreads",
                "pid",
            ):
                if key in info:
                    attrs[key] = info[key]
        return attrs

    @property
    def device_info(self) -> Any:
        return a_parser_device_info(
            self._entry,
            self.coordinator.data.get("server_version")
            if self.coordinator.data
            else None,
        )


class AParserActiveTasksCountSensor(CoordinatorEntity[dict], SensorEntity):
    """Number of active tasks."""

    _attr_has_entity_name = True
    _attr_translation_key = "active_tasks_count"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: AParserCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_active_tasks_count"

    @property
    def native_value(self) -> int | None:
        data = self.coordinator.data
        if not data or not data.get("connected"):
            return None
        return len(data.get("task_ids") or [])

    @property
    def device_info(self) -> Any:
        return a_parser_device_info(
            self._entry,
            self.coordinator.data.get("server_version")
            if self.coordinator.data
            else None,
        )


class AParserTaskSensor(CoordinatorEntity[dict], SensorEntity):
    """One active task state."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: AParserCoordinator, entry: ConfigEntry, task_uid: str
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._task_uid = task_uid
        self._attr_unique_id = f"{entry.entry_id}_task_{task_uid}"
        self._attr_translation_key = "task"
        self._attr_translation_placeholders = {"task_id": task_uid}

    @property
    def native_value(self) -> str | None:
        task = (self.coordinator.data or {}).get("tasks", {}).get(self._task_uid)
        if not task:
            return None
        status = task.get("status")
        return str(status) if status is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = (self.coordinator.data or {}).get("tasks", {}).get(self._task_uid)
        if not task or not isinstance(task, dict):
            return {}
        attrs: dict[str, Any] = {}
        state = task.get("state")
        if isinstance(state, dict):
            attrs.update(state)
        stats = task.get("stats")
        if isinstance(stats, str):
            attrs["stats"] = (
                stats if len(stats) <= STATS_MAX_LEN else stats[:STATS_MAX_LEN] + "…"
            )
        return attrs

    @property
    def device_info(self) -> Any:
        return a_parser_device_info(
            self._entry,
            self.coordinator.data.get("server_version")
            if self.coordinator.data
            else None,
        )
