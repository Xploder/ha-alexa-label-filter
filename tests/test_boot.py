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
