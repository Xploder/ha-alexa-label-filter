from homeassistant.components.alexa import ALEXA_ENTITY_SCHEMA
from homeassistant.components.alexa.smart_home import async_handle_message
from homeassistant.helpers import entity_registry as er

from custom_components.alexa_label_filter.compatibility import Hook, locate


async def request(hass, command=False):
    directive = {
        "header": {
            "namespace": "Alexa.PowerController" if command else "Alexa.Discovery",
            "name": "TurnOn" if command else "Discover",
            "payloadVersion": "3",
            "messageId": "test",
            "correlationToken": "local",
        },
        "payload": {},
    }
    if command:
        directive["endpoint"] = {
            "endpointId": "switch#desk",
            "scope": {"type": "BearerToken", "token": "fake"},
        }
    return (await async_handle_message(hass, locate(hass), {"directive": directive}))[
        "event"
    ]["payload"]


async def test_boot(hass):
    assert not (await request(hass))["endpoints"]
    for _ in range(2):
        hook = Hook(hass, {"label": "alexa", "mode": "label"})
        er.async_get(hass).async_update_entity("switch.desk", labels={"alexa"})
        assert (await request(hass))["endpoints"][0]["endpointId"] == "switch#desk"
        er.async_get(hass).async_update_entity("switch.desk", labels=set())
        assert (await request(hass, True))["type"] == "NO_SUCH_ENDPOINT"
        hook.close()
        assert not locate(hass).should_expose("switch.desk")


async def test_http(hass):
    from types import SimpleNamespace

    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    from homeassistant.core import callback
    from homeassistant.helpers.http import KEY_AUTHENTICATED, KEY_HASS

    from custom_components.alexa_label_filter.const import DOMAIN

    @web.middleware
    async def local_user(request, handler):
        request[KEY_AUTHENTICATED] = True
        request["hass_user"] = SimpleNamespace(id="test")
        return await handler(request)

    calls = []

    @callback
    def record(call):
        calls.append(call.data["entity_id"])

    hass.services.async_register("switch", "turn_on", record)
    hass.http.app[KEY_HASS] = hass
    hass.http.app.middlewares.append(local_user)
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "demo", "other", suggested_object_id="other")
    hass.states.async_set("switch.other", "off")
    hass.config.components.add("alexa")
    manager = hass.config_entries
    flow = await manager.flow.async_init(DOMAIN, context={"source": "user"})
    entry = (await manager.flow.async_configure(flow["flow_id"], {"label": "alexa"}))[
        "result"
    ]
    await hass.async_block_till_done()
    for eid in ("switch.desk", "switch.other"):
        reg.async_update_entity(eid, labels={"alexa"})
    async with TestClient(TestServer(hass.http.app)) as client:

        async def post(endpoint=None):
            directive = {
                "header": {
                    "namespace": "Alexa.PowerController"
                    if endpoint
                    else "Alexa.Discovery",
                    "name": "TurnOn" if endpoint else "Discover",
                    "payloadVersion": "3",
                    "messageId": "test",
                    "correlationToken": "local",
                },
                "payload": {},
            }
            if endpoint:
                directive["endpoint"] = {
                    "endpointId": endpoint,
                    "scope": {"type": "BearerToken", "token": "fake"},
                }
            resp = await client.post(
                "/api/alexa/smart_home", json={"directive": directive}
            )
            assert resp.status == 200
            return (await resp.json())["event"]["payload"]

        assert len((await post())["endpoints"]) == 2
        await post("switch#desk")
        reg.async_update_entity("switch.desk", labels=set())
        assert (await post("switch#desk"))["type"] == "NO_SUCH_ENDPOINT"
        await post("switch#other")
        await hass.async_block_till_done()
        assert calls == ["switch.desk", "switch.other"]
        assert await manager.async_unload(entry.entry_id)
        assert not (await post())["endpoints"]


async def setup_editor(hass):
    hass.config.components.add("alexa")
    manager = hass.config_entries
    er.async_get(hass).async_update_entity("switch.desk", labels={"alexa"})
    flow = await manager.flow.async_init(
        "alexa_label_filter", context={"source": "user"}
    )
    entry = (
        await manager.flow.async_configure(
            flow["flow_id"], {"label": "alexa", "auto": True}
        )
    )["result"]
    await hass.async_block_till_done()
    return entry


def import_labels(preview):
    return " ".join(
        item["label"]
        for item in preview["data_schema"].schema["entities"].config["options"]
    )


async def manage(hass, entry, task):
    opts = hass.config_entries.options
    flow = await opts.async_init(entry.entry_id)
    for menu, items in {
        "devices": ["choose", "overview", "bulk"],
        "transfer": ["migrate", "migrate_aliases", "import_yaml"],
        "backups": ["backup", "restore"],
        "maintenance": ["history", "orphans", "deletions"],
    }.items():
        if task in items:
            flow = await opts.async_configure(flow["flow_id"], {"next_step_id": menu})
            break
    return await opts.async_configure(flow["flow_id"], {"next_step_id": task})


async def test_edit_metadata(hass):
    config = locate(hass)
    yaml = config._config["entity_config"] = {
        "switch.desk": {
            "name": "Desk",
            "description": "Office",
            "display_categories": "SWITCH",
        }
    }
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    choose = await manage(hass, entry, "choose")
    flow = choose["flow_id"]
    result = await configure(flow, {"entity": "switch.desk"})
    assert result["step_id"] == "edit"
    assert (await configure(flow, {"name": "a" * 129}))["errors"]
    result = await configure(flow, {"name": "Mond", "display_categories": "LIGHT"})
    assert result["step_id"] == "saved"
    await hass.async_block_till_done()
    endpoint = (await request(hass))["endpoints"][0]
    assert endpoint["friendlyName"] == "Mond"
    assert endpoint["displayCategories"] == ["LIGHT"]
    assert "Office" in endpoint["description"]
    assert yaml["switch.desk"]["name"] == "Desk"
    assert await hass.config_entries.async_reload(entry.entry_id)
    overview = await manage(hass, entry, "overview")
    assert "Mond" in overview["description_placeholders"]["label"]
    await configure(overview["flow_id"], {})
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    await configure(flow, {"entity": "switch.desk"})
    await configure(flow, {"reset": True})
    assert config.entity_config == yaml
    await hass.config_entries.async_unload(entry.entry_id)
    assert config.entity_config is yaml


async def test_import_metadata(hass):
    config = locate(hass)
    yaml = config._config["entity_config"] = {
        "switch.desk": ALEXA_ENTITY_SCHEMA(
            {"name": "Desk", "display_categories": "EXTERIOR_BLIND"}
        ),
        "light.missing": {"name": "Absent"},
    }
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    preview = await manage(hass, entry, "import_yaml")
    assert "EXTERIOR_BLIND" in import_labels(preview)
    assert "Absent" not in import_labels(preview)
    assert "light.missing" in preview["description_placeholders"]["skipped"]
    yaml["switch.desk"]["name"] = "Sonne"
    assert (
        await configure(
            preview["flow_id"], {"entities": ["switch.desk"], "confirm": True}
        )
    )["step_id"] == "changed"
    preview = await manage(hass, entry, "import_yaml")
    await configure(preview["flow_id"], {"entities": ["switch.desk"], "confirm": True})
    assert (await manage(hass, entry, "import_yaml"))["step_id"] == "no_import"
    assert await hass.config_entries.async_unload(entry.entry_id)
    config._config["entity_config"] = {}
    assert await hass.config_entries.async_setup(entry.entry_id)
    endpoint = (await request(hass))["endpoints"][0]
    assert endpoint["friendlyName"] == "Sonne"
    assert endpoint["displayCategories"] == ["EXTERIOR_BLIND"]
    registry = er.async_get(hass)
    registry.async_update_entity("switch.desk", new_entity_id="switch.office")
    await hass.async_block_till_done()
    assert config.entity_config["switch.office"]["name"] == "Sonne"
    registry.async_update_entity("switch.office", labels=set())
    assert not config.should_expose("switch.office")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_actions(hass, monkeypatch):
    from unittest.mock import AsyncMock, Mock

    from homeassistant.components.alexa import state_report
    from homeassistant.core import CoreState

    entry = await setup_editor(hass)
    runtime = entry.runtime_data
    sync = runtime.sync
    config = runtime.hook.config
    config._config["endpoint"] = "https://example.invalid"
    config._auth = Mock(async_get_access_token=AsyncMock(return_value="local"))
    config._store.set_authorized(True)
    client = Mock(post=AsyncMock(return_value=Mock(status=202)))
    monkeypatch.setattr(state_report, "async_get_clientsession", lambda _: client)
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "demo", "two", suggested_object_id="two")
    hass.states.async_set("switch.two", "on")
    reg.async_update_entity("switch.two", labels={"alexa"})
    await hass.async_block_till_done()

    async def press(key):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.alexa_label_filter_" + key},
            blocking=True,
        )

    await press("refresh")
    assert runtime.count == 2
    await press("sync")
    await hass.async_block_till_done()
    assert sync.status == "ok"
    assert (
        len(client.post.call_args.kwargs["json"]["event"]["payload"]["endpoints"]) == 2
    )
    await press("resend")
    await hass.async_block_till_done()
    assert client.post.call_count == 2
    assert (await manage(hass, entry, "deletions"))["step_id"] == "empty"
    for eid in ("switch.desk", "switch.two"):
        reg.async_update_entity(eid, labels=set())
    await sync.run()
    assert sync.pending_count == 2
    flow = await manage(hass, entry, "deletions")
    assert "switch.two" in flow["description_placeholders"]["items"]
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {"confirm": True}
    )
    await hass.async_block_till_done()
    assert sync.status == "ok"
    assert (
        client.post.call_args.kwargs["json"]["event"]["header"]["name"]
        == "DeleteReport"
    )
    assert not sync.pending_count
    hass.state = CoreState.running
    hass.states.async_set("switch.desk", "unavailable")
    await hass.async_block_till_done()
    assert sync.timer
    await hass.config_entries.async_unload(entry.entry_id)


async def test_import_only_unset_fields(hass):
    config = locate(hass)
    config._config["entity_config"] = {
        "switch.desk": {
            "name": "Old",
            "display_categories": "SWITCH",
            "description": "Office",
        }
    }
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    await configure(flow, {"entity": "switch.desk"})
    await configure(flow, {"name": "New"})
    preview = await manage(hass, entry, "import_yaml")
    items = import_labels(preview)
    assert "Old" not in items and "SWITCH" in items
    await configure(preview["flow_id"], {"entities": ["switch.desk"], "confirm": True})
    uid = er.async_get(hass).async_get("switch.desk").id
    assert entry.data["overrides"][uid] == {
        "name": "New",
        "display_categories": "SWITCH",
    }
    assert config.entity_config["switch.desk"]["description"] == "Office"
    await hass.config_entries.async_unload(entry.entry_id)


def second_device(hass):
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "demo", "second", suggested_object_id="second")
    reg.async_update_entity("switch.second", labels={"alexa"})
    hass.states.async_set("switch.second", "on")
    return reg


async def test_bulk_preview_and_revoke(hass):
    reg = second_device(hass)
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    overview = await manage(hass, entry, "overview")
    assert overview["description_placeholders"]["exposed"] == "2"
    flow = overview["flow_id"]
    result = await configure(flow, {"entity": "switch.desk"})
    assert result["step_id"] == "edit"
    await configure(flow, {"name": "Study"})
    before = entry.data
    selection = {
        "entities": ["switch.desk", "switch.second"],
        "display_categories": "LIGHT",
    }
    for revoke in (True, False):
        flow = (await manage(hass, entry, "bulk"))["flow_id"]
        if revoke:
            error = await configure(flow, {**selection, "entities": []})
            assert error["errors"] == {"entities": "select_one"}
        preview = await configure(flow, selection)
        assert preview["step_id"] == "bulk_confirm"
        assert preview["description_placeholders"]["count"] == "2"
        assert "Study" in preview["description_placeholders"]["items"]
        assert entry.data == before
        if revoke:
            reg.async_update_entity("switch.second", labels=set())
        result = await configure(flow, {"confirm": True})
        if revoke:
            assert result["step_id"] == "changed"
            assert entry.data == before
            reg.async_update_entity("switch.second", labels={"alexa"})
        else:
            assert result["step_id"] == "saved"
    endpoints = (await request(hass))["endpoints"]
    assert len(endpoints) == 2
    assert all(e["displayCategories"] == ["LIGHT"] for e in endpoints)
    assert any(e["friendlyName"] == "Study" for e in endpoints)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_selective_import(hass):
    import probatio
    from homeassistant.helpers import config_validation as cv

    reg = second_device(hass)
    config = locate(hass)
    config._config["entity_config"] = {
        "switch.desk": {"name": "Study"},
        "switch.second": {"name": "Other"},
    }
    entry = await setup_editor(hass)
    opts = hass.config_entries.options
    preview = await manage(hass, entry, "import_yaml")
    field = probatio.to_field_list(
        preview["data_schema"], custom_serializer=cv.custom_serializer
    )[0]
    assert field["description"]["suggested_value"] == ["switch.desk", "switch.second"]
    assert field["selector"]["select"]["multiple"]
    result = await opts.async_configure(
        preview["flow_id"], {"entities": [], "confirm": True}
    )
    assert result["step_id"] == "empty_selection"
    assert not entry.data
    preview = await manage(hass, entry, "import_yaml")
    await opts.async_configure(
        preview["flow_id"], {"entities": ["switch.desk"], "confirm": True}
    )
    assert entry.data["overrides"] == {
        reg.async_get("switch.desk").id: {"name": "Study"}
    }
    preview = await manage(hass, entry, "import_yaml")
    assert "Other" in import_labels(preview)
    assert "Study" not in import_labels(preview)
    opts.async_abort(preview["flow_id"])
    await hass.config_entries.async_unload(entry.entry_id)


async def test_duplicate_names_only_for_exposed_devices(hass):
    reg = second_device(hass)
    locate(hass)._config["entity_config"] = {
        "switch.desk": {"name": "Office light"},
        "switch.second": {"name": "Office  LIGHT"},
    }
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    overview = await manage(hass, entry, "overview")
    duplicates = overview["description_placeholders"]["duplicates"]
    assert "switch.desk" in duplicates and "switch.second" in duplicates
    await configure(overview["flow_id"], {})
    reg.async_update_entity("switch.second", labels=set())
    overview = await manage(hass, entry, "overview")
    assert overview["description_placeholders"]["duplicates"] == "—"
    await configure(overview["flow_id"], {})
    await hass.config_entries.async_unload(entry.entry_id)


async def export_json(hass, entry):
    import probatio
    from homeassistant.helpers import config_validation as cv

    flow = await manage(hass, entry, "backup")
    fields = probatio.to_field_list(
        flow["data_schema"], custom_serializer=cv.custom_serializer
    )
    await hass.config_entries.options.async_configure(flow["flow_id"], {})
    return fields[0]["description"]["suggested_value"]


async def test_settings_backup(hass):
    import json

    from homeassistant.helpers import label_registry as lr

    config = locate(hass)
    config._config["client_secret"] = "not-exported"
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    edit = await configure(flow, {"entity": "switch.desk"})
    assert "Alexa.PowerController" in edit["description_placeholders"]["capabilities"]
    assert edit["description_placeholders"]["endpoint"] == "switch#desk"
    assert "powerState" in edit["description_placeholders"]["readable"]
    await configure(flow, {"name": "Study", "display_categories": "LIGHT"})
    raw = await export_json(hass, entry)
    assert "Study" in raw and "not-exported" not in raw
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    await configure(flow, {"entity": "switch.desk"})
    await configure(flow, {"reset": True})
    lr.async_get(hass).async_create("Other")
    settings = (await manage(hass, entry, "settings"))["flow_id"]
    await configure(settings, {**entry.options, "label": "other", "auto": False})
    await hass.async_block_till_done()
    for stale in (True, False):
        flow = (await manage(hass, entry, "restore"))["flow_id"]
        preview = await configure(flow, {"json": raw})
        assert preview["description_placeholders"]["added"] == "switch.desk"
        assert not entry.data["overrides"]
        if stale:
            er.async_get(hass).async_update_entity("switch.desk", labels=set())
        result = await configure(flow, {"confirm": True})
        if stale:
            assert result["step_id"] == "changed"
            assert entry.options["label"] == "other"
            er.async_get(hass).async_update_entity("switch.desk", labels={"alexa"})
    await hass.async_block_till_done()
    assert entry.runtime_data.sync
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Study"
    assert json.loads(await export_json(hass, entry)) == json.loads(raw)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_invalid_backup(hass):
    import json

    entry = await setup_editor(hass)
    raw = await export_json(hass, entry)
    flow = (await manage(hass, entry, "restore"))["flow_id"]
    data = json.loads(raw)
    for invalid in (
        "{}",
        "invalid",
        json.dumps({**data, "version": 3}),
        json.dumps({**data, "options": {**data["options"], "auto": "false"}}),
        json.dumps({**data, "overrides": {"z" * 32: {"name": "Other"}}}),
        json.dumps({**data, "overrides": {"b" * 32: {"name": " "}}}),
        json.dumps({**data, "extra": "unexpected"}),
    ):
        result = await hass.config_entries.options.async_configure(
            flow, {"json": invalid}
        )
        assert result["errors"] == {"base": "bad_backup"}
    assert not entry.data
    hass.config_entries.options.async_abort(flow)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_orphan_review_and_restore(hass):
    from homeassistant.helpers import issue_registry as ir

    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    await configure(flow, {"entity": "switch.desk"})
    await configure(flow, {"name": "Study"})
    raw = await export_json(hass, entry)
    reg = er.async_get(hass)
    uid = reg.async_get("switch.desk").id
    reg.async_remove("switch.desk")
    await hass.async_block_till_done()
    entry.runtime_data.refresh()
    assert ir.async_get(hass).async_get_issue(entry.domain, "orphans")
    assert hass.states.is_state("sensor.alexa_label_filter_orphaned_overrides", "1")
    flow = await manage(hass, entry, "orphans")
    assert uid in entry.data["overrides"]
    await configure(flow["flow_id"], {"entities": [uid], "confirm": True})
    entry.runtime_data.refresh()
    assert not ir.async_get(hass).async_get_issue(entry.domain, "orphans")
    assert (await manage(hass, entry, "orphans"))["step_id"] == "empty"
    flow = (await manage(hass, entry, "restore"))["flow_id"]
    plan = await configure(flow, {"json": raw})
    assert "? " + uid in plan["description_placeholders"]["items"]
    await configure(flow, {"confirm": True})
    assert uid in entry.runtime_data.orphaned()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_history(hass):
    entry = await setup_editor(hass)
    sync = entry.runtime_data.sync
    for _ in range(22):
        await sync.run()
    assert len(sync.history) == 20
    history = await manage(hass, entry, "history")
    rows = history["description_placeholders"]["items"]
    assert rows.count("unavailable") == 20
    assert "switch.desk" not in rows
    await hass.config_entries.options.async_configure(history["flow_id"], {})
    await hass.config_entries.async_unload(entry.entry_id)


async def test_restore_clears_and_checks_filter(hass):
    import json

    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    original = await export_json(hass, entry)
    flow = (await manage(hass, entry, "choose"))["flow_id"]
    await configure(flow, {"entity": "switch.desk"})
    await configure(flow, {"name": "Study"})
    flow = (await manage(hass, entry, "restore"))["flow_id"]
    backup = json.loads(original)
    backup["options"]["mode"] = "or"
    invalid = await configure(flow, {"json": json.dumps(backup)})
    assert invalid["errors"] == {"base": "unsupported_rules"}
    preview = await configure(flow, {"json": original})
    assert preview["description_placeholders"]["removed"] == "switch.desk"
    assert (await configure(flow, {"confirm": False}))["step_id"] == "init"
    assert entry.data["overrides"]
    flow = (await manage(hass, entry, "restore"))["flow_id"]
    await configure(flow, {"json": original})
    await configure(flow, {"confirm": True})
    assert not entry.data["overrides"]
    await hass.config_entries.async_unload(entry.entry_id)


async def edit_device(hass, entry):
    choose = await manage(hass, entry, "choose")
    return await hass.config_entries.options.async_configure(
        choose["flow_id"], {"entity": "switch.desk"}
    )


async def test_alias_choice(hass):
    import json

    from custom_components.alexa_label_filter.backup import parse_settings

    config = locate(hass)
    yaml = config._config["entity_config"] = {
        "switch.desk": {"name": "Old", "display_categories": "SWITCH"}
    }
    reg = er.async_get(hass)
    eid = "switch.desk"
    original = [er.COMPUTED_NAME, "Soundbar", "Television"]
    reg.async_update_entity(eid, aliases=original)
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    edit = await edit_device(hass, entry)
    assert edit["description_placeholders"]["source"] == "YAML"
    assert "Soundbar" in edit["description_placeholders"]["aliases"]
    flow = edit["flow_id"]
    assert (await configure(flow, {"source": "selected"}))["errors"] == {
        "alias": "select_alias"
    }
    await configure(flow, {"source": "selected", "alias": "1"})
    assert reg.async_get(eid).aliases == original
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Soundbar"
    raw = await export_json(hass, entry)
    assert parse_settings(raw)[1] == entry.data["overrides"]
    assert json.loads(raw)["version"] == 2
    reg.async_update_entity(eid, aliases=["Television", er.COMPUTED_NAME, "Soundbar"])
    await hass.async_block_till_done()
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Soundbar"
    overview = await manage(hass, entry, "overview")
    assert "[HA 3]" in overview["description_placeholders"]["label"]
    await configure(overview["flow_id"], {})
    reg.async_update_entity(eid, aliases=["Television", er.COMPUTED_NAME])
    await hass.async_block_till_done()
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Television"
    edit = await edit_device(hass, entry)
    assert "⚠" in edit["description_placeholders"]["source"]
    await configure(edit["flow_id"], {"source": "first"})
    reg.async_update_entity(eid, aliases=["Speakers", "TV"])
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Speakers"
    assert yaml[eid]["name"] == "Old"
    edit = await edit_device(hass, entry)
    await configure(edit["flow_id"], {"source": "auto"})
    assert config.entity_config == yaml
    await hass.config_entries.async_unload(entry.entry_id)


async def test_alias_migration(hass):
    reg = second_device(hass)
    eid = "switch.desk"
    config = locate(hass)
    yaml = config._config["entity_config"] = {
        eid: {"name": "Previous"},
        "switch.second": {"name": "Another"},
    }
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    edit = await edit_device(hass, entry)
    await configure(
        edit["flow_id"],
        {"source": "custom", "name": "Study", "display_categories": "LIGHT"},
    )
    old = ["Desk", er.COMPUTED_NAME, "Study", "Lamp"]
    reg.async_update_entity(eid, aliases=old)
    preview = await manage(hass, entry, "migrate_aliases")
    assert "Desk → Study" in import_labels(preview)
    assert "Another" in import_labels(preview)
    assert reg.async_get(eid).aliases == old
    change = {"entities": [eid], "confirm": True}
    reg.async_update_entity(eid, aliases=[*old, "Room"])
    assert (await configure(preview["flow_id"], change))["step_id"] == "changed"
    preview = await manage(hass, entry, "migrate_aliases")
    await configure(preview["flow_id"], change)
    assert reg.async_get(eid).aliases == [
        "Study",
        "Desk",
        er.COMPUTED_NAME,
        "Lamp",
        "Room",
    ]
    assert reg.async_get("switch.second").aliases == [er.COMPUTED_NAME]
    assert entry.data["overrides"][reg.async_get(eid).id] == {
        "alias_mode": "first",
        "display_categories": "LIGHT",
    }
    assert yaml[eid]["name"] == "Previous"
    assert await hass.config_entries.async_reload(entry.entry_id)
    reg.async_update_entity(eid, aliases=["Office"])
    assert config.entity_config[eid] == ALEXA_ENTITY_SCHEMA(
        {"display_categories": "LIGHT"}
    )
    assert config.should_expose(eid)
    assert (await manage(hass, entry, "import_yaml"))["step_id"] == "import_yaml"
    preview = await manage(hass, entry, "migrate_aliases")
    assert "Study" not in import_labels(preview)
    await configure(
        preview["flow_id"], {"entities": ["switch.second"], "confirm": True}
    )
    assert reg.async_get("switch.second").aliases == ["Another", er.COMPUTED_NAME]
    assert (await manage(hass, entry, "migrate_aliases"))["step_id"] == "empty"
    assert (await manage(hass, entry, "import_yaml"))["step_id"] == "no_import"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_computed_alias_and_stale_picker(hass):
    reg = er.async_get(hass)
    eid = "switch.desk"
    reg.async_update_entity(eid, name="Receiver", aliases=["Speaker", er.COMPUTED_NAME])
    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    edit = await edit_device(hass, entry)
    reg.async_update_entity(eid, name="Stereo")
    choice = {"source": "selected", "alias": "1"}
    assert (await configure(edit["flow_id"], choice))["step_id"] == "changed"
    edit = await edit_device(hass, entry)
    await configure(edit["flow_id"], choice)
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Stereo"
    reg.async_update_entity(eid, name="Living room")
    await hass.async_block_till_done()
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Living room"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_legacy_name_backup_and_alias_cancel(hass):
    import json

    entry = await setup_editor(hass)
    configure = hass.config_entries.options.async_configure
    uid = er.async_get(hass).async_get("switch.desk").id
    backup = json.loads(await export_json(hass, entry))
    backup.update(version=1, overrides={uid: {"name": "Stereo"}})
    flow = (await manage(hass, entry, "restore"))["flow_id"]
    await configure(flow, {"json": json.dumps(backup)})
    await configure(flow, {"confirm": True})
    preview = await manage(hass, entry, "migrate_aliases")
    result = await configure(
        preview["flow_id"], {"entities": ["switch.desk"], "confirm": False}
    )
    assert result["step_id"] == "init"
    assert er.async_get(hass).async_get("switch.desk").aliases == [er.COMPUTED_NAME]
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Stereo"
    assert entry.data["overrides"] == backup["overrides"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_navigation_without_reopening(hass):
    """Use one real options flow across submenus, forms and saves."""
    entry = await setup_editor(hass)
    opts = hass.config_entries.options
    menu = await opts.async_init(entry.entry_id)
    flow = menu["flow_id"]
    main = ["devices", "settings", "transfer", "backups", "maintenance"]
    assert menu["menu_options"] == main
    original = entry.runtime_data
    before = dict(entry.options)

    async def submit(data):
        result = await opts.async_configure(flow, data)
        assert result["flow_id"] == flow
        assert result["type"] in ("form", "menu")
        return result

    async def go(step):
        return await submit({"next_step_id": step})

    for group in ("devices", "backups", "transfer", "maintenance"):
        sub = await go(group)
        assert sub["menu_options"][-1] == "init"
        assert (await go("init"))["menu_options"] == main

    for group, task in (
        ("backups", "backup"),
        ("backups", "restore"),
        ("devices", "choose"),
        ("devices", "bulk"),
        ("devices", "overview"),
        ("maintenance", "history"),
    ):
        await go(group)
        assert (await go(task))["step_id"] == task
        assert (await submit({}))["menu_options"] == main

    await go("maintenance")
    assert (await go("deletions"))["step_id"] == "empty"
    await go("init")
    await go("settings")
    assert (await submit({**before, "auto": False, "back": True}))["step_id"] == "init"
    assert dict(entry.options) == before
    await go("devices")
    await go("choose")
    await submit({"entity": "switch.desk"})
    assert (await submit({"name": "Discard", "back": True}))["step_id"] == "init"
    assert not entry.data
    await go("devices")
    await go("bulk")
    await submit({"entities": ["switch.desk"], "display_categories": "LIGHT"})
    assert (await submit({"confirm": False}))["step_id"] == "init"
    assert not entry.data
    await go("devices")
    await go("overview")
    await submit({"entity": "switch.desk"})
    saved = await submit({"source": "custom", "name": "Reading lamp"})
    assert saved["step_id"] == "saved" and saved["menu_options"] == main
    await go("devices")
    overview = await go("overview")
    assert "Reading lamp" in overview["description_placeholders"]["label"]
    await submit({})
    assert entry.runtime_data is original
    opts.async_abort(flow)
    assert (await request(hass))["endpoints"][0]["friendlyName"] == "Reading lamp"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_no_sync_navigation(hass):
    entry = await setup_editor(hass)
    opts = hass.config_entries.options
    settings = await manage(hass, entry, "settings")
    await opts.async_configure(settings["flow_id"], {**entry.options, "auto": False})
    await hass.async_block_till_done()
    flow = (await opts.async_init(entry.entry_id))["flow_id"]
    maintenance = await opts.async_configure(flow, {"next_step_id": "maintenance"})
    assert maintenance["menu_options"] == ["orphans", "init"]
    await opts.async_configure(flow, {"next_step_id": "init"})
    transfer = await opts.async_configure(flow, {"next_step_id": "transfer"})
    assert "migrate" not in transfer["menu_options"]
    opts.async_abort(flow)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_native_category_formats(hass, monkeypatch):
    from custom_components.alexa_label_filter import compatibility

    config = locate(hass)
    entry = await setup_editor(hass)
    hook = entry.runtime_data.hook
    uid = er.async_get(hass).async_get("switch.desk").id
    stored = {uid: {"display_categories": "LIGHT"}}
    for use_list, expected in ((True, ["LIGHT"]), (False, "LIGHT")):
        monkeypatch.setattr(compatibility, "_LIST_CATEGORIES", use_list)
        hook.apply_metadata(stored)
        assert config.entity_config["switch.desk"]["display_categories"] == expected
        assert stored[uid]["display_categories"] == "LIGHT"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_import_native_lists(hass):
    fields = {"name": "Desk", "display_categories": ["LIGHT"]}
    locate(hass)._config["entity_config"] = {"switch.desk": fields}
    entry = await setup_editor(hass)
    hook = entry.runtime_data.hook
    choices, skipped = hook.importable({})
    assert not skipped
    assert choices["switch.desk"][1]["display_categories"] == "LIGHT"
    fields["display_categories"].append("SWITCH")
    choices, skipped = hook.importable({})
    assert skipped == ["switch.desk"]
    assert choices["switch.desk"][1] == {"name": "Desk"}
    assert fields["display_categories"] == ["LIGHT", "SWITCH"]
    await hass.config_entries.async_unload(entry.entry_id)
