"""Button platform for A-Parser."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AParserApiError
from .const import API_TIMEOUT_UPDATE, DOMAIN
from .coordinator import AParserCoordinator
from .helpers import a_parser_device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up buttons."""
    coordinator: AParserCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([AParserUpdateButton(coordinator, entry)])


class AParserUpdateButton(ButtonEntity):
    """Trigger A-Parser self-update (restarts the service)."""

    _attr_has_entity_name = True
    _attr_translation_key = "update"

    def __init__(
        self,
        coordinator: AParserCoordinator,
        entry: ConfigEntry,
    ) -> None:
        self._coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_update"

    @property
    def device_info(self):
        return a_parser_device_info(
            self._entry,
            self._coordinator.data.get("server_version")
            if self._coordinator.data
            else None,
        )

    async def async_press(self) -> None:
        try:
            await self._coordinator.api.async_request(
                self.hass,
                "update",
                timeout_seconds=API_TIMEOUT_UPDATE,
            )
        except AParserApiError as err:
            _LOGGER.error("Update failed: %s", err)
            msg = f"Update failed: {err}"
            raise HomeAssistantError(msg) from err
