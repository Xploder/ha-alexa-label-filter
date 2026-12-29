from homeassistant.components.sensor import SensorEntity

from .entity import Diagnostic


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Count(entry, "exposed_entities")])


class Count(Diagnostic, SensorEntity):
    platform_domain = "sensor"

    @property
    def native_value(self):
        return self.runtime.count
