"""Добавление, смена адреса и повторная авторизация."""
try:
    import probatio as vol
except ImportError:
    import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from . import DOMAIN
from .api import Client, ApiError, Unauthorized, address


class GyverTwinkFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    async def async_step_user(self, user_input=None):
        return await self._form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", user_input, self._get_reconfigure_entry())

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._form("reauth_confirm", user_input, self._get_reauth_entry())

    async def _form(self, step, values, entry=None):
        errors = {}
        host = entry.data["host"] if entry else ""
        if values is not None:
            host = values["host"]
            try:
                host = address(host)
                if step == "reauth_confirm" and host != entry.data["host"]:
                    raise ValueError
                data = {"host": host, "token": values.get("token", "").strip()}
                await Client(async_get_clientsession(self.hass), **data).state()
            except ValueError:
                errors["host"] = "invalid_host"
            except Unauthorized:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                if any(e.data["host"] == host and e != entry for e in self._async_current_entries()):
                    return self.async_abort(reason="already_configured")
                title = "GyverTwink " + host.removeprefix("http://")
                if entry:
                    return self.async_update_reload_and_abort(entry, data=data, title=title)
                return self.async_create_entry(title=title, data=data)
        schema = vol.Schema({
            vol.Required("host", default=host): str,
            vol.Optional("token"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
