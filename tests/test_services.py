"""Tests for SH Entity Status services."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant.core import Context, HomeAssistant, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sh_entity_status.const import DOMAIN
from custom_components.sh_entity_status.coordinator import SHEntityStatusCoordinator
from custom_components.sh_entity_status.services import (
    async_setup_services,
    async_unload_services,
)

ENTRY_DATA = {
    "ignore_label": "ignore_unavailable",
    "refresh_interval": 60,
    "poll_interval": 30,
}


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, entry_id="svc_entry_id")


async def test_refresh_registry_service(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Test that refresh_registry service triggers coordinator.async_refresh_registry."""
    config_entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.sh_entity_status.coordinator.SHEntityStatusCoordinator.async_setup"
        ),
        patch(
            "custom_components.sh_entity_status.coordinator.SHEntityStatusCoordinator._async_update_data",
            return_value={
                "unsuppressed_unavailable_count": 0,
                "suppressed_unavailable_count": 0,
                "unsuppressed_unavailable_devices": [],
                "suppressed_unavailable_devices": [],
                "unsuppressed_orphaned_unavailable_entities": [],
                "suppressed_orphaned_unavailable_entities": [],
            },
        ),
    ):
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    coordinator.async_refresh_registry = AsyncMock()

    await hass.services.async_call(DOMAIN, "refresh_registry", blocking=True)
    await hass.async_block_till_done()

    coordinator.async_refresh_registry.assert_called_once()


async def test_poll_unavailable_service(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Test that poll_unavailable service triggers coordinator.async_request_refresh."""
    config_entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.sh_entity_status.coordinator.SHEntityStatusCoordinator.async_setup"
        ),
        patch(
            "custom_components.sh_entity_status.coordinator.SHEntityStatusCoordinator._async_update_data",
            return_value={
                "unsuppressed_unavailable_count": 0,
                "suppressed_unavailable_count": 0,
                "unsuppressed_unavailable_devices": [],
                "suppressed_unavailable_devices": [],
                "unsuppressed_orphaned_unavailable_entities": [],
                "suppressed_orphaned_unavailable_entities": [],
            },
        ),
    ):
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    coordinator.async_request_refresh = AsyncMock()

    await hass.services.async_call(DOMAIN, "poll_unavailable", blocking=True)
    await hass.async_block_till_done()

    coordinator.async_request_refresh.assert_called_once()


async def test_get_registry_service(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """The action returns the mapped registry, not just unavailable sensor data."""
    config_entry.add_to_hass(hass)
    area = ar.async_get(hass).async_create("Kitchen")
    label = lr.async_get(hass).async_create("ignore_unavailable")
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={("test", "device")},
        name="Device",
    )
    device_reg.async_update_device(device.id, area_id=area.id, labels={label.label_id})
    entity_reg = er.async_get(hass)
    linked = entity_reg.async_get_or_create(
        "sensor", "test", "linked", device_id=device.id, original_name="Linked"
    )
    entity_reg.async_update_entity(linked.entity_id, area_id=area.id, labels={label.label_id})
    disabled = entity_reg.async_get_or_create(
        "sensor",
        "test",
        "disabled",
        device_id=device.id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    orphan = entity_reg.async_get_or_create(
        "input_boolean", "test", "helper", original_name="Helper"
    )
    hass.states.async_set(linked.entity_id, "on")
    hass.states.async_set(orphan.entity_id, "unavailable")
    coordinator = SHEntityStatusCoordinator(hass, config_entry)
    coordinator.async_request_refresh = AsyncMock()
    await coordinator.async_refresh_registry()
    hass.data[DOMAIN] = {config_entry.entry_id: coordinator, "other_data": {}}
    await async_setup_services(hass)
    states_before = hass.states.async_all()

    assert hass.services.supports_response(DOMAIN, "get_registry") is SupportsResponse.ONLY
    response = await hass.services.async_call(
        DOMAIN, "get_registry", {}, blocking=True, return_response=True
    )

    assert response["schema_version"] == 1
    assert list(response["entries"]) == [config_entry.entry_id]
    snapshot = response["entries"][config_entry.entry_id]
    assert snapshot["devices_count"] == 1
    assert snapshot["entities_count"] == 3
    assert snapshot["last_registry_refresh"] is not None
    exported_device = snapshot["devices"][0]
    assert exported_device["id"] == device.id
    assert exported_device["display_name"] == "Device (Kitchen)"
    assert exported_device["area_id"] == area.id
    assert exported_device["labels"] == [label.label_id]
    assert exported_device["label_map"] == {label.label_id: True}
    assert {entity["entity_id"] for entity in exported_device["entities"]} == {
        linked.entity_id,
        disabled.entity_id,
    }
    exported_linked = next(
        entity for entity in exported_device["entities"] if entity["entity_id"] == linked.entity_id
    )
    assert exported_linked["name"] == "Linked"
    assert exported_linked["display_name"] == "Linked (Kitchen)"
    assert exported_linked["device_id"] == device.id
    assert exported_linked["label_map"] == {label.label_id: True}
    assert snapshot["orphan_entities"][0]["entity_id"] == orphan.entity_id
    assert json.loads(json.dumps(response)) == response
    assert hass.states.async_all() == states_before
    coordinator.async_request_refresh.assert_awaited_once()


async def test_get_registry_multiple_entries(hass: HomeAssistant) -> None:
    """All loaded coordinators are exported independently under their entry IDs."""
    entries = [
        MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, entry_id=entry_id)
        for entry_id in ("first", "second")
    ]
    hass.data[DOMAIN] = {
        entry.entry_id: SHEntityStatusCoordinator(hass, entry) for entry in entries
    }
    await async_setup_services(hass)

    response = await hass.services.async_call(
        DOMAIN, "get_registry", blocking=True, return_response=True
    )

    assert set(response["entries"]) == {"first", "second"}
    assert all(snapshot["devices"] == [] for snapshot in response["entries"].values())
    assert all(snapshot["orphan_entities"] == [] for snapshot in response["entries"].values())


async def test_get_registry_requires_response(hass: HomeAssistant) -> None:
    """Callers must explicitly request a response, and no fields are accepted."""
    await async_setup_services(hass)

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(DOMAIN, "get_registry", blocking=True)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "get_registry",
            {"unexpected": True},
            blocking=True,
            return_response=True,
        )


async def test_get_registry_empty_and_unload(hass: HomeAssistant) -> None:
    """Empty data is serializable and the response action is removed on unload."""
    await async_setup_services(hass)
    response = await hass.services.async_call(
        DOMAIN, "get_registry", blocking=True, return_response=True
    )
    assert response == {"schema_version": 1, "entries": {}}

    await async_unload_services(hass)
    assert not hass.services.has_service(DOMAIN, "get_registry")


async def test_get_registry_rest_api(
    hass: HomeAssistant, hass_client, config_entry: MockConfigEntry
) -> None:
    """Node-RED can fetch the JSON document through the native service REST API."""
    hass.data[DOMAIN] = {config_entry.entry_id: SHEntityStatusCoordinator(hass, config_entry)}
    await async_setup_services(hass)
    assert await async_setup_component(hass, "api", {})
    client = await hass_client()

    response = await client.post(
        "/api/services/sh_entity_status/get_registry?return_response", json={}
    )

    assert response.status == 200
    document = await response.json()
    assert document["changed_states"] == []
    assert document["service_response"] == {
        "schema_version": 1,
        "entries": {
            config_entry.entry_id: {
                "last_registry_refresh": None,
                "devices_count": 0,
                "entities_count": 0,
                "devices": [],
                "orphan_entities": [],
            }
        },
    }
    response_without_request = await client.post(
        "/api/services/sh_entity_status/get_registry", json={}
    )
    assert response_without_request.status == 400


@pytest.mark.parametrize("target_type", ["device_id", "entity_id"])
async def test_set_suppression_updates_only_configured_label(
    hass: HomeAssistant, config_entry: MockConfigEntry, target_type: str
) -> None:
    """Both target types preserve unrelated labels and update the status immediately."""
    config_entry.add_to_hass(hass)
    labels = lr.async_get(hass)
    ignore = labels.async_create("ignore_unavailable").label_id
    other = labels.async_create("other").label_id
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "device")}
    )
    entity_reg = er.async_get(hass)
    linked = entity_reg.async_get_or_create("sensor", "test", "linked", device_id=device.id)
    orphan = entity_reg.async_get_or_create("sensor", "test", "orphan")
    device_reg.async_update_device(device.id, labels={other})
    entity_reg.async_update_entity(orphan.entity_id, labels={other})
    hass.states.async_set(linked.entity_id, "unavailable")
    hass.states.async_set(orphan.entity_id, "unavailable")
    coordinator = SHEntityStatusCoordinator(hass, config_entry)
    await coordinator.async_refresh_registry()
    hass.data[DOMAIN] = {config_entry.entry_id: coordinator}
    await async_setup_services(hass)
    target_id = device.id if target_type == "device_id" else orphan.entity_id
    data = {"config_entry_id": config_entry.entry_id, target_type: target_id}

    def target_labels():
        if target_type == "device_id":
            return device_reg.async_get(device.id).labels
        return entity_reg.async_get(orphan.entity_id).labels

    for desired in (True, True, False, False):
        await hass.services.async_call(
            DOMAIN, "set_suppression", {**data, "suppressed": desired}, blocking=True
        )
        assert target_labels() == ({ignore, other} if desired else {other})
        bucket = (
            "suppressed_unavailable_devices"
            if target_type == "device_id"
            else "suppressed_orphaned_unavailable_entities"
        )
        assert len(coordinator.data[bucket]) == int(desired)
    await coordinator.async_shutdown()


async def test_set_suppression_validation(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Invalid targets, missing labels, and ambiguous requests fail without mutation."""
    config_entry.add_to_hass(hass)
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "device")}
    )
    entity_reg = er.async_get(hass)
    linked = entity_reg.async_get_or_create("sensor", "test", "linked", device_id=device.id)
    coordinator = SHEntityStatusCoordinator(hass, config_entry)
    hass.data[DOMAIN] = {config_entry.entry_id: coordinator}
    await async_setup_services(hass)
    data = {"config_entry_id": config_entry.entry_id, "suppressed": True}

    with pytest.raises(HomeAssistantError, match="does not exist"):
        await hass.services.async_call(
            DOMAIN, "set_suppression", {**data, "device_id": device.id}, blocking=True
        )
    lr.async_get(hass).async_create("ignore_unavailable")
    for extra, message in (
        ({}, "exactly one"),
        ({"device_id": device.id, "entity_id": linked.entity_id}, "exactly one"),
        ({"device_id": "missing"}, "not found"),
        ({"entity_id": "sensor.missing"}, "not found"),
        ({"entity_id": linked.entity_id}, "valid parent"),
        ({"device_id": device.id, "config_entry_id": "missing"}, "not loaded"),
    ):
        with pytest.raises(HomeAssistantError, match=message):
            await hass.services.async_call(
                DOMAIN, "set_suppression", {**data, **extra}, blocking=True
            )
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "set_suppression",
            {**data, "device_id": device.id, "suppressed": "true"},
            blocking=True,
        )
    assert not device_reg.async_get(device.id).labels


async def test_set_suppression_requires_admin(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """A user context without administrator access cannot modify registry labels."""
    config_entry.add_to_hass(hass)
    coordinator = SHEntityStatusCoordinator(hass, config_entry)
    hass.data[DOMAIN] = {config_entry.entry_id: coordinator}
    await async_setup_services(hass)
    with (
        patch.object(hass.auth, "async_get_user", return_value=SimpleNamespace(is_admin=False)),
        pytest.raises(Unauthorized),
    ):
        await hass.services.async_call(
            DOMAIN,
            "set_suppression",
            {"config_entry_id": config_entry.entry_id, "device_id": "test", "suppressed": True},
            blocking=True,
            context=Context(user_id="non-admin"),
        )


async def test_set_suppression_uses_options_and_refreshes_all_entries(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Use the selected entry's current label and refresh every loaded coordinator."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, options={"ignore_label": "custom_ignore"})
    label = lr.async_get(hass).async_create("custom_ignore").label_id
    device_reg = dr.async_get(hass)
    device = device_reg.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "device")}
    )
    second_entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, entry_id="second")
    second_entry.add_to_hass(hass)
    coordinators = [
        SHEntityStatusCoordinator(hass, entry) for entry in (config_entry, second_entry)
    ]
    hass.data[DOMAIN] = {
        entry.entry_id: coordinator
        for entry, coordinator in zip((config_entry, second_entry), coordinators, strict=True)
    }
    for coordinator in coordinators:
        coordinator.async_refresh_registry = AsyncMock()
        coordinator.async_refresh = AsyncMock()
    await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN,
        "set_suppression",
        {"config_entry_id": config_entry.entry_id, "device_id": device.id, "suppressed": True},
        blocking=True,
    )
    assert device_reg.async_get(device.id).labels == {label}
    for coordinator in coordinators:
        coordinator.async_refresh_registry.assert_awaited_once()
        coordinator.async_refresh.assert_awaited_once()


async def test_set_suppression_skips_coordinator_unloaded_during_refresh(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Unloading an entry during a refresh does not disrupt remaining work."""
    config_entry.add_to_hass(hass)
    lr.async_get(hass).async_create("ignore_unavailable")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "device")}
    )
    second_entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, entry_id="second")
    second_entry.add_to_hass(hass)
    first_coordinator = SHEntityStatusCoordinator(hass, config_entry)
    second_coordinator = SHEntityStatusCoordinator(hass, second_entry)
    hass.data[DOMAIN] = {
        config_entry.entry_id: first_coordinator,
        second_entry.entry_id: second_coordinator,
    }

    async def unload_second_entry() -> None:
        hass.data[DOMAIN].pop(second_entry.entry_id)

    first_coordinator.async_refresh_registry = AsyncMock()
    first_coordinator.async_refresh = AsyncMock(side_effect=unload_second_entry)
    second_coordinator.async_refresh_registry = AsyncMock()
    second_coordinator.async_refresh = AsyncMock()
    await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN,
        "set_suppression",
        {"config_entry_id": config_entry.entry_id, "device_id": device.id, "suppressed": True},
        blocking=True,
    )

    first_coordinator.async_refresh_registry.assert_awaited_once()
    first_coordinator.async_refresh.assert_awaited_once()
    second_coordinator.async_refresh_registry.assert_not_awaited()
    second_coordinator.async_refresh.assert_not_awaited()
