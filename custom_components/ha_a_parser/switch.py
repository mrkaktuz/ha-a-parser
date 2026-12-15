"""Switches for A-Parser proxy checkers and scheduler entries (admin only).

Created disabled by default: turning one off stops proxy checking or
scheduled tasks for everyone using the server.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AParserApiError
from .const import DOMAIN
from .helpers import AParserEntity, async_require_admin, setup_dynamic_entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up dynamic switches."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    def _checkers(data: dict[str, Any]):
        proxies = data.get("proxies")
        return list(proxies["checkers"]) if isinstance(proxies, dict) else None

    def _schedules(data: dict[str, Any]):
        sched = data.get("scheduler")
        return list(sched) if isinstance(sched, dict) else None

    setup_dynamic_entities(
        hass, entry, coordinator, async_add_entities,
        domain="switch", key_prefix="checker_", current_ids=_checkers,
        factory=lambda name: AParserCheckerSwitch(coordinator, entry, name),
    )
    setup_dynamic_entities(
        hass, entry, coordinator, async_add_entities,
        domain="switch", key_prefix="schedule_", current_ids=_schedules,
        factory=lambda sid: AParserScheduleSwitch(coordinator, entry, sid),
    )


class _AdminSwitch(AParserEntity, SwitchEntity):
    _attr_entity_registry_enabled_default = False
    _attr_entity_category = EntityCategory.CONFIG

    async def _call(self, action: str, data: dict[str, Any]) -> None:
        await async_require_admin(self.hass, self._context)
        try:
            await self.coordinator.api.async_request(self.hass, action, data)
        except AParserApiError as err:
            raise HomeAssistantError(f"A-Parser {action} failed: {err}") from err
        self.coordinator.invalidate_secondary()
        await self.coordinator.async_request_refresh()


class AParserCheckerSwitch(_AdminSwitch):
    """Enable/disable one proxy checker (proxies.setCheckerEnabled)."""

    _attr_translation_key = "proxy_checker"
    _attr_icon = "mdi:shield-sync-outline"

    def __init__(self, coordinator, entry, name: str) -> None:
        super().__init__(coordinator, entry, f"checker_{name}")
        self._name = name
        self._attr_translation_placeholders = {"name": name}

    def _item(self) -> dict[str, Any] | None:
        proxies = (self.coordinator.data or {}).get("proxies")
        if not isinstance(proxies, dict):
            return None
        return proxies.get("checkers", {}).get(self._name)

    @property
    def is_on(self) -> bool | None:
        item = self._item()
        return None if item is None else bool(item.get("active"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        item = self._item() or {}
        return {"alive": item.get("alive")}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._call("proxies.setCheckerEnabled", {"checker": self._name, "enabled": True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._call("proxies.setCheckerEnabled", {"checker": self._name, "enabled": False})


class AParserScheduleSwitch(_AdminSwitch):
    """Activate/deactivate one scheduler entry (scheduler.setActive)."""

    _attr_translation_key = "schedule"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator, entry, schedule_id: str) -> None:
        super().__init__(coordinator, entry, f"schedule_{schedule_id}")
        self._sid = schedule_id
        item = self._item() or {}
        self._attr_translation_placeholders = {"name": str(item.get("name") or schedule_id)}

    def _item(self) -> dict[str, Any] | None:
        sched = (self.coordinator.data or {}).get("scheduler")
        return sched.get(self._sid) if isinstance(sched, dict) else None

    def _handle_coordinator_update(self) -> None:
        # follow renames on the server
        item = self._item()
        if item and item.get("name"):
            self._attr_translation_placeholders = {"name": str(item["name"])}
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool | None:
        item = self._item()
        return None if item is None else bool(item.get("active"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        item = self._item() or {}
        return {
            "schedule_id": int(self._sid) if self._sid.isdigit() else self._sid,
            "preset": item.get("preset"),
            "next_run": item.get("next_run"),
            "interval": item.get("interval"),
            "limit": item.get("limit"),
        }

    def _sid_value(self) -> int | str:
        return int(self._sid) if self._sid.isdigit() else self._sid

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._call("scheduler.setActive", {"scheduleId": self._sid_value(), "active": True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._call("scheduler.setActive", {"scheduleId": self._sid_value(), "active": False})
