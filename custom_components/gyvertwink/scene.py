"""Сцены привязаны к номерам слотов в памяти контроллера."""
from homeassistant.components.scene import Scene
from homeassistant.core import callback
from . import Entity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    known = set()

    @callback
    def add_scenes():
        new = coordinator.data["scenes"].keys() - known
        if new:
            known.update(new)
            async_add_entities([SavedScene(coordinator, slot) for slot in sorted(new)])

    add_scenes()
    entry.async_on_unload(coordinator.async_add_listener(add_scenes))


class SavedScene(Entity, Scene):
    def __init__(self, coordinator, slot):
        super().__init__(coordinator, f"scene_{slot}", coordinator.data["scenes"][slot])
        self.slot = slot

    @property
    def available(self):
        return super().available and self.slot in self.coordinator.data["scenes"]

    @property
    def name(self):
        return self.coordinator.data["scenes"].get(self.slot, self._attr_name)

    async def async_activate(self, **kwargs):
        await self.coordinator.command(("scenes/load", {"slot": self.slot}))
