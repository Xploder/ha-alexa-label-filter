"""Manual Alexa label filter."""

import logging

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import CoreState, SupportsResponse, callback
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import start
from homeassistant.helpers.importlib import async_import_module
from homeassistant.helpers.service import async_register_admin_service

from .const import DOMAIN, PLATFORMS
from .exposure import GRANTS, candidates, labels_ready, reason


def issue(hass, key, present, translation_key=None):
    if present:
        ir.async_create_issue(
            hass,
            DOMAIN,
            key,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=translation_key or key,
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, key)


class Runtime:
    def __init__(self, hass, entry, hook):
        self.hass = hass
        self.entry = entry
        self.hook = hook
        self.listeners = set()
        self.timer = None
        self.orphans = 0
        self.count = 0
        self.excluded = 0
        self.unsupported = 0
        self.selected = set()
        self.healthy = False
        self.sync = None

    @callback
    def save_metadata(self, updated, *, reload_pending=False):
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, "overrides": updated}
        )
        if not reload_pending:
            self.hook.apply_metadata(updated)
            self.changed()

    def orphaned(self):
        registry = er.async_get(self.hass)
        return {
            uid: fields
            for uid, fields in self.entry.data.get("overrides", {}).items()
            if not registry.async_get(uid)
        }

    def overview(self):
        registry = er.async_get(self.hass)
        groups: dict[str, list[str]] = {}
        for eid in sorted(
            candidates(self.hass, self.entry.options, self.hook.listed_ids())
        ):
            key = reason(
                self.hass, self.entry.options, self.hook.native, registry.async_get(eid)
            )
            if not self.hook.active:
                key = "policy"
            elif key in GRANTS:
                if not self.hass.states.get(eid):
                    key = "missing"
                elif not self.hook.allowed(eid):
                    key = "unsupported"
            groups.setdefault(key, []).append(eid)
        return groups

    def exposed(self):
        return sorted(
            eid for eid in er.async_get(self.hass).entities if self.hook.allowed(eid)
        )

    @callback
    def refresh(self, *args):
        if self.timer:
            self.timer.cancel()
        self.timer = None
        self.hook.error = None
        try:
            self.orphans = len(self.orphaned())
            if self.orphans:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    "orphans",
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="orphans",
                    translation_placeholders={"count": str(self.orphans)},
                )
            else:
                issue(self.hass, "orphans", False)
            groups = self.overview()
            self.selected = {eid for ids in groups.values() for eid in ids}
            self.count = sum(len(groups.get(key, ())) for key in GRANTS)
            self.unsupported = len(groups.get("unsupported", ()))
            self.excluded = len(self.selected) - self.count - self.unsupported
            self.healthy = (
                self.hook.active
                and labels_ready(self.hass, self.entry.options)
                and not self.hook.error
            )
        except Exception:
            self.count = self.excluded = self.unsupported = 0
            self.healthy = False
            self.hook.error = "registry"
        issue(self.hass, "policy", not self.healthy)
        issue(
            self.hass,
            "events",
            self.entry.options["auto"] and not (self.sync and self.hook.events),
        )
        self.notify()

    @callback
    def notify(self):
        for listener in tuple(self.listeners):
            listener()

    @callback
    def changed(self, event=None):
        if getattr(event, "event_type", None) == er.EVENT_ENTITY_REGISTRY_UPDATED:
            if (
                {
                    "aliases",
                    "name",
                    "original_name",
                    "device_id",
                    "next_name_part",
                }.intersection(event.data.get("changes", {}))
                or event.data.get("old_entity_id")
                or event.data.get("action")
                in (
                    "create",
                    "remove",
                )
            ):
                self.hook.apply_metadata(self.entry.data.get("overrides", {}))
            if (old := event.data.get("old_entity_id")) and (
                old in self.selected or old in self.hook.yaml
            ):
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    "renamed",
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="renamed",
                    translation_placeholders={
                        "old": old,
                        "new": event.data["entity_id"],
                    },
                )

        elif getattr(event, "event_type", None) == dr.EVENT_DEVICE_REGISTRY_UPDATED:
            self.hook.apply_metadata(self.entry.data.get("overrides", {}))
        if not self.timer:
            self.timer = self.hass.loop.call_later(0.5, self.refresh)
        if self.sync and self.hass.state is CoreState.running:
            self.sync.schedule()

    def close(self):
        if self.timer:
            self.timer.cancel()
        self.hook.close()


async def async_setup_entry(hass, entry):
    try:
        compat = await async_import_module(hass, f"{__package__}.compatibility")
    except ImportError as exc:
        issue(hass, "incompatible", True)
        raise ConfigEntryError("Alexa API unavailable") from exc
    try:
        hook = compat.Hook(hass, entry.options)
    except compat.UnsafeFilter as exc:
        reason = str(exc)
        issue(hass, "fallback", True, reason)
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key=reason
        ) from None
    except Exception:
        issue(hass, "incompatible", True)
        raise ConfigEntryNotReady("Manual Alexa view missing or incompatible") from None
    for key in ("fallback", "incompatible"):
        issue(hass, key, False)
    runtime = entry.runtime_data = Runtime(hass, entry, hook)
    entry.async_on_unload(runtime.close)
    hook.apply_metadata(entry.data.get("overrides", {}))
    if entry.options["auto"]:
        try:
            sync = await async_import_module(hass, f"{__package__}.sync")

            runtime.sync = sync.Sync(runtime)
            entry.async_on_unload(runtime.sync.cancel)
        except Exception:
            runtime.sync = None
    for event in (
        er.EVENT_ENTITY_REGISTRY_UPDATED,
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        lr.EVENT_LABEL_REGISTRY_UPDATED,
    ):
        entry.async_on_unload(hass.bus.async_listen(event, runtime.changed))

    @callback
    def availability(data):
        if data["entity_id"] not in runtime.selected and not (
            runtime.sync and data["entity_id"] in runtime.sync.seen
        ):
            return False

        def ready(state):
            return (
                state is not None
                and state.state not in ("unknown", "unavailable")
                and not state.attributes.get("restored")
            )

        return (
            ready(data.get("old_state")) != ready(data.get("new_state"))
            or data.get("new_state") is None
            or data.get("old_state") is None
        )

    entry.async_on_unload(
        hass.bus.async_listen(
            EVENT_STATE_CHANGED, runtime.changed, event_filter=availability
        )
    )
    entry.async_on_unload(start.async_at_started(hass, runtime.changed))
    runtime.refresh()
    if entry.options["diagnostics"]:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def setup_dashboard(hass):
        if "frontend" not in hass.config.components or not hook.active:
            return
        try:
            dashboard = await async_import_module(hass, f"{__package__}.dashboard")
            await dashboard.async_register(hass, entry)
        except Exception:
            logging.getLogger(__name__).exception("Could not register Alexa dashboard")

    if "frontend" in hass.config.components:
        await setup_dashboard(hass)
    else:
        entry.async_on_unload(start.async_at_started(hass, setup_dashboard))

    async def handle(call):
        if call.service == "list_exposed":
            return {"entities": runtime.exposed()}
        runtime.refresh()
        if call.service == "sync" and runtime.sync:
            runtime.sync.schedule(0)

    for name in ("sync", "refresh", "list_exposed"):
        async_register_admin_service(
            hass,
            DOMAIN,
            name,
            handle,
            supports_response=SupportsResponse.ONLY
            if name == "list_exposed"
            else SupportsResponse.NONE,
        )
        entry.async_on_unload(
            lambda name=name: hass.services.async_remove(DOMAIN, name)
        )
    return True


async def async_unload_entry(hass, entry):
    if entry.options[
        "diagnostics"
    ] and not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    if entry.runtime_data.sync:
        await entry.runtime_data.sync.stop()
    for key in ("policy", "events", "orphans"):
        issue(hass, key, False)
    return True


async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
    for key in ("policy", "events", "fallback", "incompatible", "renamed", "orphans"):
        issue(hass, key, False)
