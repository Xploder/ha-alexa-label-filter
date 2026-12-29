"""Single entry with reloadable options."""

import probatio as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import selector as s
from homeassistant.helpers.importlib import async_import_module

from .const import DOMAIN
from .exposure import labels_ready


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
    async def async_step_init(self, user_input=None):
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
