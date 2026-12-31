"""Автосмена и случайный порядок."""
from homeassistant.components.switch import SwitchEntity
from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Mode(entry.runtime_data, key, name)
                        for key, name in (("auto", "Автосмена"), ("rnd", "Случайный порядок"))])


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
