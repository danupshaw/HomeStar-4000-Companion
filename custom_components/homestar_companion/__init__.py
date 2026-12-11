"""HomeStar Companion: opt-in server-side ESPN relay."""
from __future__ import annotations
import asyncio
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .relay import ESPNRelay, RelayError
from . import assets
from .timer_runtime import TimerRuntime
from homeassistant.helpers.service import async_register_admin_service

DOMAIN = 'homestar_companion'
SERVICE = 'espn_request'

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    relay = ESPNRelay(async_get_clientsession(hass))
    entry.runtime_data = relay
    runtime = TimerRuntime(hass)
    try:
        await runtime.async_start()
    except Exception:
        await relay.close()
        raise
    relay.timer_runtime = runtime
    asset_lock = asyncio.Lock()
    asset_jobs = set()

    async def asset_status(call: ServiceCall):
        return {'groups': await hass.async_add_executor_job(assets.status, hass.config.config_dir)}

    async def asset_install(call: ServiceCall):
        if not call.context.user_id or call.data.get('accept_personal_use') is not True:
            raise HomeAssistantError('Administrator and explicit personal-use consent required')
        if asset_lock.locked():
            raise HomeAssistantError('Asset installation already running')
        async with asset_lock:
            job = asyncio.current_task()
            asset_jobs.add(job)
            try:
                return await assets.install(hass.config.config_dir, async_get_clientsession(hass), hass.async_add_executor_job, accepted=True)
            finally:
                asset_jobs.discard(job)

    relay.asset_jobs = asset_jobs
    async_register_admin_service(hass, DOMAIN, 'asset_status', asset_status, schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)
    async_register_admin_service(hass, DOMAIN, 'install_assets', asset_install, schema=vol.Schema({vol.Required('accept_personal_use'): vol.In([True])}), supports_response=SupportsResponse.ONLY)

    async def timer_diagnostics(call: ServiceCall):
        return runtime.diagnostics()

    async_register_admin_service(hass, DOMAIN, 'timer_diagnostics', timer_diagnostics,
        schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)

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
    hass.services.async_remove(DOMAIN, 'asset_status')
    hass.services.async_remove(DOMAIN, 'install_assets')
    hass.services.async_remove(DOMAIN, 'timer_diagnostics')
    await entry.runtime_data.timer_runtime.async_stop()
    jobs = list(entry.runtime_data.asset_jobs)
    for job in jobs:
        job.cancel()
    await asyncio.gather(*jobs, return_exceptions=True)
    await entry.runtime_data.close()
    return True
