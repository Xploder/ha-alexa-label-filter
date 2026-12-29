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
