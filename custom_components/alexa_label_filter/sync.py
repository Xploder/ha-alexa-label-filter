"""Opt-in, single-flight discovery delta delivery."""

import asyncio
import hashlib
import json

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .exposure import labels_ready


class Sync:
    status = "idle"
    error = None
    timer = None
    task = None
    pending = False
    stopped = False

    def __init__(self, runtime):
        self.runtime = runtime
        self.hass = runtime.hass
        self.hook = runtime.hook
        self.store: Store[dict[str, str]] = Store(
            self.hass, 1, f"{DOMAIN}.{runtime.entry.entry_id}"
        )
        # A stored record alone can never authorize a deletion after restart.
        self.seen = set()
        self.known = None

    def schedule(self, delay=None):
        if self.stopped:
            return
        if self.timer:
            self.timer.cancel()
        self.timer = self.hass.loop.call_later(
            self.hook.options["delay"] if delay is None else delay, self.launch
        )

    def launch(self):
        self.timer = None
        if self.task and not self.task.done():
            self.pending = True
        elif not self.stopped:
            self.task = self.hass.async_create_task(self.run())

    def cancel(self):
        self.stopped = True
        if self.timer:
            self.timer.cancel()
        if self.task and not self.task.done():
            self.task.cancel()

    async def stop(self):
        self.cancel()
        if self.task:
            await asyncio.gather(self.task, return_exceptions=True)

    def signature(self, eid):
        adapter = self.hook.adapter(eid)
        if not adapter:
            return None
        payload = adapter.serialize_discovery()
        if not payload.get("capabilities"):
            raise ValueError
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def safe(self, eid):
        state = self.hass.states.get(eid)
        return bool(
            self.hook.active
            and labels_ready(self.hass, self.hook.options)
            and (entry := er.async_get(self.hass).async_get(eid))
            and (
                not entry.device_id
                or dr.async_get(self.hass).async_get(entry.device_id)
            )
            and state
            and state.state not in ("unknown", "unavailable")
            and not state.attributes.get("restored")
        )

    async def deliver(self, eid, digest):
        def still_current():
            return self.safe(eid) and self.signature(eid) == digest

        for attempt in range(3):
            if attempt:
                await asyncio.sleep(2 ** (attempt - 1))
            if not still_current():
                return False
            try:
                async with asyncio.timeout(15):
                    status = await self.hook.send(eid, digest is None, still_current)
            except TimeoutError, OSError:
                status = 503
            if 200 <= status < 300:
                return True
            if status not in (401, 429) and status < 500:
                break
        self.error = f"http_{status}"
        return False

    async def run(self):
        self.status = "running"
        self.error = None
        try:
            if not self.hook.events:
                self.status = "unavailable"
                return
            if self.known is None:
                self.known = await self.store.async_load() or {}
            if not labels_ready(self.hass, self.hook.options) or not self.hook.active:
                self.status = "protected"
                return
            current = {}
            for eid in list(er.async_get(self.hass).entities):
                if self.safe(eid) and (digest := self.signature(eid)):
                    current[eid] = digest
            removed = {eid for eid in self.seen - current.keys() if self.safe(eid)}
            blocked = self.hook.options["protect"] and len(removed) > 1
            changes = {
                eid: value
                for eid, value in current.items()
                if self.known.get(eid) != value
            }
            if not blocked:
                changes.update(dict.fromkeys(sorted(removed)))
            self.seen.update(current.keys() & self.known.keys())
            for eid, value in changes.items():
                if not await self.deliver(eid, value):
                    self.status = "failed" if self.error else "stale"
                    return
                updated = self.known.copy()
                if value is None:
                    updated.pop(eid, None)
                    self.seen.discard(eid)
                else:
                    updated[eid] = value
                    self.seen.add(eid)
                await self.store.async_save(updated)
                self.known = updated
            self.status = "protected" if blocked else "ok"
        except Exception:
            self.error = "sync"
            self.status = "failed"
        finally:
            if self.pending:
                self.pending = False
                self.schedule()
