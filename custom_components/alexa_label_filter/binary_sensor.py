from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import Diagnostic


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Health(entry, "healthy"), Health(entry, "events_available")])


class Health(Diagnostic, BinarySensorEntity):
    platform_domain = "binary_sensor"

    @property
    def is_on(self):
        return (
            self.runtime.healthy if self.key == "healthy" else self.runtime.hook.events
        )
