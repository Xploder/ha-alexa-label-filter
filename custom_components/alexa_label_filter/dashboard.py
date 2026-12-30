"""Admin-only sidebar panel using Home Assistant's authenticated WebSocket."""

import hashlib
import json
from pathlib import Path

import probatio as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_loaded_integration

from .aliases import aliases, resolve
from .const import DOMAIN
from .exposure import GRANTS

PANEL = "alexa-label-filter"
MODULE = f"/{PANEL}/dashboard.js"
READY = f"{DOMAIN}_dashboard_ready"


async def async_register(hass, entry):
    if frontend.async_panel_exists(hass, PANEL):
        raise ValueError("Panel path already in use")
    if not hass.data.get(READY):
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    MODULE, str(Path(__file__).with_name("dashboard.js")), False
                )
            ]
        )
        websocket_api.async_register_command(hass, ws_list)
        websocket_api.async_register_command(hass, ws_update)
        hass.data[READY] = True
    version = async_get_loaded_integration(hass, DOMAIN).version
    await panel_custom.async_register_panel(
        hass,
        PANEL,
        PANEL,
        sidebar_title="Alexa Label Filter",
        sidebar_icon="mdi:tag-text-outline",
        module_url=f"{MODULE}?v={version}",
        require_admin=True,
    )
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL))


def runtime_for(hass):
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and entry.runtime_data.hook.active:
            return entry.runtime_data
    return None


def delivery(sync, eid):
    if sync is None:
        return "off"
    if not sync.safe(eid):
        return "waiting"
    if sync.known is None:
        return "unknown"
    try:
        return "sent" if sync.known.get(eid) == sync.signature(eid) else "pending"
    except Exception:
        return "failed"


def row(runtime, eid, reason):
    hass = runtime.hass
    entry = er.async_get(hass).async_get(eid)
    device = (
        dr.async_get(hass).async_get(entry.device_id)
        if entry and entry.device_id
        else None
    )
    area_id = (entry and entry.area_id) or (device and device.area_id)
    area = ar.async_get(hass).async_get_area(area_id) if area_id else None
    state = hass.states.get(eid)
    item = {
        "id": eid,
        "entity": state.name if state else eid,
        "room": area.name if area else "",
        "reason": reason,
        "exposed": reason in GRANTS,
        "aliases": [],
        "status": "blocked",
    }
    if not item["exposed"] or not entry:
        return item
    hook = runtime.hook
    fields = runtime.entry.data.get("overrides", {}).get(entry.id, {})
    yaml = hook.yaml.get(eid, {})
    pairs = aliases(hass, entry)
    info = hook.describe(eid)
    item.update(
        name=info["name"],
        categories=info["categories"],
        source=resolve(hass, entry, fields, yaml)[1],
        aliases=[
            {"name": text, "default": raw is er.COMPUTED_NAME} for raw, text in pairs
        ],
        yaml_name=yaml.get("name"),
        yaml_category=hook.category_text(yaml.get("display_categories")),
    )
    # Compare the displayed metadata and registry identity, excluding transient delivery state.
    item["revision"] = hashlib.sha256(
        json.dumps([entry.id, fields, item], sort_keys=True).encode()
    ).hexdigest()
    item["status"] = delivery(runtime.sync, eid)
    return item


def snapshot(runtime):
    rows = []
    names: dict[str, list] = {}
    sync = runtime.sync
    groups = runtime.overview()
    reasons = {eid: reason for reason, ids in groups.items() for eid in ids}
    removals = set(sync.removals()) if sync else set()
    for eid in removals:
        reasons.setdefault(eid, "policy")
    for eid, reason in reasons.items():
        item = row(runtime, eid, reason)
        if eid in removals:
            item["status"] = "removed"
        rows.append(item)
        if item["exposed"]:
            names.setdefault(" ".join(item["name"].casefold().split()), []).append(item)
    for group in names.values():
        if len(group) > 1:
            for item in group:
                item["duplicate"] = True
    return {
        "rows": rows,
        "categories": runtime.hook.categories(),
        "sync": sync.status if sync else "off",
        "pending": sum(item["status"] in ("pending", "removed") for item in rows),
        "healthy": runtime.healthy,
        "last": sync.last_sync.isoformat() if sync and sync.last_sync else None,
    }


@websocket_api.websocket_command({"type": f"{DOMAIN}/dashboard"})
@websocket_api.require_admin
def ws_list(hass, connection, msg):
    if not (runtime := runtime_for(hass)):
        connection.send_error(msg["id"], "unavailable", "Integration unavailable")
        return
    connection.send_result(msg["id"], snapshot(runtime))


def update(runtime, msg):
    selection = msg["selection"]
    category = msg.get("category")
    source = msg.get("source", "keep")
    if not selection or (
        category is not None
        and category != ""
        and category not in runtime.hook.categories()
    ):
        return "invalid"
    if len(selection) > 1 and (source != "keep" or not category):
        return "invalid"
    if source == "custom" and not runtime.hook.valid_name(msg.get("name", "").strip()):
        return "bad_name"
    updated = dict(runtime.entry.data.get("overrides", {}))
    registry = er.async_get(runtime.hass)
    groups = runtime.overview()
    reasons = {eid: key for key, ids in groups.items() if key in GRANTS for eid in ids}
    for eid, revision in selection.items():
        if (
            eid not in reasons
            or row(runtime, eid, reasons[eid]).get("revision") != revision
        ):
            return "changed"
        uid = registry.entities[eid].id
        fields = updated.get(uid, {}).copy()
        if category is not None:
            fields.pop("display_categories", None)
            if category:
                fields["display_categories"] = category
        if source != "keep":
            for key in ("name", "alias_mode", "alias"):
                fields.pop(key, None)
            if source == "custom":
                fields["name"] = msg["name"].strip()
            elif source == "first":
                fields["alias_mode"] = "first"
            elif source == "selected":
                pairs = aliases(runtime.hass, registry.entities[eid])
                index = msg.get("index", -1)
                if not 0 <= index < len(pairs):
                    return "invalid"
                raw, text = pairs[index]
                if raw is er.COMPUTED_NAME:
                    fields["alias_mode"] = "computed"
                else:
                    fields.update(alias_mode="selected", alias=text)
        if fields:
            updated[uid] = fields
        else:
            updated.pop(uid, None)
    runtime.save_metadata(updated)
    return None


@websocket_api.websocket_command(
    {
        "type": f"{DOMAIN}/dashboard/update",
        vol.Required("selection"): {str: str},
        vol.Optional("category"): str,
        vol.Optional("source"): vol.In(["keep", "auto", "custom", "first", "selected"]),
        vol.Optional("name"): str,
        vol.Optional("index"): int,
    }
)
@websocket_api.require_admin
def ws_update(hass, connection, msg):
    if not (runtime := runtime_for(hass)):
        connection.send_error(msg["id"], "unavailable", "Integration unavailable")
        return
    if error := update(runtime, msg):
        connection.send_error(msg["id"], error, "Review the selected devices")
        return
    connection.send_result(msg["id"], True)
