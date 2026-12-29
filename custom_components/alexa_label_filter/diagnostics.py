from homeassistant.const import __version__
from homeassistant.loader import async_get_loaded_integration

from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, entry):
    runtime = entry.runtime_data
    hook = runtime.hook
    return {
        "version": str(async_get_loaded_integration(hass, DOMAIN).version),
        "core": __version__,
        "mode": entry.options["mode"],
        "active": hook.active,
        "healthy": runtime.healthy,
        "compatibility": "incompatible"
        if not hook.active
        else "full"
        if hook.events
        else "filter_only",
        "exposed": runtime.count,
        "excluded": runtime.excluded,
        "unsupported": runtime.unsupported,
        "pending": runtime.sync.pending_count if runtime.sync else 0,
        "orphans": runtime.orphans,
        "history": list(runtime.sync.history) if runtime.sync else [],
        "events": hook.events,
        "sync": runtime.sync.status if runtime.sync else "off",
        "error": hook.error or (runtime.sync.error if runtime.sync else None),
    }
