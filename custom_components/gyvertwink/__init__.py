"""Управление гирляндой по локальной сети. Интеграцию разработал OpenAI Codex по заданиям MrBasileus."""
import asyncio
from datetime import timedelta
import logging

from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed

from .api import Client, ApiError, Unauthorized

DOMAIN = "gyvertwink"
PLATFORMS = ["light", "switch", "button", "number", "scene", "select", "sensor"]


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, logging.getLogger(__name__), name=DOMAIN,
                         config_entry=entry, update_interval=timedelta(seconds=10),
                         always_update=False)
        self.client = Client(async_get_clientsession(hass), **entry.data)
        self.lock = asyncio.Lock()

    async def _read(self):
        state = await self.client.state()
        # После OTA привязываем уже настроенную запись к идентификатору платы.
        entry = self.config_entry
        if (uid := state.get("id")) and uid != entry.unique_id:
            if entry.unique_id not in (None, entry.data["host"]):
                raise ApiError("Другая гирлянда по этому адресу")
            known = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, uid)
            if known and known != entry:
                raise ApiError("Гирлянда уже настроена")
            self.hass.config_entries.async_update_entry(entry, unique_id=uid)
        effect = await self.client.request(f"effect?n={state['cur']}")
        if effect.get("n") != state["cur"]:
            raise ApiError
        state["effect"] = {key: effect[key] for key in ("fav", "speed", "scale")}
        saved = await self.client.request("scenes")
        state["scenes"] = {s["i"]: s["name"] for s in saved["scenes"]}
        return state

    async def _async_update_data(self):
        async with self.lock:
            try:
                return await self._read()
            except Unauthorized as err:
                raise ConfigEntryAuthFailed from err
            except (ApiError, KeyError, TypeError) as err:
                raise UpdateFailed("GyverTwink unavailable") from err

    async def edit_effect(self, key, value):
        target = self.data["cur"]
        await self.command(("effect", {"n": target, key: value}), target=target)

    async def command(self, *commands, target=None):
        async with self.lock:
            try:
                if target is not None and (await self.client.state())["cur"] != target:
                    self.async_set_updated_data(await self._read())
                    raise HomeAssistantError("Эффект сменился. Проверьте выбор и повторите.")
                for path, data in commands:
                    await self.client.request(path, data)
                self.async_set_updated_data(await self._read())
            except (ApiError, KeyError, TypeError) as err:
                raise HomeAssistantError("GyverTwink не подтвердил команду") from err


class Entity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, name):
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title,
            model="GyverTwink UkWood", sw_version=coordinator.data["fw"],
            configuration_url=coordinator.client.host,
        )


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass, entry):
    """Сохранить прежние датчики для автоматизаций, скрыв дубли в интерфейсе."""
    if entry.version != 1:
        return False
    if entry.minor_version < 2:
        registry = er.async_get(hass)
        for key in ("ledAm", "maxMa"):
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
            if entity_id and not registry.async_get(entity_id).hidden:
                registry.async_update_entity(entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
        hass.config_entries.async_update_entry(entry, minor_version=2)
    return True
