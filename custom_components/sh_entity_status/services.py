"""Services for SmartHass Entity Status integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr

from .const import CONF_IGNORE_LABEL, DEFAULT_IGNORE_LABEL, DOMAIN
from .coordinator import SHEntityStatusCoordinator


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register integration services."""

    async def _refresh_registry(call: ServiceCall) -> None:
        """Refresh the internal registry hierarchy."""
        coordinators = tuple(hass.data.get(DOMAIN, {}).items())
        for entry_id, coordinator in coordinators:
            if hass.data.get(DOMAIN, {}).get(entry_id) is coordinator and isinstance(
                coordinator, SHEntityStatusCoordinator
            ):
                await coordinator.async_refresh_registry()

    async def _poll_unavailable(call: ServiceCall) -> None:
        """Immediately poll for unavailable entities."""
        coordinators = tuple(hass.data.get(DOMAIN, {}).items())
        for entry_id, coordinator in coordinators:
            if hass.data.get(DOMAIN, {}).get(entry_id) is coordinator and isinstance(
                coordinator, SHEntityStatusCoordinator
            ):
                await coordinator.async_request_refresh()

    async def _reload(call: ServiceCall) -> None:
        """Reload all config entries for this integration."""
        for entry in hass.config_entries.async_entries(DOMAIN):
            await hass.config_entries.async_reload(entry.entry_id)

    async def _get_registry(call: ServiceCall) -> dict[str, Any]:
        """Return every loaded entry's complete mapped hierarchy, not sensor data."""
        return {
            "schema_version": 1,
            "entries": {
                entry_id: coordinator.async_get_registry()
                for entry_id, coordinator in hass.data.get(DOMAIN, {}).items()
                if isinstance(coordinator, SHEntityStatusCoordinator)
            },
        }

    async def _set_suppression(call: ServiceCall) -> None:
        """Set the configured label on a device or an orphan entity."""
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=call.context)

        coordinator = hass.data.get(DOMAIN, {}).get(call.data["config_entry_id"])
        if not isinstance(coordinator, SHEntityStatusCoordinator):
            raise HomeAssistantError("The selected integration entry is not loaded")
        entry = coordinator.config_entry
        if entry is None:
            raise HomeAssistantError("The selected integration entry is not loaded")
        label = entry.options.get(
            CONF_IGNORE_LABEL, entry.data.get(CONF_IGNORE_LABEL, DEFAULT_IGNORE_LABEL)
        )
        if lr.async_get(hass).async_get_label(label) is None:
            raise HomeAssistantError(f"Configured suppression label '{label}' does not exist")

        device_reg = dr.async_get(hass)
        entity_reg = er.async_get(hass)
        device_id = call.data.get("device_id")
        entity_id = call.data.get("entity_id")
        if (device_id is None) == (entity_id is None):
            raise HomeAssistantError("Specify exactly one device_id or entity_id")

        if device_id is not None:
            device = device_reg.async_get(device_id)
            if device is None:
                raise HomeAssistantError(f"Device '{device_id}' was not found")
            labels = set(device.labels)
        else:
            assert entity_id is not None
            entity = entity_reg.async_get(entity_id)
            if entity is None:
                raise HomeAssistantError(f"Entity '{entity_id}' was not found in the registry")
            if entity.device_id and device_reg.async_get(entity.device_id) is not None:
                raise HomeAssistantError("Entity target must not have a valid parent device")
            labels = set(entity.labels)

        old_labels = labels.copy()
        if call.data["suppressed"]:
            labels.add(label)
        else:
            labels.discard(label)

        if labels != old_labels:
            if device_id is not None:
                device_reg.async_update_device(device_id, labels=labels)
            else:
                assert entity_id is not None
                entity_reg.async_update_entity(entity_id, labels=labels)

        coordinators = tuple(hass.data.get(DOMAIN, {}).items())
        for entry_id, item in coordinators:
            if hass.data.get(DOMAIN, {}).get(entry_id) is not item or not isinstance(
                item, SHEntityStatusCoordinator
            ):
                continue
            await item.async_refresh_registry()
            if hass.data.get(DOMAIN, {}).get(entry_id) is not item:
                continue
            await item.async_refresh()
            if hass.data.get(DOMAIN, {}).get(entry_id) is item and not item.last_update_success:
                raise HomeAssistantError("Label changed, but refreshing the status failed")

    hass.services.async_register(DOMAIN, "refresh_registry", _refresh_registry)
    hass.services.async_register(DOMAIN, "poll_unavailable", _poll_unavailable)
    hass.services.async_register(DOMAIN, "reload", _reload)
    hass.services.async_register(
        DOMAIN,
        "set_suppression",
        _set_suppression,
        schema=vol.Schema(
            {
                vol.Required("config_entry_id"): vol.All(str, vol.Length(min=1)),
                vol.Optional("device_id"): vol.All(str, vol.Length(min=1)),
                vol.Optional("entity_id"): vol.All(str, vol.Length(min=1)),
                vol.Required("suppressed"): bool,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "get_registry",
        _get_registry,
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )


async def async_unload_services(hass: HomeAssistant) -> None:
    """Remove integration services."""
    hass.services.async_remove(DOMAIN, "refresh_registry")
    hass.services.async_remove(DOMAIN, "poll_unavailable")
    hass.services.async_remove(DOMAIN, "reload")
    hass.services.async_remove(DOMAIN, "set_suppression")
    hass.services.async_remove(DOMAIN, "get_registry")
