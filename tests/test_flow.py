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
        preview = await manager.options.async_configure(
            flow["flow_id"], {**entry.options, "migrate": True}
        )
        assert preview["description_placeholders"]["add"] == "switch.desk"
        assert not reg.async_get("switch.desk").labels
        if change:
            hass.states.async_remove("switch.desk")
        result = await manager.options.async_configure(
            flow["flow_id"], {"confirm": True}
        )
        if change:
            assert result["type"] == "abort"
            hass.states.async_set("switch.desk", "off")
    assert "alexa" in reg.async_get("switch.desk").labels
    await manager.async_unload(entry.entry_id)
