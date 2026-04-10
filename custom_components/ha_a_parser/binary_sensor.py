"""Binary sensor platform for A-Parser."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AParserCoordinator
from .helpers import a_parser_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator: AParserCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([AParserConnectedBinarySensor(coordinator, entry)])


class AParserConnectedBinarySensor(CoordinatorEntity[dict], BinarySensorEntity):
    """Connectivity based on ping."""

    _attr_has_entity_name = True
    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: AParserCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_connected"

    @property
    def device_info(self):
        return a_parser_device_info(
            self._entry,
            self.coordinator.data.get("server_version")
            if self.coordinator.data
            else None,
        )

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return bool(self.coordinator.data.get("connected"))

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success
