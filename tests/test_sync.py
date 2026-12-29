import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.alexa import state_report
from homeassistant.helpers import entity_registry as er

from custom_components.alexa_label_filter.compatibility import Hook
from custom_components.alexa_label_filter.sync import Sync


@pytest.fixture
def sync(hass, monkeypatch):
    hook = Hook(hass, dict(mode="label", label="alexa", protect=True, delay=5))
    config = hook.config
    config._config["endpoint"] = "https://example.invalid"
    config._auth = Mock(async_get_access_token=AsyncMock(return_value="local"))
    config._store.set_authorized(True)
    client = Mock(post=AsyncMock(return_value=Mock(status=202)))
    monkeypatch.setattr(state_report, "async_get_clientsession", lambda _: client)
    er.async_get(hass).async_update_entity("switch.desk", labels={"alexa"})
    worker = Sync(
        SimpleNamespace(hook=hook, hass=hass, entry=SimpleNamespace(entry_id="local"))
    )
    worker.post = client.post
    return worker


async def test_delta(hass, sync):
    await sync.run()
    assert sync.status == "ok"
    await sync.run()
    assert sync.post.call_count == 1
    assert (
        sync.post.call_args.kwargs["json"]["event"]["header"]["name"]
        == "AddOrUpdateReport"
    )
    er.async_get(hass).async_update_entity("switch.desk", labels=set())
    fresh = Sync(sync.runtime)
    await fresh.run()
    assert sync.post.call_count == 1
    await sync.run()
    assert (
        sync.post.call_args.kwargs["json"]["event"]["header"]["name"] == "DeleteReport"
    )
    assert not sync.known
    sync.schedule()
    sync.schedule(0)
    await asyncio.sleep(0.01)
    await sync.stop()
    assert sync.post.call_count == 2


@pytest.mark.parametrize("status", [401, 403, 429, 503, TimeoutError()])
async def test_failure(sync, status, monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    if isinstance(status, int):
        sync.post.return_value.status = status
    else:
        sync.post.side_effect = status
    await sync.run()
    assert sync.status == "failed"
    assert sync.post.call_count == (1 if status == 403 else 3)
    assert not sync.known
    assert sync.hook.allowed("switch.desk")


async def test_guard(hass, sync, monkeypatch):
    reg = er.async_get(hass)
    reg.async_get_or_create("switch", "demo", "two", suggested_object_id="two")
    hass.states.async_set("switch.two", "on")
    reg.async_update_entity("switch.two", labels={"alexa"})
    await sync.run()
    assert sync.post.call_count == 2
    for eid in ("switch.desk", "switch.two"):
        reg.async_update_entity(eid, labels=set())
    await sync.run()
    assert sync.status == "protected"
    assert sync.post.call_count == 2
    assert not await sync.deliver("switch.two", "stale")
    monkeypatch.setattr(sync, "signature", Mock(side_effect=RuntimeError))
    await sync.run()
    assert sync.status == "failed"
    assert sync.post.call_count == 2


async def test_cancel(sync):
    entered = asyncio.Event()

    async def slow(*args, **kwargs):
        entered.set()
        await asyncio.sleep(10)

    sync.post.side_effect = slow
    sync.launch()
    await asyncio.wait_for(entered.wait(), 1)
    sync.launch()
    assert sync.pending
    await sync.stop()
    assert sync.task.cancelled()
    assert not sync.known


async def test_revoke_during_auth(sync, hass):
    async def revoke():
        er.async_get(hass).async_update_entity("switch.desk", labels=set())
        return "local"

    sync.hook.config._auth.async_get_access_token.side_effect = revoke
    await sync.run()
    assert sync.status == "failed"
    sync.post.assert_not_called()


async def test_missing_auth(sync, hass):
    from homeassistant.helpers import label_registry as lr

    sync.hook.config._auth.async_get_access_token.return_value = None
    await sync.run()
    assert sync.error == "http_403"
    lr.async_get(hass).async_delete("alexa")
    await sync.run()
    assert sync.status == "protected"
    sync.post.assert_not_called()
