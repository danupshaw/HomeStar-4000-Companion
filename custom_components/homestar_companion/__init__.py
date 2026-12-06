"""HomeStar Companion: opt-in server-side ESPN relay."""
from __future__ import annotations
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .relay import ESPNRelay, RelayError

DOMAIN = 'homestar_companion'
SERVICE = 'espn_request'

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    relay = ESPNRelay(async_get_clientsession(hass))
    entry.runtime_data = relay

    async def request(call: ServiceCall):
        try:
            data = await relay.get(call.data['path'])
        except RelayError as err:
            raise HomeAssistantError(str(err)) from err
        return {'status': 200, 'content': data}

    hass.services.async_register(DOMAIN, SERVICE, request,
        schema=vol.Schema({vol.Required('path'): str}), supports_response=SupportsResponse.ONLY)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.services.async_remove(DOMAIN, SERVICE)
    await entry.runtime_data.close()
    return True
