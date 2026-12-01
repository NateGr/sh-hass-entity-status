"""Sensor platform for SmartHass Entity Status integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, ENTITY_ID_PREFIX, INTEGRATION_NAME
from .coordinator import SHEntityStatusCoordinator

# Sensor short names — ENTITY_ID_PREFIX is prepended at runtime so that all
# entity_ids share a common namespace (e.g. sensor.sh_entity_status_unsuppressed_list).
# The key sets each entity_id suffix; ENTITY_ID_PREFIX controls the shared prefix.
_SENSOR_DESCRIPTIONS: list[dict[str, Any]] = [
    {
        "key": "unsuppressed_list",
        "name": "Unsuppressed List",
        "icon": "mdi:format-list-bulleted",
        "state_class": SensorStateClass.MEASUREMENT,
    },
    {
        "key": "suppressed_list",
        "name": "Suppressed List",
        "icon": "mdi:format-list-checks",
        "state_class": SensorStateClass.MEASUREMENT,
    },
    # --- Item 6: last registry refresh timestamp ---
    {
        "key": "last_registry_refresh",
        "name": "Last Registry Refresh",
        "icon": "mdi:database-refresh",
        "device_class": SensorDeviceClass.TIMESTAMP,
        "state_class": None,
    },
    # --- Item 10: additional diagnostic sensors ---
    {
        "key": "last_status_poll",
        "name": "Last Status Poll",
        "icon": "mdi:radar",
        "device_class": SensorDeviceClass.TIMESTAMP,
        "state_class": None,
    },
    # Removed total_devices_entities and recent_downtime_duration sensors
    {
        "key": "heartbeat",
        "name": "Heartbeat",
        "icon": "mdi:heart-pulse",
        "state_class": None,
    },
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SmartHass Entity Status sensors from a config entry."""
    coordinator: SHEntityStatusCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [SHEntityStatusSensor(coordinator, entry, desc) for desc in _SENSOR_DESCRIPTIONS]
    )


class SHEntityStatusSensor(CoordinatorEntity[SHEntityStatusCoordinator], SensorEntity):
    """A single SmartHass Entity Status sensor."""

    def __init__(
        self,
        coordinator: SHEntityStatusCoordinator,
        entry: ConfigEntry,
        description: dict,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._key = description["key"]
        self._entry_id = entry.entry_id
        self._attr_name = description["name"]
        self._attr_icon = description["icon"]
        self._attr_unique_id = f"{entry.entry_id}_{DOMAIN}_{self._key}"
        self._attr_device_class = description.get("device_class")
        state_class = description.get("state_class", SensorStateClass.MEASUREMENT)
        self._attr_state_class = state_class
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=INTEGRATION_NAME,
            manufacturer="SmartHass",
            model="Entity Status Monitor",
        )
        # Explicitly stamp the entity_id so all sensors share the ENTITY_ID_PREFIX
        # namespace regardless of what friendly name is set above.
        self.entity_id = (
            f"sensor.{ENTITY_ID_PREFIX}_{self._key}" if ENTITY_ID_PREFIX else f"sensor.{self._key}"
        )

    @property
    def native_value(self):
        """Return the sensor state."""
        data = self.coordinator.data or {}
        key = self._key

        if key == "unsuppressed_list":
            return len(data.get("unsuppressed_unavailable_devices", [])) + len(
                data.get("unsuppressed_orphaned_unavailable_entities", [])
            )
        if key == "suppressed_list":
            return len(data.get("suppressed_unavailable_devices", [])) + len(
                data.get("suppressed_orphaned_unavailable_entities", [])
            )
        if key in ("last_registry_refresh", "last_status_poll"):
            # Returns a datetime (or None → unknown state)
            return data.get(key)
        # Removed total_devices_entities and recent_downtime_duration logic
        if key == "heartbeat":
            return data.get("heartbeat", "active")
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return additional attributes for list and diagnostic sensors."""
        data = self.coordinator.data or {}
        # Item 12: simplified attribute keys — use 'devices' and 'entities'
        # regardless of suppressed/unsuppressed context (state already conveys that).
        if self._key == "unsuppressed_list":
            return {
                "config_entry_id": self._entry_id,
                "devices": data.get("unsuppressed_unavailable_devices", []),
                "entities": data.get("unsuppressed_orphaned_unavailable_entities", []),
                "devices_count": len(data.get("unsuppressed_unavailable_devices", [])),
                "entities_count": len(data.get("unsuppressed_orphaned_unavailable_entities", [])),
            }
        if self._key == "suppressed_list":
            return {
                "config_entry_id": self._entry_id,
                "devices": data.get("suppressed_unavailable_devices", []),
                "entities": data.get("suppressed_orphaned_unavailable_entities", []),
                "devices_count": len(data.get("suppressed_unavailable_devices", [])),
                "entities_count": len(data.get("suppressed_orphaned_unavailable_entities", [])),
            }
        return None
