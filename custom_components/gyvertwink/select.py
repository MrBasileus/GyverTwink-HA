"""Выбор эффекта без изменения питания."""
from homeassistant.components.select import SelectEntity

from . import Entity
from .effects import options


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Effect(entry.runtime_data, "effect", "Активный эффект")])


class Effect(Entity, SelectEntity):
    _attr_icon = "mdi:string-lights"

    @property
    def options(self):
        return options(self.coordinator.data["count"])

    @property
    def current_option(self):
        return self.options[self.coordinator.data["cur"]]

    async def async_select_option(self, option):
        await self.coordinator.command(("effect", {"n": self.options.index(option), "show": 1}))
