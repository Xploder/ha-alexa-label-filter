"""Single entry with reloadable options."""

import probatio as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import selector as s
from homeassistant.helpers.importlib import async_import_module

from .const import DOMAIN
from .exposure import GRANTS, labels_ready


def form(flow, step, values, error=None):
    registry = lr.async_get(flow.hass)
    default = registry.async_get_label_by_name("Alexa")
    suggested = {"label": default.label_id} if default else {}
    suggested.update(values)
    # Send display names with the stored IDs, even before the frontend loads labels.
    choices: list[s.SelectOptionDict] = [
        {"value": label.label_id, "label": label.name}
        for label in sorted(
            registry.async_list_labels(), key=lambda item: item.name.casefold()
        )
    ]

    def label_field(key):
        if not choices or (
            suggested.get(key) and not registry.async_get_label(suggested[key])
        ):
            # Keep deleted IDs visible for correction. Never silently drop an exclusion.
            return s.LabelSelector()
        return s.SelectSelector(
            {"options": choices, "mode": s.SelectSelectorMode.DROPDOWN}
        )

    schema = vol.Schema(
        {
            **(
                {
                    vol.Optional("manage"): s.SelectSelector(
                        {
                            "options": ["edit", "import_yaml", "overview", "deletions"],
                            "mode": s.SelectSelectorMode.DROPDOWN,
                            "translation_key": "manage",
                        }
                    )
                }
                if step == "init" and hasattr(flow.config_entry, "runtime_data")
                else {}
            ),
            vol.Required("label"): label_field("label"),
            vol.Optional("exclude"): label_field("exclude"),
            vol.Required("mode", default="label"): s.SelectSelector(
                {"options": ["label", "or", "and"], "translation_key": "mode"}
            ),
            vol.Required("devices", default=False): s.BooleanSelector(),
            vol.Required("auto", default=False): s.BooleanSelector(),
            vol.Required("delay", default=5): s.NumberSelector(
                {"min": 1, "max": 120, "step": 1, "unit_of_measurement": "s"}
            ),
            vol.Required("protect", default=True): s.BooleanSelector(),
            vol.Required("diagnostics", default=True): s.BooleanSelector(),
            **(
                {vol.Optional("migrate", default=False): s.BooleanSelector()}
                if step == "init" and values.get("mode") == "or"
                else {}
            ),
        }
    )
    return flow.async_show_form(
        step_id=step,
        data_schema=flow.add_suggested_values_to_schema(schema, suggested),
        errors={"base": error} if error else {},
    )


async def validation_error(hass, data):
    if not labels_ready(hass, data) or data["label"] == data.get("exclude"):
        return "invalid"
    try:
        compat = await async_import_module(hass, f"{__package__}.compatibility")
        config = compat.locate(hass)
    except ImportError, AttributeError, KeyError, TypeError, ValueError:
        # Setup handles late startup and reports incompatible Core versions.
        return None
    try:
        compat.checked_filter(config, data["mode"])
    except compat.UnsafeFilter as exc:
        return str(exc)
    return None


class Flow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        error = (
            await validation_error(self.hass, user_input)
            if user_input is not None
            else None
        )
        if user_input is not None and not error:
            return self.async_create_entry(
                title="Alexa Label Filter", data={}, options=user_input
            )
        return form(self, "user", user_input or {}, error)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Options()


class Options(OptionsFlowWithReload):
    candidates: dict
    removals: tuple

    async def async_step_init(self, user_input=None):
        if user_input and (action := user_input.pop("manage", None)):
            self.runtime = self.config_entry.runtime_data
            self.overrides = dict(self.config_entry.data.get("overrides", {}))
            return await {
                "edit": self.async_step_choose,
                "import_yaml": self.async_step_import_yaml,
                "overview": self.async_step_overview,
                "deletions": self.async_step_deletions,
            }[action]()

        error = (
            await validation_error(self.hass, user_input)
            if user_input is not None
            else None
        )
        if user_input is not None and not error:
            if user_input.pop("migrate", False):
                if (
                    user_input != dict(self.config_entry.options)
                    or user_input["mode"] != "or"
                    or user_input["auto"]
                ):
                    return self.async_abort(reason="changed")
                self.saved = user_input
                self.preview = self.snapshot()
                return await self.async_step_confirm()
            return self.async_create_entry(title="", data=user_input)
        return form(
            self,
            "init",
            user_input or self.config_entry.options,
            error,
        )

    def snapshot(self):
        runtime = self.config_entry.runtime_data
        registry = er.async_get(self.hass)
        before = runtime.exposed()
        native = runtime.hook.listed_ids()
        missing = {
            eid: registry.entities[eid].id
            for eid in before
            if eid in native
            and self.saved["label"] not in registry.entities[eid].labels
        }
        return before, sorted(native), missing

    async def async_step_confirm(self, user_input=None):
        before, native, missing = self.preview
        if not user_input:
            return self.async_show_form(
                step_id="confirm",
                data_schema=vol.Schema(
                    {vol.Required("confirm", default=False): s.BooleanSelector()}
                ),
                description_placeholders={
                    "native": ", ".join(native) or "—",
                    "add": ", ".join(missing) or "—",
                    "after": ", ".join(before) or "—",
                },
            )
        if (
            not user_input["confirm"]
            or dict(self.config_entry.options) != self.saved
            or self.preview != self.snapshot()
        ):
            return self.async_abort(reason="changed")
        registry = er.async_get(self.hass)
        for eid in missing:
            registry.async_update_entity(
                eid, labels=registry.entities[eid].labels | {self.saved["label"]}
            )
        return self.async_create_entry(title="", data=self.saved)

    def current(self):
        return (
            self.runtime is not None
            and self.runtime.hook.active
            and self.runtime is getattr(self.config_entry, "runtime_data", None)
            and self.overrides == self.config_entry.data.get("overrides", {})
        )

    def save_metadata(self, updated):
        entry = self.config_entry
        self.hass.config_entries.async_update_entry(
            entry, data={**entry.data, "overrides": updated}
        )
        self.runtime.hook.apply_metadata(updated)
        self.runtime.changed()
        return self.async_create_entry(title="", data=dict(entry.options))

    async def async_step_choose(self, user_input=None):
        if user_input is not None:
            self.eid = user_input["entity"]
            if self.current() and (
                entry := er.async_get(self.hass).async_get(self.eid)
            ):
                self.uid = entry.id
                return await self.async_step_edit()
            return self.async_abort(reason="changed")
        ids = sorted(
            set(self.runtime.exposed())
            | {
                e.entity_id
                for e in er.async_get(self.hass).entities.values()
                if e.id in self.overrides
            }
        )
        if not ids:
            return self.async_abort(reason="empty")
        return self.async_show_form(
            step_id="choose",
            data_schema=vol.Schema(
                {
                    vol.Required("entity"): s.SelectSelector(
                        {"options": ids, "mode": s.SelectSelectorMode.DROPDOWN}
                    )
                }
            ),
        )

    async def async_step_edit(self, user_input=None):
        entry = er.async_get(self.hass).async_get(self.eid)
        if not self.current() or not entry or entry.id != self.uid:
            return self.async_abort(reason="changed")
        hook = self.runtime.hook
        saved = self.overrides.get(self.uid, {})
        yaml = hook.yaml.get(self.eid, {})
        if user_input is not None:
            fields = {}
            name = user_input.get("name", "").strip()
            if name:
                fields["name"] = name
            if category := user_input.get("display_categories"):
                fields["display_categories"] = category
            if user_input.get("reset"):
                fields = {}
            if (
                not fields.get("name")
                or hook.valid_name(name)
                or name == saved.get("name")
            ):
                updated = self.overrides.copy()
                if fields:
                    updated[self.uid] = fields
                else:
                    updated.pop(self.uid, None)
                return self.save_metadata(updated)
        categories = hook.categories()
        if (existing := saved.get("display_categories")) and existing not in categories:
            categories.append(existing)
        schema = vol.Schema(
            {
                vol.Optional("name"): s.TextSelector(),
                vol.Optional("display_categories"): s.SelectSelector(
                    {"options": categories, "mode": s.SelectSelectorMode.DROPDOWN}
                ),
                vol.Optional("reset", default=False): s.BooleanSelector(),
            }
        )
        info = hook.describe(self.eid) or {}
        return self.async_show_form(
            step_id="edit",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input if user_input is not None else saved
            ),
            errors={"name": "bad_name"} if user_input is not None else {},
            description_placeholders={
                "entity": self.eid,
                "name": safe_text(info.get("name", "—")),
                "category": ", ".join(info.get("categories", [])) or "—",
                "yaml_name": safe_text(yaml.get("name", "—")),
                "yaml_category": yaml.get("display_categories", "—"),
            },
        )

    async def async_step_import_yaml(self, user_input=None):
        if not self.current():
            return self.async_abort(reason="changed")
        candidates, missing = self.runtime.hook.importable(self.overrides)
        skipped = ", ".join(missing) or "—"
        if user_input is not None:
            if not user_input["confirm"] or candidates != self.candidates:
                return self.async_abort(reason="changed")
            updated = self.overrides.copy()
            for uid, fields in candidates.values():
                updated[uid] = {**updated.get(uid, {}), **fields}
            return self.save_metadata(updated)
        if not candidates:
            return self.async_abort(
                reason="no_import", description_placeholders={"skipped": skipped}
            )
        self.candidates = candidates
        rows = [
            f"{eid} · {safe_text(fields.get('name', '—'))} · {fields.get('display_categories', '—')}"
            for eid, (_, fields) in sorted(candidates.items())
        ]
        return self.review("import_yaml", rows, skipped=skipped)

    def review(self, step, rows, **extra):
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {vol.Required("confirm", default=False): s.BooleanSelector()}
            ),
            description_placeholders={"items": "\n\n".join(rows), **extra},
        )

    async def async_step_overview(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="", data=dict(self.config_entry.options)
            )
        groups = self.runtime.overview()
        values = {}
        for key in (
            "label",
            "device",
            "yaml",
            "both",
            "missing",
            "hidden",
            "disabled",
            "excluded",
            "policy",
            "unsupported",
        ):
            rows = []
            for eid in groups.get(key, []):
                info = self.runtime.hook.describe(eid) if key in GRANTS else None
                row = f"`{eid}`"
                if info:
                    row += f" · {safe_text(info['name'])} · {', '.join(info['categories'])}"
                rows.append(row)
            values[key] = "\n\n".join(rows) or "—"
        return self.async_show_form(
            step_id="overview",
            data_schema=vol.Schema({}),
            description_placeholders=values,
        )

    async def async_step_deletions(self, user_input=None):
        sync = self.runtime.sync
        if not self.current() or not sync:
            return self.async_abort(reason="changed" if user_input else "empty")
        if user_input is not None:
            if not user_input["confirm"] or not sync.approve(self.removals):
                return self.async_abort(reason="changed")
            return self.async_create_entry(
                title="", data=dict(self.config_entry.options)
            )
        self.removals = sync.blocked
        if not self.removals:
            return self.async_abort(reason="empty")
        return self.review("deletions", self.removals)


def safe_text(value):
    return "`" + str(value).replace("`", "ʼ").replace("\n", " ") + "`"
