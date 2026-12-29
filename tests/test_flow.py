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
