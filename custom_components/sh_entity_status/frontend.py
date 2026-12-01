"""Serve and load the bundled dashboard packaging proof of concept."""

from hashlib import sha256
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers.singleton import singleton

from .const import DOMAIN

CARD_PATH = Path(__file__).parent / "www" / "sh-entity-status-poc.js"
CARD_URL = f"/{DOMAIN}/sh-entity-status-poc.js"


@singleton(f"{DOMAIN}_frontend")
async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Register once per HA process, including concurrent entry setup/reloads."""
    content = await hass.async_add_executor_job(CARD_PATH.read_bytes)
    version = sha256(content).hexdigest()[:16]
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD_PATH), cache_headers=False)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
