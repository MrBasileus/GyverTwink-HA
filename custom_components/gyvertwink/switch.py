"""Режимы показа, таймер и избранное."""
from homeassistant.components.switch import SwitchEntity
from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    coord = entry.runtime_data
    async_add_entities([
        Mode(coord, "auto", "Автосмена"),
        Mode(coord, "rnd", "Случайный порядок"),
        Mode(coord, "offOn", "Таймер выключения"),
        Favorite(coord, "fav", "Текущий эффект в избранном"),
    ])


class Mode(Entity, SwitchEntity):
    def __init__(self, coordinator, key, name):
        super().__init__(coordinator, key, name)
        self.key = key

    @property
    def is_on(self):
        return bool(self.coordinator.data[self.key])

    async def async_turn_on(self, **kwargs):
        await self.coordinator.command(("set", {self.key: 1}))

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command(("set", {self.key: 0}))


class Favorite(Entity, SwitchEntity):
    _attr_icon = "mdi:star"

    @property
    def is_on(self):
        return bool(self.coordinator.data["effect"]["fav"])

    async def async_turn_on(self, **kwargs):
        await self.coordinator.edit_effect("fav", 1)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.edit_effect("fav", 0)
