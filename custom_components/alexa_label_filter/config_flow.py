"""Single entry with reloadable options."""

import probatio as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import selector as s
from homeassistant.helpers.importlib import async_import_module

from .aliases import (
    aliases,
    migration_candidates,
    name_summary,
    promote,
    resolve,
    selected_index,
)
from .backup import export_settings, parse_settings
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
                {vol.Optional("back", default=False): s.BooleanSelector()}
                if step == "settings" and getattr(flow, "runtime", None)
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
    alias_plan: dict
    alias_snapshot: list
    missing: dict
    removals: tuple

    async def async_step_init(self, user_input=None):
        runtime = getattr(self.config_entry, "runtime_data", None)
        if not runtime or not runtime.hook.active:
            return await self.async_step_settings()
        self.runtime = runtime
        return self.main_menu()

    # Core requires a handler even for menus whose choices route directly to other steps.
    async_step_saved = async_step_init
    async_step_changed = async_step_init
    async_step_empty = async_step_init
    async_step_empty_selection = async_step_init
    async_step_no_import = async_step_init
    async_step_disable_auto = async_step_init

    def main_menu(self, step="init"):
        """Refresh the snapshot after each operation in the same options flow."""
        self.overrides = dict(self.config_entry.data.get("overrides", {}))
        self.saved = dict(self.config_entry.options)
        return self.async_show_menu(
            step_id=step,
            menu_options=["devices", "settings", "transfer", "backups", "maintenance"],
        )

    def notice(self, reason, description_placeholders=None):
        return self.async_show_menu(
            step_id=reason,
            menu_options=["init"],
            description_placeholders=description_placeholders,
        )

    async def async_step_devices(self, user_input=None):
        return self.async_show_menu(
            step_id="devices", menu_options=["overview", "choose", "bulk", "init"]
        )

    async def async_step_transfer(self, user_input=None):
        items = ["import_yaml", "migrate_aliases"]
        if self.saved["mode"] == "or":
            items.append("migrate")
        return self.async_show_menu(step_id="transfer", menu_options=[*items, "init"])

    async def async_step_backups(self, user_input=None):
        return self.async_show_menu(
            step_id="backups", menu_options=["backup", "restore", "init"]
        )

    async def async_step_maintenance(self, user_input=None):
        items = ["history", "deletions"] if self.runtime.sync else []
        return self.async_show_menu(
            step_id="maintenance", menu_options=[*items, "orphans", "init"]
        )

    async def async_step_settings(self, user_input=None):
        if user_input and user_input.pop("back", False):
            return await self.async_step_init()
        if user_input and getattr(self, "runtime", None) and not self.current():
            return self.notice("changed")
        error = (
            await validation_error(self.hass, user_input)
            if user_input is not None
            else None
        )
        if user_input is not None and not error:
            if user_input == dict(self.config_entry.options) and getattr(
                self, "runtime", None
            ):
                return self.main_menu()
            return self.async_create_entry(title="", data=user_input)
        return form(
            self,
            "settings",
            user_input or self.config_entry.options,
            error,
        )

    async def async_step_migrate(self, user_input=None):
        if not self.current() or self.saved["mode"] != "or":
            return self.notice("changed")
        if self.saved["auto"]:
            return self.notice("disable_auto")
        self.preview = self.snapshot()
        return await self.async_step_confirm()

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
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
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
        if not self.current() or self.preview != self.snapshot():
            return self.notice("changed")
        registry = er.async_get(self.hass)
        for eid in missing:
            registry.async_update_entity(
                eid, labels=registry.entities[eid].labels | {self.saved["label"]}
            )
        return self.main_menu("saved")

    def current(self):
        return (
            self.runtime is not None
            and self.runtime.hook.active
            and self.runtime is getattr(self.config_entry, "runtime_data", None)
            and self.saved == dict(self.config_entry.options)
            and self.overrides == self.config_entry.data.get("overrides", {})
        )

    def save_metadata(self, updated, options=None):
        entry = self.config_entry
        self.hass.config_entries.async_update_entry(
            entry, data={**entry.data, "overrides": updated}
        )
        if options is not None and options != self.saved:
            return self.async_create_entry(title="", data=options)
        self.runtime.hook.apply_metadata(updated)
        self.runtime.changed()
        return self.main_menu("saved")

    def choices(self, include_saved=False, details=None):
        registry = er.async_get(self.hass)
        if details is None:
            details = {
                eid: self.runtime.hook.describe(eid) for eid in self.runtime.exposed()
            }
        ids = set(details)
        if include_saved:
            ids.update(
                e.entity_id
                for e in registry.entities.values()
                if e.id in self.overrides
            )
        self.identities = {eid: registry.entities[eid].id for eid in ids}
        options = []
        for eid, uid in self.identities.items():
            info = details.get(eid) or self.overrides.get(uid, {})
            name = info.get("name")
            options.append({"value": eid, "label": f"{name} · {eid}" if name else eid})
        return sorted(options, key=lambda item: item["label"].casefold())

    async def async_step_choose(self, user_input=None):
        if user_input is not None and not user_input.get("entity"):
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        if user_input is not None:
            self.eid = user_input["entity"]
            self.uid = self.identities[self.eid]
            return await self.async_step_edit()
        choices = self.choices(include_saved=True)
        if not choices:
            return self.notice("empty")
        return self.async_show_form(
            step_id="choose",
            data_schema=vol.Schema(
                {
                    vol.Optional("entity"): s.SelectSelector(
                        {"options": choices, "mode": s.SelectSelectorMode.DROPDOWN}
                    )
                }
            ),
        )

    def bulk_snapshot(self):
        registry = er.async_get(self.hass)
        rows = []
        for eid in self.selected:
            entry = registry.async_get(eid)
            if (
                not entry
                or entry.id != self.identities[eid]
                or not (info := self.runtime.hook.describe(eid))
            ):
                return None
            previous = ", ".join(info["categories"]) or "—"
            rows.append(
                f"{safe_text(info['name'])} · `{eid}` · {previous} → {self.category}"
            )
        return rows

    async def async_step_bulk(self, user_input=None):
        if (
            user_input is not None
            and not user_input.get("entities")
            and not user_input.get("display_categories")
        ):
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        if (
            user_input
            and user_input.get("entities")
            and user_input.get("display_categories")
        ):
            self.selected = sorted(set(user_input["entities"]))
            self.category = user_input["display_categories"]
            self.rows = self.bulk_snapshot()
            if not self.rows:
                return self.notice("changed")
            return self.review("bulk_confirm", self.rows, count=str(len(self.rows)))
        choices = self.choices()
        if not choices:
            return self.notice("empty")
        return self.async_show_form(
            step_id="bulk",
            data_schema=vol.Schema(
                {
                    vol.Optional("entities"): s.SelectSelector(
                        {
                            "options": choices,
                            "multiple": True,
                            "mode": s.SelectSelectorMode.DROPDOWN,
                        }
                    ),
                    vol.Optional("display_categories"): s.SelectSelector(
                        {
                            "options": self.runtime.hook.categories(),
                            "mode": s.SelectSelectorMode.DROPDOWN,
                        }
                    ),
                }
            ),
            errors=(
                {"display_categories": "select_category"}
                if user_input.get("entities")
                else {"entities": "select_one"}
            )
            if user_input
            else {},
        )

    async def async_step_bulk_confirm(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        if not user_input or not self.current() or self.rows != self.bulk_snapshot():
            return self.notice("changed")
        updated = self.overrides.copy()
        for eid in self.selected:
            uid = self.identities[eid]
            updated[uid] = {**updated.get(uid, {}), "display_categories": self.category}
        return self.save_metadata(updated)

    async def async_step_edit(self, user_input=None):
        if user_input and user_input.get("back"):
            return await self.async_step_init()
        entry = er.async_get(self.hass).async_get(self.eid)
        if not self.current() or not entry or entry.id != self.uid:
            return self.notice("changed")
        hook = self.runtime.hook
        saved = self.overrides.get(self.uid, {})
        yaml = hook.yaml.get(self.eid, {})
        pairs = aliases(self.hass, entry)
        error = None
        if user_input is not None:
            if self.alias_snapshot != pairs:
                return self.notice("changed")
            fields = {}
            name = user_input.get("name", "").strip()
            mode = user_input.get("source", "custom" if name else "auto")
            if user_input.get("reset"):
                mode = "auto"
            elif category := user_input.get("display_categories"):
                fields["display_categories"] = category
            if mode == "custom":
                if hook.valid_name(name) or name == saved.get("name"):
                    fields["name"] = name
                else:
                    error = {"name": "bad_name"}
            elif mode == "first":
                fields["alias_mode"] = "first"
            elif mode == "selected":
                if "alias" not in user_input:
                    error = {"alias": "select_alias"}
                else:
                    raw, text = pairs[int(user_input["alias"])]
                    if raw is er.COMPUTED_NAME:
                        fields["alias_mode"] = "computed"
                    else:
                        fields.update(alias_mode="selected", alias=text)
            if not error:
                updated = self.overrides.copy()
                if fields:
                    updated[self.uid] = fields
                else:
                    updated.pop(self.uid, None)
                return self.save_metadata(updated)
        self.alias_snapshot = pairs
        choices: list[s.SelectOptionDict] = [
            {
                "value": str(i),
                "label": f"{i + 1} · {text}"
                + (" ★" if raw is er.COMPUTED_NAME else ""),
            }
            for i, (raw, text) in enumerate(pairs)
        ]
        suggested = {
            k: v for k, v in saved.items() if k in ("name", "display_categories")
        }
        if "name" in saved:
            suggested["source"] = "custom"
        elif saved.get("alias_mode") in ("selected", "computed"):
            suggested["source"] = "selected"
            index = selected_index(pairs, saved)
            if index is not None:
                suggested["alias"] = str(index)
        else:
            suggested["source"] = saved.get(
                "alias_mode", "auto" if "name" in yaml else "first"
            )
        categories = hook.categories()
        if (existing := saved.get("display_categories")) and existing not in categories:
            categories.append(existing)
        schema = vol.Schema(
            {
                vol.Optional("back", default=False): s.BooleanSelector(),
                vol.Optional("source"): s.SelectSelector(
                    {
                        "options": ["first", "selected", "custom", "auto"],
                        "translation_key": "source",
                    }
                ),
                vol.Optional("alias"): s.SelectSelector(
                    {"options": choices, "mode": s.SelectSelectorMode.DROPDOWN}
                ),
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
                schema, user_input if user_input is not None else suggested
            ),
            errors=error or {},
            description_placeholders={
                "entity": self.eid,
                **hook.device_details(self.eid),
                "aliases": " · ".join(safe_text(choice["label"]) for choice in choices),
                "source": resolve(self.hass, entry, saved, yaml)[1],
                "name": safe_text(info.get("name", "—")),
                "category": ", ".join(info.get("categories", [])) or "—",
                "yaml_name": safe_text(yaml.get("name", "—")),
                "yaml_category": yaml.get("display_categories", "—"),
            },
        )

    async def async_step_migrate_aliases(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        candidates = migration_candidates(
            self.hass, self.overrides, self.runtime.hook.yaml
        )
        if user_input is not None:
            if not user_input.get("entities") or candidates != self.alias_plan:
                return self.notice("changed")
            registry = er.async_get(self.hass)
            updated = self.overrides.copy()
            for eid in set(user_input["entities"]):
                uid, name, pairs = candidates[eid]
                new = promote(name, pairs)
                if new != [raw for raw, _ in pairs]:
                    registry.async_update_entity(eid, aliases=new)
                fields = dict(updated.get(uid, {}))
                fields.pop("name", None)
                fields["alias_mode"] = "first"
                updated[uid] = fields
            return self.save_metadata(updated)
        if not candidates:
            return self.notice("empty")
        self.alias_plan = candidates
        choices: list[s.SelectOptionDict] = [
            {"value": eid, "label": f"{eid} · {pairs[0][1]} → {name}"}
            for eid, (_, name, pairs) in sorted(candidates.items())
        ]
        return self.async_show_form(
            step_id="migrate_aliases",
            data_schema=vol.Schema(
                {
                    vol.Optional("entities"): s.SelectSelector(
                        {
                            "options": choices,
                            "multiple": True,
                            "mode": s.SelectSelectorMode.LIST,
                        }
                    ),
                    vol.Required("confirm", default=False): s.BooleanSelector(),
                }
            ),
        )

    async def async_step_import_yaml(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        candidates, missing = self.runtime.hook.importable(self.overrides)
        skipped = ", ".join(missing) or "—"
        if user_input is not None:
            if candidates != self.candidates:
                return self.notice("changed")
            updated = self.overrides.copy()
            selected = user_input.get("entities", [])
            if not selected:
                return self.notice("empty_selection")
            for eid in selected:
                uid, fields = candidates[eid]
                updated[uid] = {**updated.get(uid, {}), **fields}
            return self.save_metadata(updated)
        if not candidates:
            return self.notice(
                "no_import", description_placeholders={"skipped": skipped}
            )
        self.candidates = candidates
        choices: list[s.SelectOptionDict] = [
            {
                "value": eid,
                "label": f"{eid} · {fields.get('name', '—')} · {fields.get('display_categories', '—')}",
            }
            for eid, (_, fields) in sorted(candidates.items())
        ]
        return self.async_show_form(
            step_id="import_yaml",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "entities", description={"suggested_value": sorted(candidates)}
                    ): s.SelectSelector(
                        {
                            "options": choices,
                            "multiple": True,
                            "mode": s.SelectSelectorMode.LIST,
                        }
                    ),
                    vol.Required("confirm", default=False): s.BooleanSelector(),
                }
            ),
            description_placeholders={"count": str(len(choices)), "skipped": skipped},
        )

    def review(self, step, rows, **extra):
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {vol.Required("confirm", default=False): s.BooleanSelector()}
            ),
            description_placeholders={"items": "\n\n".join(rows), **extra},
        )

    async def async_step_overview(self, user_input=None):
        if not self.current():
            return self.notice("changed")
        if user_input and user_input.get("entity"):
            return await self.async_step_choose(user_input)
        if user_input is not None:
            return self.main_menu()
        groups = self.runtime.overview()
        details = {}
        names: dict[str, list[str]] = {}
        for key, ids in groups.items():
            if key not in GRANTS:
                continue
            for eid in ids:
                info = self.runtime.hook.describe(eid)
                details[eid] = info
                name = " ".join(info["name"].casefold().split())
                names.setdefault(name, []).append(eid)
        conflicts = [
            safe_text(details[ids[0]]["name"]) + " · " + ", ".join(sorted(ids))
            for ids in names.values()
            if len(ids) > 1
        ]
        choices = self.choices(include_saved=True, details=details)
        values = {
            "duplicates": "\n\n".join(conflicts) or "—",
            "total": str(sum(map(len, groups.values()))),
            "exposed": str(sum(len(groups.get(key, ())) for key in GRANTS)),
        }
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
                info = details.get(eid)
                row = f"`{eid}`"
                if info:
                    entry = er.async_get(self.hass).entities[eid]
                    source = resolve(
                        self.hass,
                        entry,
                        self.overrides.get(entry.id, {}),
                        self.runtime.hook.yaml.get(eid, {}),
                    )[1]
                    row += f" · {safe_text(info['name'])} [{source}] · {', '.join(info['categories'])}"
                rows.append(row)
            values[key] = "\n\n".join(rows) or "—"
        return self.async_show_form(
            step_id="overview",
            data_schema=vol.Schema(
                {
                    vol.Optional("entity"): s.SelectSelector(
                        {"options": choices, "mode": s.SelectSelectorMode.DROPDOWN}
                    )
                }
                if choices
                else {}
            ),
            description_placeholders=values,
        )

    async def async_step_backup(self, user_input=None):
        if not self.current():
            return self.notice("changed")
        if user_input is not None:
            return self.main_menu()
        return self.async_show_form(
            step_id="backup",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "json",
                        description={
                            "suggested_value": export_settings(
                                self.saved, self.overrides
                            )
                        },
                    ): s.TextSelector({"multiline": True})
                }
            ),
        )

    def restore_preview(self):
        registry = er.async_get(self.hass)
        before = set(self.runtime.exposed())
        after = {
            eid
            for eid in registry.entities
            if self.runtime.hook.adapter(eid, self.restored)
        }
        rows = []
        for uid, fields in sorted(self.replacements.items()):
            entry = registry.async_get(uid)
            rows.append(
                f"{entry.entity_id if entry else '? ' + uid} · {safe_text(name_summary(fields))} · {fields.get('display_categories', '—')}"
            )
        removed = []
        for uid in sorted(self.overrides.keys() - self.replacements.keys()):
            entry = registry.async_get(uid)
            removed.append(entry.entity_id if entry else uid)
        return {
            "added": ", ".join(sorted(after - before)) or "—",
            "revoked": ", ".join(sorted(before - after)) or "—",
            "removed": ", ".join(removed) or "—",
            "items": "\n\n".join(rows) or "—",
            **{
                k: safe_text(self.restored.get(k, "—"))
                for k in (
                    "label",
                    "exclude",
                    "mode",
                    "devices",
                    "auto",
                    "protect",
                    "delay",
                    "diagnostics",
                )
            },
        }

    async def async_step_restore(self, user_input=None):
        if user_input is not None and not user_input.get("json", "").strip():
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        error = None
        if user_input is not None:
            try:
                self.restored, self.replacements = parse_settings(user_input["json"])
            except ValueError, TypeError, vol.Invalid, RecursionError:
                error = "bad_backup"
            else:
                error = await validation_error(self.hass, self.restored)
                if not error:
                    self.plan = self.restore_preview()
                    return self.async_show_form(
                        step_id="restore_confirm",
                        data_schema=vol.Schema(
                            {
                                vol.Required(
                                    "confirm", default=False
                                ): s.BooleanSelector()
                            }
                        ),
                        description_placeholders=self.plan,
                    )
        return self.async_show_form(
            step_id="restore",
            data_schema=vol.Schema(
                {vol.Optional("json"): s.TextSelector({"multiline": True})}
            ),
            errors={"base": error} if error else {},
        )

    async def async_step_restore_confirm(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        if (
            not user_input
            or not self.current()
            or await validation_error(self.hass, self.restored)
            or self.plan != self.restore_preview()
        ):
            return self.notice("changed")
        return self.save_metadata(self.replacements, self.restored)

    async def async_step_orphans(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        if not self.current():
            return self.notice("changed")
        missing = self.runtime.orphaned()
        if user_input is not None:
            if not user_input.get("entities") or missing != self.missing:
                return self.notice("changed")
            updated = self.overrides.copy()
            for uid in user_input["entities"]:
                updated.pop(uid, None)
            return self.save_metadata(updated)
        if not missing:
            return self.notice("empty")
        self.missing = missing
        choices: list[s.SelectOptionDict] = [
            {
                "value": uid,
                "label": f"{name_summary(fields)} · {fields.get('display_categories', '—')} · {uid}",
            }
            for uid, fields in sorted(missing.items())
        ]
        return self.async_show_form(
            step_id="orphans",
            data_schema=vol.Schema(
                {
                    vol.Optional("entities"): s.SelectSelector(
                        {
                            "options": choices,
                            "multiple": True,
                            "mode": s.SelectSelectorMode.LIST,
                        }
                    ),
                    vol.Required("confirm", default=False): s.BooleanSelector(),
                }
            ),
        )

    async def async_step_history(self, user_input=None):
        if not self.current() or not self.runtime.sync:
            return self.notice("changed")
        if user_input is not None:
            return self.main_menu()
        rows = [
            f"`{h['time']}` · {h['error'] or h['status']} · {h['sent']} / {h['deleted']} / {h['pending']}"
            for h in self.runtime.sync.history
        ]
        return self.async_show_form(
            step_id="history",
            data_schema=vol.Schema({}),
            description_placeholders={"items": "\n\n".join(rows) or "—"},
        )

    async def async_step_deletions(self, user_input=None):
        if user_input is not None and not user_input["confirm"]:
            return await self.async_step_init()
        sync = self.runtime.sync
        if not self.current() or not sync:
            return self.notice("changed" if user_input else "empty")
        if user_input is not None:
            if not sync.approve(self.removals):
                return self.notice("changed")
            return self.main_menu("saved")
        self.removals = sync.blocked
        if not self.removals:
            return self.notice("empty")
        return self.review("deletions", self.removals)


def safe_text(value):
    return "`" + str(value).replace("`", "ʼ").replace("\n", " ") + "`"
