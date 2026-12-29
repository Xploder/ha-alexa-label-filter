import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components.alexa import SMART_HOME_SCHEMA, smart_home
from homeassistant.components.http.server import HomeAssistantHTTP
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr


@pytest.fixture
async def hass(tmp_path):
    h = HomeAssistant(str(tmp_path))
    loader.async_setup(h)
    h.config_entries = config_entries.ConfigEntries(h, {})
    assert await bootstrap.async_load_base_functionality(h)
    h.http = HomeAssistantHTTP(h, None, None, None, None, 0, [], None)
    await smart_home.async_setup(
        h,
        SMART_HOME_SCHEMA(
            {"filter": {"exclude_entity_globs": ["*.*"]}, "locale": "de-DE"}
        ),
    )
    lr.async_get(h).async_create("Alexa")
    er.async_get(h).async_get_or_create(
        "switch", "demo", "desk", suggested_object_id="desk"
    )
    h.states.async_set("switch.desk", "off")
    yield h
    await h.async_block_till_done()
