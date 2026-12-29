from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.alexa import state_report
from homeassistant.core import CoreState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.entityfilter import FILTER_SCHEMA

from custom_components.alexa_label_filter.compatibility import (
    Hook,
    UnsafeFilter,
    locate,
)

E = "switch.desk"
OPTIONS = {"label": "alexa", "mode": "label"}


@pytest.mark.parametrize(
    "rules",
    [
        {},
        {"include_domains": ["switch"]},
        {"include_entities": [E], "exclude_entities": [E]},
        {"exclude_entity_globs": ["*"]},
        {"include_entities": [E], "exclude_domains": ["light"]},
    ],
)
async def test_fallback(hass, rules):
    config = locate(hass)
    for eid in [E, "light.x", "lock.y", "camera.z", "sensor.abc_1"]:
        assert not config.should_expose(eid)
    config._config["filter"] = FILTER_SCHEMA(rules)
    for mode in ("or", "label", "and"):
        with pytest.raises(UnsafeFilter):
            Hook(hass, dict(OPTIONS, mode=mode))


@pytest.mark.parametrize("mode", ["or", "and"])
async def test_yaml(hass, mode):
    config = locate(hass)
    config._config["filter"] = FILTER_SCHEMA({"include_entities": [E]})
    hook = Hook(hass, dict(OPTIONS, mode=mode))
    assert hook.allowed(E) == (mode == "or")
    er.async_get(hass).async_update_entity(E, labels={"alexa"})
    assert hook.allowed(E)
    hook.close()
    config._config["filter"] = FILTER_SCHEMA(
        {"include_entities": ["switch.other"], "exclude_entities": [E]}
    )
    assert not Hook(hass, dict(OPTIONS, mode=mode)).allowed(E)


async def test_registry(hass, monkeypatch):
    labels = lr.async_get(hass)
    labels.async_create("Never")
    hook = Hook(hass, dict(OPTIONS, exclude="never"))
    registry = er.async_get(hass)
    update = registry.async_update_entity
    update(E, labels={"alexa", "never"})
    assert not hook.allowed(E)
    update(E, labels={"alexa"})
    labels.async_update("alexa", name="Speaker")
    assert hook.allowed(E)
    update(E, hidden_by=er.RegistryEntryHider.USER)
    assert not hook.allowed(E)
    update(E, hidden_by=None, disabled_by=er.RegistryEntryDisabler.USER)
    assert not hook.allowed(E)
    update(E, disabled_by=None, new_entity_id="switch.changed")
    assert not hook.allowed(E)
    hass.states.async_set("switch.changed", "on")
    assert hook.allowed("switch.changed")
    with monkeypatch.context() as ctx:
        ctx.setattr(registry, "async_get", Mock(side_effect=RuntimeError))
        assert not hook.allowed("switch.changed")
        assert hook.error == "policy"
    labels.async_delete("alexa")
    assert not hook.allowed("switch.changed")
    assert not hook.allowed("foo.bar")


async def test_device(hass, monkeypatch):
    labels = lr.async_get(hass)
    labels.async_create("Never")
    opts = dict(OPTIONS, exclude="never")
    hook = Hook(hass, opts)
    real = er.async_get(hass).async_get(E)
    entity = Mock(
        device_id="d",
        domain=real.domain,
        labels=real.labels,
        disabled_by=None,
        hidden_by=None,
        entity_category=None,
    )
    device = Mock(disabled_by=None, labels={"alexa"})
    monkeypatch.setattr(er.async_get(hass), "async_get", lambda eid: entity)
    monkeypatch.setattr(dr.async_get(hass), "async_get", lambda did: device)
    assert not hook.allowed(E)
    opts["devices"] = True
    assert hook.allowed(E)
    entity.entity_category = "diagnostic"
    assert not hook.allowed(E)
    entity.entity_category = None
    device.labels.add("never")
    assert not hook.allowed(E)
    device.disabled_by = "user"
    assert not hook.allowed(E)


async def test_conflict(hass):
    hook = Hook(hass, OPTIONS)
    with pytest.raises(ValueError):
        Hook(hass, OPTIONS)
    other = Mock()
    hook.config.should_expose = other
    hook.close()
    assert hook.config.should_expose is other


async def test_proactive(hass, monkeypatch):
    hook = Hook(hass, OPTIONS)
    monkeypatch.setattr(
        hook.config, "async_get_access_token", AsyncMock(return_value="local")
    )
    send = AsyncMock()
    monkeypatch.setattr(state_report, "async_send_changereport_message", send)
    hass.set_state(CoreState.running)
    stop = await state_report.async_enable_proactive_mode(hass, hook.config)
    er.async_get(hass).async_update_entity(E, labels={"alexa"})
    hass.states.async_set(E, "on")
    await hass.async_block_till_done()
    send.assert_awaited_once()
    er.async_get(hass).async_update_entity(E, labels=set())
    hass.states.async_set(E, "off")
    await hass.async_block_till_done()
    send.assert_awaited_once()
    stop()


async def test_failed_setup(hass, monkeypatch):
    from types import SimpleNamespace

    from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

    from custom_components.alexa_label_filter import async_setup_entry

    cfg = locate(hass)
    entry = SimpleNamespace(options=OPTIONS)
    with monkeypatch.context() as ctx:
        ctx.setattr(type(cfg), "should_expose", lambda self: True)
        with pytest.raises(ConfigEntryNotReady):
            await async_setup_entry(hass, entry)
    with monkeypatch.context() as ctx:
        ctx.setattr(hass, "http", None)
        with pytest.raises(ConfigEntryNotReady):
            await async_setup_entry(hass, entry)
    assert not cfg.should_expose(E)
    cfg._config["filter"] = FILTER_SCHEMA({})
    with pytest.raises(ConfigEntryError):
        await async_setup_entry(hass, entry)


async def test_unsupported(hass):
    er.async_get(hass).async_get_or_create(
        "test", "demo", "fake", suggested_object_id="fake"
    )
    er.async_get(hass).async_update_entity("test.fake", labels={"alexa"})
    hass.states.async_set("test.fake", "off")
    hook = Hook(hass, OPTIONS)
    assert not hook.allowed("test.fake")
    assert not hook.allowed(E)
    er.async_get(hass).async_update_entity(E, labels={"alexa"})
    hook.config._config["locale"] = "xx"
    assert not hook.allowed(E)
