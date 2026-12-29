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


def reason(hass, options, native, entry):
    """Classify a candidate using the same policy as live requests."""
    if not labels_ready(hass, options):
        return "policy"
    if not entry or entry.platform == "alexa_label_filter":
        return "policy"
    if entry.disabled_by:
        return "disabled"
    if entry.hidden_by:
        return "hidden"
    device = dr.async_get(hass).async_get(entry.device_id) if entry.device_id else None
    if entry.device_id and (not device or device.disabled_by):
        return "disabled"
    excluded = options.get("exclude")
    if excluded and (
        excluded in entry.labels or (device and excluded in device.labels)
    ):
        return "excluded"
    label = options["label"]
    source = None
    if label in entry.labels:
        source = "label"
    elif (
        options.get("devices")
        and device
        and entry.domain in INHERIT
        and entry.entity_category is None
        and label in device.labels
    ):
        source = "device"
    if options["mode"] == "label":
        return source or "policy"
    eid = entry.entity_id
    if (
        native.explicitly_excluded(eid)
        or entry.domain in native.config["exclude_domains"]
    ):
        return "excluded"
    listed = native.explicitly_included(eid) and native(eid)
    if listed and source:
        return "both" if options["mode"] in ("or", "and") else "policy"
    if options["mode"] == "or":
        return source or ("yaml" if listed else "policy")
    return "policy"


GRANTS = {"label", "device", "yaml", "both"}


def permitted(hass, options, native, state):
    entry = er.async_get(hass).async_get(state.entity_id)
    return reason(hass, options, native, entry) in GRANTS


def candidates(hass, options, native_ids):
    ids = set(native_ids)
    devices = dr.async_get(hass)
    for entry in er.async_get(hass).entities.values():
        if options["label"] in entry.labels or (
            options.get("devices")
            and entry.device_id
            and (device := devices.async_get(entry.device_id))
            and options["label"] in device.labels
        ):
            ids.add(entry.entity_id)
    return ids
