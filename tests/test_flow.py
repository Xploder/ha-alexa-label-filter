from homeassistant.config_entries import ConfigEntryState

from custom_components.alexa_label_filter.const import DOMAIN


async def test_flow(hass):
    hass.config.components.add("alexa")
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] == "form"
    result = await manager.flow.async_configure(flow["flow_id"], {"label": "alexa"})
    entry = result["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED
    assert hass.states.is_state("binary_sensor.alexa_label_filter_healthy", "on")
    assert await manager.async_unload(entry.entry_id)


async def test_options(hass):
    from custom_components.alexa_label_filter.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    hass.config.components.add("alexa")
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    result = await manager.flow.async_configure(
        flow["flow_id"], {"label": "alexa", "exclude": "alexa"}
    )
    assert result["errors"]
    entry = (await manager.flow.async_configure(flow["flow_id"], {"label": "alexa"}))[
        "result"
    ]
    await hass.async_block_till_done()
    flow = await manager.options.async_init(entry.entry_id)
    flow = await manager.options.async_configure(
        flow["flow_id"], {"next_step_id": "settings"}
    )
    await manager.options.async_configure(
        flow["flow_id"], {"label": "alexa", "auto": True}
    )
    await hass.async_block_till_done()
    assert entry.runtime_data.sync
    assert (await async_get_config_entry_diagnostics(hass, entry))["active"]
    assert await hass.services.async_call(
        DOMAIN, "list_exposed", {}, blocking=True, return_response=True
    ) == {"entities": []}
    await hass.services.async_call(DOMAIN, "sync", {}, blocking=True)
    import asyncio

    await asyncio.sleep(0.01)
    assert entry.runtime_data.sync.status == "unavailable"
    assert await manager.async_unload(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, "sync")
    await manager.async_remove(entry.entry_id)


async def test_migration(hass):
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers.entityfilter import FILTER_SCHEMA

    from custom_components.alexa_label_filter.compatibility import locate

    hass.config.components.add("alexa")
    locate(hass)._config["filter"] = FILTER_SCHEMA(
        {"include_entities": ["switch.desk"]}
    )
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    entry = (
        await manager.flow.async_configure(
            flow["flow_id"], {"label": "alexa", "mode": "or"}
        )
    )["result"]
    await hass.async_block_till_done()
    reg = er.async_get(hass)
    for change in (True, False):
        flow = await manager.options.async_init(entry.entry_id)
        await manager.options.async_configure(
            flow["flow_id"], {"next_step_id": "transfer"}
        )
        preview = await manager.options.async_configure(
            flow["flow_id"], {"next_step_id": "migrate"}
        )
        assert preview["description_placeholders"]["add"] == "switch.desk"
        assert not reg.async_get("switch.desk").labels
        if change:
            hass.states.async_remove("switch.desk")
        result = await manager.options.async_configure(
            flow["flow_id"], {"confirm": True}
        )
        if change:
            assert result["step_id"] == "changed"
            hass.states.async_set("switch.desk", "off")
    assert "alexa" in reg.async_get("switch.desk").labels
    await manager.async_unload(entry.entry_id)


async def test_mixed_filter(hass):
    """Match the native YAML parsing path without including personal data."""
    from types import SimpleNamespace

    import pytest
    from homeassistant.components.alexa import CONFIG_SCHEMA
    from homeassistant.exceptions import ConfigEntryError
    from homeassistant.helpers import issue_registry as ir
    from homeassistant.util.yaml.loader import parse_yaml

    from custom_components.alexa_label_filter import async_setup_entry
    from custom_components.alexa_label_filter.compatibility import locate

    hass.config.components.add("alexa")
    native = locate(hass)
    original = native.should_expose
    parsed = CONFIG_SCHEMA(
        parse_yaml("""
alexa:
  smart_home:
    filter:
      include_entities:
        - switch.desk
      include_domains:
        - scene
        - script
""")
    )
    native._config["filter"] = parsed["alexa"]["smart_home"]["filter"]
    assert native.should_expose("script.future")
    data = {"label": "alexa", "mode": "or"}
    with pytest.raises(ConfigEntryError) as error:
        await async_setup_entry(hass, SimpleNamespace(options=data))
    assert error.value.translation_key == "domain_grants"
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, "fallback").translation_key
        == "domain_grants"
    )
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    result = await manager.flow.async_configure(flow["flow_id"], data)
    assert result["errors"] == {"base": "domain_grants"}
    assert not manager.async_entries(DOMAIN)
    assert original == native.should_expose
    native._config["filter"] = CONFIG_SCHEMA(
        parse_yaml("""
alexa:
  smart_home:
    filter:
      include_entities: [switch.desk, scene.example, script.example]
""")
    )["alexa"]["smart_home"]["filter"]
    assert not original("script.future")
    entry = (await manager.flow.async_configure(flow["flow_id"], data))["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED
    assert native.should_expose("switch.desk")
    assert not ir.async_get(hass).async_get_issue(DOMAIN, "fallback")
    flow = await manager.options.async_init(entry.entry_id)
    flow = await manager.options.async_configure(
        flow["flow_id"], {"next_step_id": "settings"}
    )
    result = await manager.options.async_configure(
        flow["flow_id"], {"label": "alexa", "mode": "label"}
    )
    assert result["errors"] == {"base": "need_deny"}
    assert entry.options["mode"] == "or"
    manager.options.async_abort(flow["flow_id"])
    await manager.async_unload(entry.entry_id)


async def test_migration_template(hass):
    from pathlib import Path

    from homeassistant.helpers.template import Template

    path = Path(__file__).parents[1] / "docs" / "MIGRATION.md"
    source = (
        (await hass.async_add_executor_job(path.read_text))
        .split("```jinja")[1]
        .split("```")[0]
    )
    hass.states.async_set("scene.example", "unknown")
    hass.states.async_set("script.example", "off")
    result = Template(source, hass).async_render(parse_result=False)
    assert result.split() == ["-", "scene.example", "-", "script.example"]


async def test_reopen_label_choices(hass):
    """The serialized form must resolve stored IDs without client-side lookups."""
    import probatio
    from homeassistant.helpers import config_validation as cv
    from homeassistant.helpers import label_registry as lr

    hass.config.components.add("alexa")
    registry = lr.async_get(hass)
    excluded = registry.async_create("Alexa Exclude")
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    values = {"label": "alexa", "exclude": excluded.label_id}
    entry = (await manager.flow.async_configure(flow["flow_id"], values))["result"]
    await hass.async_block_till_done()
    for name in ("Alexa", "Wohnbereich"):
        if name != "Alexa":
            registry.async_update("alexa", name=name)
        flow = await manager.options.async_init(entry.entry_id)
        flow = await manager.options.async_configure(
            flow["flow_id"], {"next_step_id": "settings"}
        )
        fields = {
            field["name"]: field
            for field in probatio.to_field_list(
                flow["data_schema"], custom_serializer=cv.custom_serializer
            )
        }
        for key, expected in (("label", name), ("exclude", "Alexa Exclude")):
            field = fields[key]
            assert field["description"]["suggested_value"] == values[key]
            select = field["selector"]["select"]
            assert select["mode"] == "dropdown"
            assert {"value": values[key], "label": expected} in select["options"]
        assert "migrate" not in fields
        await manager.options.async_configure(flow["flow_id"], values)
        await hass.async_block_till_done()
        assert entry.options["label"] == "alexa"
        assert entry.options["exclude"] == excluded.label_id

    registry.async_delete(excluded.label_id)
    flow = await manager.options.async_init(entry.entry_id)
    flow = await manager.options.async_configure(
        flow["flow_id"], {"next_step_id": "settings"}
    )
    result = await manager.options.async_configure(flow["flow_id"], values)
    assert result["errors"] == {"base": "invalid"}
    assert entry.options["exclude"] == excluded.label_id
    manager.options.async_abort(flow["flow_id"])
    await manager.async_unload(entry.entry_id)
