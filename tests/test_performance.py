from statistics import median
from time import perf_counter_ns

from homeassistant.helpers import entity_registry as er

from custom_components.alexa_label_filter.compatibility import Hook


async def test_lookup(hass):
    hook = Hook(hass, {"mode": "label", "label": "alexa"})
    registry = er.async_get(hass)
    ids = ["switch.desk"]
    registry.async_update_entity(ids[0], labels={"alexa"})
    for n in (100, 1000, 5000, 10000):
        for i in range(len(ids), n):
            eid = registry.async_get_or_create(
                "switch", "demo", str(i), suggested_object_id=f"s{i}"
            ).entity_id
            hass.states.async_set(eid, "off")
            ids.append(eid)
        cache = {ids[0]}
        for label, check, keys, expected in [
            ("mixed", hook.allowed, ids, 1),
            ("allowed", hook.allowed, [ids[0]] * n, n),
            ("set", cache.__contains__, ids, 1),
        ]:
            times = []
            for _ in range(7):
                start = perf_counter_ns()
                assert sum(map(check, keys)) == expected
                times.append((perf_counter_ns() - start) / 1000 / n)
            print(n, label, round(median(times), 3))
