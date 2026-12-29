"""Local checks and opt-in Alexa updates."""

from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import Diagnostic


async def async_setup_entry(hass, entry, async_add_entities):
    keys = ["refresh"]
    if entry.runtime_data.sync:
        keys.extend(["sync", "resend"])
    async_add_entities([Action(entry, key) for key in keys])


class Action(Diagnostic, ButtonEntity):
    platform_domain = "button"
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self):
        self.runtime.refresh()
        if self.key != "refresh" and self.runtime.sync:
            self.runtime.sync.schedule(0, force=self.key == "resend")
