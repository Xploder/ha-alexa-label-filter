"""All private Alexa coupling lives here."""

import inspect
from annotationlib import Format

from homeassistant.components.alexa import ALEXA_ENTITY_SCHEMA
from homeassistant.components.alexa import smart_home as sh
from homeassistant.components.alexa import state_report as reports
from homeassistant.components.alexa.entities import (
    ENTITY_ADAPTERS,
    TRANSLATION_TABLE,
    DisplayCategory,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entityfilter import EntityFilter

from .aliases import resolve
from .exposure import permitted

# Probe the installed Core schema without changing stored overrides or backups.
_LIST_CATEGORIES = isinstance(
    ALEXA_ENTITY_SCHEMA({"display_categories": "LIGHT"})["display_categories"], list
)


class UnsafeFilter(ValueError):
    """Native fallback cannot be accepted."""


def checked_filter(config, mode):
    """Check the active Core filter without installing or modifying a hook."""
    native = config._config["filter"]
    if type(native) is not EntityFilter or native.empty_filter:
        raise UnsafeFilter("empty_filter")
    rules = {k: v for k, v in native.config.items() if v}
    if mode == "label":
        if rules != {"exclude_entity_globs": ["*.*"]}:
            raise UnsafeFilter("need_deny")
        return native
    if mode not in ("and", "or"):
        raise UnsafeFilter("invalid_mode")
    if "include_domains" in rules:
        raise UnsafeFilter("domain_grants")
    if rules.keys() - {"include_entities", "exclude_entities"}:
        raise UnsafeFilter("unsupported_rules")
    if not rules.get("include_entities"):
        raise UnsafeFilter("need_list")
    if set(rules["include_entities"]).intersection(rules.get("exclude_entities", [])):
        raise UnsafeFilter("overlap")
    return native


def locate(hass):
    (route,) = (
        r
        for r in hass.http.app.router.routes()
        if r.method == "POST" and r.resource.canonical == sh.SmartHomeView.url
    )
    captured = inspect.getclosurevars(route.handler).nonlocals
    view = captured["view"]
    if type(view) is not sh.SmartHomeView or captured["handler"] != view.post:
        raise ValueError
    config = view.smart_home_config
    if type(config) is not sh.AlexaConfig or config.hass is not hass:
        raise ValueError
    return config


class Hook:
    error = None

    def __init__(self, hass, options):
        self.hass = hass
        self.options = options
        config = self.config = locate(hass)
        original = self.original = config.should_expose
        if (
            "should_expose" in vars(config)
            or inspect.iscoroutinefunction(original)
            or original.__module__ != sh.__name__
            or original.__qualname__ != "AlexaConfig.should_expose"
            or original.__code__.co_filename != sh.__file__
            or list(inspect.signature(original, follow_wrapped=False).parameters)
            != ["entity_id"]
        ):
            raise ValueError
        inspect.signature(original).bind("light.test")
        self.native = checked_filter(config, options["mode"])
        if options["mode"] == "label" and original("switch.alexa_label_filter_probe"):
            raise UnsafeFilter("deny_failed")
        self.original_config = config._config
        self.yaml = config.entity_config
        self.overlay = dict(self.original_config)
        self.callback = self.allowed
        config._config = self.overlay
        config.should_expose = self.callback

    @property
    def active(self):
        return (
            self.config.should_expose is self.callback
            and self.config._config is self.overlay
        )

    def close(self):
        if self.config.should_expose is self.callback:
            del self.config.should_expose
        if self.config._config is self.overlay:
            self.config._config = self.original_config

    @staticmethod
    def category_text(value):
        """Format native YAML categories for the single-category editor."""
        return ", ".join(value) if isinstance(value, list) else value

    @staticmethod
    def categories():
        return sorted(
            {
                value
                for key, value in vars(DisplayCategory).items()
                if key.isupper() and isinstance(value, str)
            }
        )

    @staticmethod
    def valid_name(name):
        return (
            0 < len(name) <= 128
            and name.isprintable()
            and name.translate(TRANSLATION_TABLE) == name
        )

    def apply_metadata(self, overrides):
        registry = er.async_get(self.hass)
        merged = dict(self.yaml)
        for uid, fields in overrides.items():
            if (entry := registry.async_get(uid)) and entry.id == uid:
                eid = entry.entity_id
                yaml = merged.get(eid, {})
                values = dict(yaml)
                if "display_categories" in fields:
                    category = fields["display_categories"]
                    values["display_categories"] = (
                        [category] if _LIST_CATEGORIES else category
                    )
                name, _ = resolve(self.hass, entry, fields, yaml)
                if name is None:
                    values.pop("name", None)
                else:
                    values["name"] = name
                merged[eid] = values
        self.overlay["entity_config"] = merged

    def importable(self, overrides):
        result = {}
        missing = []
        registry = er.async_get(self.hass)
        for eid, fields in self.yaml.items():
            if not fields.get("name") and not fields.get("display_categories"):
                continue
            if not (entry := registry.async_get(eid)):
                missing.append(eid)
                continue
            additions = {
                k: fields[k]
                for k in ("name", "display_categories")
                if fields.get(k)
                and k not in overrides.get(entry.id, {})
                and not (k == "name" and "alias_mode" in overrides.get(entry.id, {}))
            }
            category = additions.get("display_categories")
            if isinstance(category, list):
                if len(category) == 1:
                    additions["display_categories"] = str(category[0])
                else:
                    # Keep all native categories in YAML, even when importing a name.
                    del additions["display_categories"]
                    missing.append(eid)
            if additions:
                result[eid] = (entry.id, additions)
        return result, sorted(missing)

    def describe(self, eid):
        entity = self.adapter(eid)
        if entity is None:
            return None
        return {
            "name": entity.friendly_name(),
            "categories": entity.display_categories() or [],
        }

    def device_details(self, eid):
        """Show only discovery fields relevant to the editor."""
        entity = self.adapter(eid)
        if entity is None:
            return {
                "endpoint": "—",
                "capabilities": "—",
                "readable": "—",
                "reported": "—",
            }
        payload = entity.serialize_discovery()
        capabilities = set()
        readable = set()
        reported = set()
        for cap in payload["capabilities"]:
            interface = cap["interface"]
            if instance := cap.get("instance"):
                interface += f" ({instance})"
            capabilities.add(interface)
            properties = cap.get("properties", {})
            names = {value["name"] for value in properties.get("supported", [])}
            if properties.get("retrievable"):
                readable.update(names)
            if properties.get("proactivelyReported"):
                reported.update(names)
        return {
            "endpoint": payload["endpointId"],
            "capabilities": ", ".join(sorted(capabilities)) or "—",
            "readable": ", ".join(sorted(readable)) or "—",
            "reported": ", ".join(sorted(reported)) or "—",
        }

    def adapter(self, eid, options=None):
        state = self.hass.states.get(eid)
        if (
            not self.active
            or not state
            or state.entity_id != eid
            or state.domain not in ENTITY_ADAPTERS
            or not permitted(self.hass, options or self.options, self.native, state)
        ):
            return None
        entity = ENTITY_ADAPTERS[state.domain](self.hass, self.config, state)
        if any(
            self.config.locale in interface.supported_locales
            for interface in entity.interfaces()
        ):
            return entity
        return None

    def allowed(self, entity_id: str) -> bool:
        try:
            return self.adapter(entity_id) is not None
        except Exception:
            self.error = "policy"
            return False

    @staticmethod
    def sender_ready(name):
        sender = getattr(reports, name, None)
        if not inspect.iscoroutinefunction(sender):
            return False
        inspect.signature(sender, annotation_format=Format.STRING).bind(None, None, [])
        return True

    @property
    def events(self):
        try:
            return bool(
                self.config.should_report_state
                and self.config.endpoint
                and all(
                    self.sender_ready(name)
                    for name in (
                        "async_send_add_or_update_message",
                        "async_send_delete_message",
                    )
                )
            )
        except Exception:
            return False

    async def send(self, ids, delete, still_current):
        if not self.events or not await self.config.async_get_access_token():
            return 403
        if not self.active or not still_current():
            return 409
        sender = (
            reports.async_send_delete_message
            if delete
            else reports.async_send_add_or_update_message
        )
        response = await sender(self.hass, self.config, ids)
        retry = response.headers.get("Retry-After")
        self.retry_after = (
            int(retry) if isinstance(retry, str) and retry.isdecimal() else 0
        )
        response.release()
        if response.status == 401:
            self.config.async_invalidate_access_token()
        return response.status

    def listed_ids(self):
        return set(self.native.config["include_entities"])
