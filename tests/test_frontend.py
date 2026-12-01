"""Tests for bundled card registration, serving, and cache invalidation."""

import asyncio
from hashlib import sha256
from unittest.mock import patch

import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.setup import async_setup_component

from custom_components.sh_entity_status.frontend import (
    CARD_PATH,
    CARD_URL,
    async_setup_frontend,
)


async def test_frontend_serves_bundled_card_once(hass, hass_client):
    """Concurrent calls and entry reloads share one route and extra module."""
    assert await async_setup_component(hass, "http", {})
    hass.data[DATA_EXTRA_MODULE_URL] = set()

    with patch.object(
        hass.http,
        "async_register_static_paths",
        wraps=hass.http.async_register_static_paths,
    ) as register:
        await asyncio.gather(async_setup_frontend(hass), async_setup_frontend(hass))
        await async_setup_frontend(hass)

    register.assert_called_once()
    content = CARD_PATH.read_bytes()
    version = sha256(content).hexdigest()[:16]
    assert hass.data[DATA_EXTRA_MODULE_URL] == {f"{CARD_URL}?v={version}"}

    client = await hass_client()
    response = await client.get(f"{CARD_URL}?v={version}")
    assert response.status == 200
    assert "javascript" in response.headers["Content-Type"]
    assert await response.read() == content
    assert "max-age" not in response.headers.get("Cache-Control", "")


async def test_frontend_version_changes_with_content(hass):
    """A new HA process advertises the changed asset even without a version bump."""
    assert await async_setup_component(hass, "http", {})
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    with patch("custom_components.sh_entity_status.frontend.CARD_PATH") as card_path:
        card_path.read_bytes.return_value = b"changed card"
        with patch.object(hass.http, "async_register_static_paths"):
            await async_setup_frontend(hass)

    version = sha256(b"changed card").hexdigest()[:16]
    assert hass.data[DATA_EXTRA_MODULE_URL] == {f"{CARD_URL}?v={version}"}
    assert version != sha256(CARD_PATH.read_bytes()).hexdigest()[:16]


async def test_frontend_registration_failure_can_retry(hass):
    """Failed setup propagates its error and does not poison subsequent setup."""
    assert await async_setup_component(hass, "http", {})
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    with patch.object(
        hass.http, "async_register_static_paths", side_effect=RuntimeError("route failure")
    ):
        with pytest.raises(RuntimeError, match="route failure"):
            await async_setup_frontend(hass)
    assert not hass.data[DATA_EXTRA_MODULE_URL]

    await async_setup_frontend(hass)
    assert len(hass.data[DATA_EXTRA_MODULE_URL]) == 1
