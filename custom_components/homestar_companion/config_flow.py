"""Single-instance, explicit GUI opt-in with a connectivity test."""
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .relay import ESPNRelay, RelayError

class HomeStarConfigFlow(config_entries.ConfigFlow, domain='homestar_companion'):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id('homestar_companion')
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            relay = ESPNRelay(async_get_clientsession(self.hass))
            try:
                await relay.get('football/nfl/teams/1/schedule')
            except RelayError:
                errors['base'] = 'cannot_connect'
            else:
                return self.async_create_entry(title='HomeStar Companion', data={})
            finally:
                await relay.close()
        return self.async_show_form(step_id='user', errors=errors)
