"""Яркость и выбор эффекта в стандартной карточке света."""
from homeassistant.components.light import (
    ATTR_BRIGHTNESS, ATTR_EFFECT, ColorMode, LightEntity, LightEntityFeature,
)
from homeassistant.exceptions import HomeAssistantError

from . import Entity

from .effects import options


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([TwinkLight(entry.runtime_data, "light", None)])


class TwinkLight(Entity, LightEntity):
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_features = LightEntityFeature.EFFECT

    @property
    def is_on(self):
        return bool(self.coordinator.data["power"])

    @property
    def brightness(self):
        return self.coordinator.data["bright"]

    @property
    def effect_list(self):
        return options(self.coordinator.data["count"])

    @property
    def effect(self):
        return self.effect_list[self.coordinator.data["cur"]]

    async def async_turn_on(self, **kwargs):
        params = {"power": 1}
        if ATTR_BRIGHTNESS in kwargs:
            params["bright"] = kwargs[ATTR_BRIGHTNESS]
        commands = []
        if ATTR_EFFECT in kwargs:
            if kwargs[ATTR_EFFECT] not in self.effect_list:
                raise HomeAssistantError("Неизвестный эффект")
            commands.append(("effect", {"n": self.effect_list.index(kwargs[ATTR_EFFECT]), "show": 1}))
        await self.coordinator.command(*commands, ("set", params))

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command(("set", {"power": 0}))
