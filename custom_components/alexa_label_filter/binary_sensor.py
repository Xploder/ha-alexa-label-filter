from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import Diagnostic


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Health(entry, "healthy")])


class Health(Diagnostic, BinarySensorEntity):
    platform_domain = "binary_sensor"

    @property
    def is_on(self):
        return self.runtime.healthy
