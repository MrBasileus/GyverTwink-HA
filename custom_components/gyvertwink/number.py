"""Интервалы и параметры текущего эффекта."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime

from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    coord = entry.runtime_data
    async_add_entities([
        Setting(coord, "period", "Период смены", "mdi:timer-sync", 255),
        Setting(coord, "offMin", "Выключить через", "mdi:timer-outline", 250),
        Setting(coord, "speed", "Скорость эффекта", "mdi:speedometer"),
        Setting(coord, "scale", "Масштаб эффекта", "mdi:resize"),
    ])


class Setting(Entity, NumberEntity):
    _attr_native_step = 1
    _attr_native_min_value = 0
    _attr_native_max_value = 255
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, key, name, icon, minutes=None):
        super().__init__(coordinator, key, name)
        self.key = key
        self._attr_icon = icon
        self.is_interval = minutes is not None
        if self.is_interval:
            self._attr_native_min_value = 1
            self._attr_native_max_value = minutes
            self._attr_native_unit_of_measurement = UnitOfTime.MINUTES
            self._attr_mode = NumberMode.BOX

    @property
    def native_value(self):
        data = self.coordinator.data
        return (data if self.is_interval else data["effect"])[self.key]

    async def async_set_native_value(self, value):
        if self.is_interval:
            await self.coordinator.command(("set", {self.key: int(value)}))
        else:
            await self.coordinator.edit_effect(self.key, int(value))
