"""Button platform for A-Parser (admin only)."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AParserApiError
from .const import API_TIMEOUT_UPDATE, DOMAIN
from .helpers import AParserEntity, async_require_admin

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up buttons."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [
            AParserActionButton(coordinator, entry, "update", "server.update"),
            AParserActionButton(coordinator, entry, "restart", "server.restart"),
        ]
    )


class AParserActionButton(AParserEntity, ButtonEntity):
    """Server-wide action: update (downloads a build, restarts) or restart."""

    def __init__(self, coordinator, entry, key: str, action: str) -> None:
        super().__init__(coordinator, entry, key)
        self._action = action
        self._attr_translation_key = key
        # Restart is rarely needed and affects everyone using the server.
        self._attr_entity_registry_enabled_default = key != "restart"
        self._attr_icon = "mdi:update" if key == "update" else "mdi:restart"

    @property
    def available(self) -> bool:
        return True  # usable even while the coordinator sees the server as down

    async def async_press(self) -> None:
        await async_require_admin(self.hass, self._context)
        _LOGGER.info("A-Parser: %s requested", self._action)
        try:
            await self.coordinator.api.async_request(
                self.hass, self._action, timeout_seconds=API_TIMEOUT_UPDATE
            )
        except AParserApiError as err:
            raise HomeAssistantError(f"A-Parser {self._action} failed: {err}") from err
