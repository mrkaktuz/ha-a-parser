"""Shared helpers for A-Parser entities."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


def a_parser_device_info(entry: ConfigEntry, server_version: str | None) -> DeviceInfo:
    """DeviceInfo for one A-Parser server."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="kaktuz",
        model="A-Parser",
        sw_version=server_version,
    )


async def async_require_admin(hass: HomeAssistant, context: Context | None) -> None:
    """Raise unless the action comes from an admin user."""
    user_id = context.user_id if context else None
    user = await hass.auth.async_get_user(user_id) if user_id else None
    if user is None or not user.is_admin:
        raise HomeAssistantError("A-Parser: only an administrator can do this")


class AParserEntity(CoordinatorEntity):
    """Base entity bound to one server (device)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        data = self.coordinator.data or {}
        return a_parser_device_info(self._entry, data.get("server_version"))


def setup_dynamic_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator,
    async_add_entities: AddEntitiesCallback,
    *,
    domain: str,
    key_prefix: str,
    current_ids: Callable[[dict[str, Any]], Iterable[str] | None],
    factory: Callable[[str], Entity],
) -> None:
    """Keep one entity per item (task, checker, schedule) in sync with the server.

    `current_ids` returns None when the list is unknown (read failed): then
    nothing is added or removed. Removed items also lose their registry entry,
    including leftovers restored after an HA restart.
    """
    reg = er.async_get(hass)
    prefix = f"{entry.entry_id}_{key_prefix}"
    live: dict[str, Entity] = {}

    @callback
    def _sync() -> None:
        data = coordinator.data or {}
        if not data.get("connected"):
            return
        ids = current_ids(data)
        if ids is None:
            return
        current = {str(i) for i in ids}

        for item_id in list(live):
            if item_id not in current:
                ent = live.pop(item_id)
                if ent.entity_id and reg.async_get(ent.entity_id):
                    reg.async_remove(ent.entity_id)

        for reg_entry in er.async_entries_for_config_entry(reg, entry.entry_id):
            uid = reg_entry.unique_id
            if (
                reg_entry.domain == domain
                and uid.startswith(prefix)
                and uid[len(prefix):] not in current
                and uid[len(prefix):] not in live
            ):
                reg.async_remove(reg_entry.entity_id)

        new = [i for i in current if i not in live]
        if new:
            ents = [factory(i) for i in new]
            for i, ent in zip(new, ents):
                live[i] = ent
            async_add_entities(ents)

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))
