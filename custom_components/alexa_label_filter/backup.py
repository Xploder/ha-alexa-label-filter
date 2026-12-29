"""Portable integration settings. Never serialize the native Alexa configuration."""

import json
import re

import probatio as vol

from .const import DOMAIN

OPTIONS = {
    vol.Required("label"): str,
    vol.Optional("exclude"): str,
    vol.Required("mode"): vol.In(["label", "or", "and"]),
    vol.Required("devices"): bool,
    vol.Required("auto"): bool,
    vol.Required("delay"): vol.All(vol.Any(int, float), vol.Range(min=1, max=120)),
    vol.Required("protect"): bool,
    vol.Required("diagnostics"): bool,
}
FIELDS = {
    "name": str,
    "display_categories": str,
    "alias_mode": vol.In(["first", "selected", "computed"]),
    "alias": str,
}
SCHEMA = vol.Schema(
    {
        vol.Required("format"): DOMAIN,
        vol.Required("version"): vol.In([1, 2]),
        vol.Required("options"): OPTIONS,
        vol.Required("overrides"): {vol.Match(r"^[0-9a-f]{32}$"): FIELDS},
    }
)


def export_settings(options, overrides):
    data = {
        "format": DOMAIN,
        "version": 2,
        "options": {key: value for key, value in options.items() if key in OPTIONS},
        "overrides": {
            uid: {k: v for k, v in fields.items() if k in FIELDS}
            for uid, fields in overrides.items()
        },
    }
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)


def unique_keys(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError
    return values


def parse_settings(raw):
    if len(raw) > 1000000:
        raise ValueError
    data = SCHEMA(json.loads(raw, object_pairs_hook=unique_keys))
    delay = data["options"]["delay"]
    if type(data["version"]) is not int or type(delay) is bool or not 1 <= delay <= 120:
        raise ValueError
    for fields in data["overrides"].values():
        if ("alias" in fields) != (fields.get("alias_mode") == "selected") or (
            "alias_mode" in fields and ("name" in fields or data["version"] == 1)
        ):
            raise ValueError
        if not fields or any(
            not v.strip()
            or not v.isprintable()
            or len(v) > (1000000 if key == "alias" else 128)
            for key, v in fields.items()
        ):
            raise ValueError
        if "display_categories" in fields and not re.fullmatch(
            r"[A-Z][A-Z0-9_]*", fields["display_categories"]
        ):
            raise ValueError
    return data["options"], data["overrides"]
