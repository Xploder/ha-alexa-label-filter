"""Integration tests for the sidebar panel and admin API."""

from unittest.mock import Mock

import pytest
from homeassistant.components import frontend
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.http import KEY_ALLOW_CONFIGURED_CORS

from custom_components.alexa_label_filter import dashboard as panel
from custom_components.alexa_label_filter.const import DOMAIN


@pytest.fixture
async def entry(hass):
    hass.config.components.update({"alexa", "frontend"})
    hass.http.app[KEY_ALLOW_CONFIGURED_CORS] = lambda resource: None
    registry = er.async_get(hass)
    area = ar.async_get(hass).async_create("Office")
    registry.async_update_entity(
        "switch.desk",
        labels={"alexa"},
        area_id=area.id,
        aliases=["Desk", "Office lamp"],
    )
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    entry = (await manager.flow.async_configure(flow["flow_id"], {"label": "alexa"}))[
        "result"
    ]
    await hass.async_block_till_done()
    yield entry
    await manager.async_unload(entry.entry_id)


async def test_panel_lifecycle(hass, entry):
    from aiohttp.test_utils import TestClient, TestServer

    assert frontend.async_panel_exists(hass, panel.PANEL)
    registered = hass.data[frontend.DATA_PANELS][panel.PANEL]
    assert registered.require_admin
    assert registered.config["_panel_custom"]["module_url"].startswith(panel.MODULE)
    conn = Mock()
    conn.user.is_admin = False
    with pytest.raises(Unauthorized):
        panel.ws_list(hass, conn, {"id": 1})
    with pytest.raises(Unauthorized):
        panel.ws_update(hass, conn, {"id": 2})
    conn.user.is_admin = True
    panel.ws_list(hass, conn, {"id": 3})
    result = conn.send_result.call_args.args[1]
    row = result["rows"][0]
    assert row["name"] == "Desk" and row["room"] == "Office"
    assert row["status"] == "off" and row["source"] == "HA 1"
    assert "overrides" not in result
    await hass.config_entries.async_unload(entry.entry_id)
    assert not frontend.async_panel_exists(hass, panel.PANEL)
    panel.ws_list(hass, conn, {"id": 4})
    panel.ws_update(hass, conn, {"id": 5})
    assert conn.send_error.call_count == 2
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert frontend.async_panel_exists(hass, panel.PANEL)
    async with TestClient(TestServer(hass.http.app)) as client:
        response = await client.get(panel.MODULE)
        assert response.status == 200
        assert "customElements.define" in await response.text()


async def test_panel_updates(hass, entry):
    runtime = entry.runtime_data
    conn = Mock()
    conn.user.is_admin = True

    def select():
        return {
            r["id"]: r["revision"]
            for r in panel.snapshot(runtime)["rows"]
            if r["exposed"]
        }

    selection = select()
    cmd = {
        "type": f"{DOMAIN}/dashboard/update",
        "id": 10,
        "selection": selection,
        "source": "custom",
        "name": "Reading",
        "category": "LIGHT",
    }
    handler, schema = hass.data["websocket_api"][cmd["type"]]
    handler(hass, conn, schema(cmd))
    conn.send_result.assert_called_once_with(10, True)
    assert runtime.hook.describe("switch.desk") == {
        "name": "Reading",
        "categories": ["LIGHT"],
    }
    handler(hass, conn, cmd)
    assert conn.send_error.call_args.args[1] == "changed"
    for extra, code in [
        ({"name": "*"}, "bad_name"),
        ({"category": "INVALID"}, "invalid"),
        ({"source": "selected", "index": 12}, "invalid"),
    ]:
        assert panel.update(runtime, {**cmd, "selection": select(), **extra}) == code
    for extra in (
        {"source": "selected", "index": 1},
        {"source": "first"},
        {"source": "auto", "category": ""},
    ):
        assert panel.update(runtime, {"selection": select(), **extra}) is None
        assert runtime.hook.describe("switch.desk")["name"] == (
            "Office lamp" if extra["source"] == "selected" else "Desk"
        )
    assert entry.data["overrides"] == {}
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "demo", "second", suggested_object_id="second")
    reg.async_update_entity("switch.second", labels={"alexa"}, aliases=["Desk"])
    hass.states.async_set("switch.second", "on")
    assert all(r["duplicate"] for r in panel.snapshot(runtime)["rows"])
    selection = select()
    assert panel.update(runtime, {**cmd, "selection": selection}) == "invalid"
    assert panel.update(runtime, {"selection": selection, "category": "LIGHT"}) is None
    selection = select()
    reg.async_update_entity("switch.second", hidden_by=er.RegistryEntryHider.USER)
    assert (
        panel.update(runtime, {"selection": selection, "category": "SWITCH"})
        == "changed"
    )
    assert runtime.hook.describe("switch.desk")["categories"] == ["LIGHT"]
    blocked = next(r for r in panel.snapshot(runtime)["rows"] if not r["exposed"])
    assert blocked["reason"] == "hidden" and "revision" not in blocked


async def test_local_sync_status(hass, entry):
    from custom_components.alexa_label_filter.sync import Sync

    runtime = entry.runtime_data
    runtime.sync = worker = Sync(runtime)
    eid = "switch.desk"
    assert panel.snapshot(runtime)["rows"][0]["status"] == "unknown"
    worker.known = {}
    assert panel.snapshot(runtime)["pending"] == 1
    worker.known[eid] = worker.signature(eid)
    worker.seen.add(eid)
    assert panel.snapshot(runtime)["rows"][0]["status"] == "sent"
    hass.states.async_set(eid, "unavailable")
    assert panel.snapshot(runtime)["rows"][0]["status"] == "waiting"
    hass.states.async_set(eid, "on")
    er.async_get(hass).async_update_entity(eid, labels=set())
    snapshot = panel.snapshot(runtime)
    assert snapshot["pending"] == 1
    removed = snapshot["rows"][0]
    assert removed["status"] == "removed" and not removed["exposed"]
    assert "revision" not in removed
