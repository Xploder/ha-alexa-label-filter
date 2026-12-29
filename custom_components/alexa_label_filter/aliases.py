"""Resolve ordered Home Assistant aliases without changing shared names on edit."""

from homeassistant.helpers import entity_registry as er


def aliases(hass, entry):
    raw = entry.aliases or [er.COMPUTED_NAME]
    names = er.async_get_entity_aliases(hass, entry, allow_empty=False)
    return list(zip(raw, names, strict=True))


def selected_index(pairs, fields):
    for index, (raw, name) in enumerate(pairs):
        if raw is er.COMPUTED_NAME:
            if fields.get("alias_mode") == "computed":
                return index
        elif fields.get("alias") == name:
            return index
    return None


def resolve(hass, entry, fields, yaml):
    """Return a name override and a compact source for the overview.

    None delegates to Core's live first alias, even with a YAML name.
    """
    if "name" in fields:
        return fields["name"], "UI"
    mode = fields.get("alias_mode")
    if not mode and "name" in yaml:
        return yaml["name"], "YAML"
    pairs = aliases(hass, entry)
    index = 0
    if mode in ("selected", "computed"):
        match = selected_index(pairs, fields)
        if match is None:
            return None, "HA ⚠ → 1"
        index = match
    raw, name = pairs[index]
    marker = " ★" if raw is er.COMPUTED_NAME else ""
    return (name if index else None), f"HA {index + 1}{marker}"


def migration_candidates(hass, overrides, yaml):
    result = {}
    registry = er.async_get(hass)
    for entry in registry.entities.values():
        fields = overrides.get(entry.id, {})
        if "alias_mode" in fields:
            continue
        name = fields.get("name") or yaml.get(entry.entity_id, {}).get("name")
        if not name or not name.strip():
            continue
        result[entry.entity_id] = (entry.id, name.strip(), aliases(hass, entry))
    return result


def promote(name, pairs):
    """Keep the live default and all other aliases in their original order."""
    if pairs[0][1] == name:
        return [raw for raw, _ in pairs]
    return [
        name,
        *(raw for raw, text in pairs if raw is er.COMPUTED_NAME or text != name),
    ]


def name_summary(fields):
    if fields.get("alias_mode"):
        return "HA · " + fields.get(
            "alias", "★" if fields["alias_mode"] == "computed" else "1"
        )
    return fields.get("name", "—")
