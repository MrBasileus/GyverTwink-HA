"""Добавление, смена адреса и повторная авторизация."""
import re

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

    _expected_id = None
    _discovered_host = None

    async def async_step_zeroconf(self, discovery_info):
        match = re.fullmatch(r"gyvertwink(?:-([0-9a-f]{6}))?\._http\._tcp\.local\.",
                             discovery_info.name.lower())
        ip = discovery_info.ip_address
        if not match or ip.version != 4 or not discovery_info.port or ip.is_multicast or ip.is_unspecified:
            return self.async_abort(reason="not_supported")
        host = self._discovered_host = address(f"http://{ip}:{discovery_info.port}")
        self._expected_id = match[1]
        existing = await self.async_set_unique_id(self._expected_id or host)
        if existing and existing.source == "ignore":
            return self.async_abort(reason="already_configured")
        aliases = {host}
        if discovery_info.hostname.rstrip(".").lower() in ("gyvertwink.local", match[0].split(".")[0]+".local"):
            aliases.add(address(f"http://{discovery_info.hostname.rstrip('.')}:{discovery_info.port}"))
        if any(e.data.get("host") in aliases for e in self._async_current_entries()):
            return self.async_abort(reason="already_configured")
        # Никогда не отправляем сохранённый токен на адрес из объявления.
        if existing and self._expected_id and not existing.data.get("token"):
            try:
                state = await Client(async_get_clientsession(self.hass), host).state()
            except ApiError:
                pass
            else:
                if state.get("id") == self._expected_id:
                    self._abort_if_unique_id_configured(updates={"host": host})
        self.context["title_placeholders"] = {"host": host}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        host = self._discovered_host
        if user_input is not None:
            return await self._form("confirm", {**user_input, "host": host})
        return await self._form("confirm", None)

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
                state = await Client(async_get_clientsession(self.hass), **data).state()
            except ValueError:
                errors["host"] = "invalid_host"
            except Unauthorized:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                if any(e.data.get("host") == host and e != entry for e in self._async_current_entries()):
                    return self.async_abort(reason="already_configured")
                title = "GyverTwink " + host.removeprefix("http://")
                uid = state.get("id")
                if self._expected_id and uid != self._expected_id:
                    errors["base"] = "wrong_device"
                else:
                    if uid:
                        known = await self.async_set_unique_id(uid, raise_on_progress=False)
                        if known and known != entry:
                            if step != "confirm" or self._expected_id != uid:
                                return self.async_abort(reason="already_configured")
                            entry = known
                    if entry:
                        return self.async_update_reload_and_abort(
                            entry, data=data, title=title, unique_id=uid or host)
                    return self.async_create_entry(title=title, data=data)
        if step == "confirm":
            return self.async_show_form(
                step_id=step, errors=errors,
                description_placeholders={"host": self._discovered_host},
                data_schema=vol.Schema({
                    vol.Optional("token"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                }),
            )
        schema = vol.Schema({
            vol.Required("host", default=host): str,
            vol.Optional("token"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
