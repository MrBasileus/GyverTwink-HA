"""Период автосмены в минутах."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Period(entry.runtime_data, "period", "Период смены")])


class Period(Entity, NumberEntity):
    _attr_native_min_value = 1
    _attr_native_max_value = 255
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    @property
    def native_value(self):
        return self.coordinator.data["period"]

    async def async_set_native_value(self, value):
        await self.coordinator.command(("set", {"period": int(value)}))
