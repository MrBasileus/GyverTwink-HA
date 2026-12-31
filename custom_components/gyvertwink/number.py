"""Интервалы и параметры текущего эффекта."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfElectricCurrent, UnitOfTime

from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    coord = entry.runtime_data
    async_add_entities([
        Setting(coord, "period", "Период смены", "mdi:timer-sync", 255),
        Setting(coord, "offMin", "Выключить через", "mdi:timer-outline", 250),
        Setting(coord, "speed", "Скорость эффекта", "mdi:speedometer"),
        Setting(coord, "scale", "Масштаб эффекта", "mdi:resize"),
        StripSetting(coord, "ledAm", "Количество светодиодов", "mdi:led-strip-variant"),
        StripSetting(coord, "maxMa", "Лимит тока (0 отключает ограничение)", "mdi:current-dc"),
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
    def available(self):
        return super().available and not (
            self.key == "speed" and 50 <= self.coordinator.data["cur"] <= 53
        )

    @property
    def native_value(self):
        data = self.coordinator.data
        return (data if self.is_interval else data["effect"])[self.key]

    async def async_set_native_value(self, value):
        if self.is_interval:
            await self.coordinator.command(("set", {self.key: int(value)}))
        else:
            await self.coordinator.edit_effect(self.key, int(value))


class StripSetting(Entity, NumberEntity):
    """Параметры контроллера с точным вводом без ползунка."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1

    def __init__(self, coordinator, key, name, icon):
        super().__init__(coordinator, key, name)
        self.key = key
        self._attr_icon = icon
        self._attr_native_min_value = 1 if key == "ledAm" else 0
        if key == "maxMa":
            self._attr_native_unit_of_measurement = UnitOfElectricCurrent.MILLIAMPERE

    @property
    def native_max_value(self):
        return self.coordinator.data["ledMax"] if self.key == "ledAm" else 25500

    @property
    def native_value(self):
        return self.coordinator.data[self.key]

    async def async_set_native_value(self, value):
        if not float(value).is_integer() or not self.native_min_value <= value <= self.native_max_value:
            raise ValueError("Введите целое число в допустимом диапазоне")
        await self.coordinator.command(("set", {self.key: int(value)}))
