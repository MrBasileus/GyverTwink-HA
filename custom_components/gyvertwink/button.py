"""Переход по избранному."""
from homeassistant.components.button import ButtonEntity
from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Next(entry.runtime_data, "next", "Следующий эффект")])


class Next(Entity, ButtonEntity):
    _attr_icon = "mdi:skip-next"

    async def async_press(self):
        await self.coordinator.command(("next", {}))
