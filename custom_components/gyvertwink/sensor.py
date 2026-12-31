"""Настройки ленты для справки."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory, UnitOfElectricCurrent

from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    coord = entry.runtime_data
    async_add_entities([
        Info(coord, "ledAm", "Количество светодиодов", "mdi:led-strip-variant"),
        Info(coord, "maxMa", "Заданный лимит тока", "mdi:current-dc",
             UnitOfElectricCurrent.MILLIAMPERE),
    ])


class Info(Entity, SensorEntity):
    _attr_entity_registry_visible_default = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key, name, icon, unit=None):
        super().__init__(coordinator, key, name)
        self.key = key
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        return self.coordinator.data[self.key]
