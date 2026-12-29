"""Live access policy. Never use cached grants."""

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr

# Device inheritance is deliberately narrow; actuators with security implications
# need explicit selection. Garage doors are covers.
INHERIT = {
    "light",
    "switch",
    "fan",
    "sensor",
    "binary_sensor",
    "media_player",
    "climate",
}


def labels_ready(hass, options):
    registry = lr.async_get(hass)
    return bool(
        registry.async_get_label(options["label"])
        and (not options.get("exclude") or registry.async_get_label(options["exclude"]))
    )


def permitted(hass, options, native, state):
    if not labels_ready(hass, options):
        return False
    eid = state.entity_id
    entry = er.async_get(hass).async_get(eid)
    if (
        not entry
        or entry.disabled_by
        or entry.hidden_by
        or entry.platform == "alexa_label_filter"
    ):
        return False
    device = None
    if entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        if not device or device.disabled_by:
            return False
    excluded = options.get("exclude")
    if excluded and (
        excluded in entry.labels or (device and excluded in device.labels)
    ):
        return False
    label = options["label"]
    marked = label in entry.labels or bool(
        options.get("devices")
        and device
        and state.domain in INHERIT
        and entry.entity_category is None
        and label in device.labels
    )
    if options["mode"] == "label":
        return marked
    if (
        native.explicitly_excluded(eid)
        or state.domain in native.config["exclude_domains"]
    ):
        return False
    listed = native.explicitly_included(eid) and native(eid)
    if options["mode"] == "or":
        return marked or listed
    return options["mode"] == "and" and marked and listed
