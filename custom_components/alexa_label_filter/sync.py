"""Opt-in, single-flight discovery delta delivery."""

import asyncio
import hashlib
import json
from collections import deque
from itertools import batched

from aiohttp import ClientError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .exposure import labels_ready, permitted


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
        self.history: deque[dict] = deque(maxlen=20)
        self.force = False
        self.pending_count = 0
        self.last_sync = None
        self.blocked = ()
        self.approved = ()
        self.next_request = 0.0

    def schedule(self, delay=None, *, force=False):
        self.force |= force
        if self.stopped:
            return
        if self.timer:
            self.timer.cancel()
        if delay == 0:
            self.launch()
            return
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

    def revoked(self, eid):
        # A temporarily unsupported adapter alone is not a request to delete.
        return self.safe(eid) and not permitted(
            self.hass, self.hook.options, self.hook.native, self.hass.states.get(eid)
        )

    def removals(self):
        return tuple(sorted(eid for eid in self.seen if self.revoked(eid)))

    def approve(self, snapshot):
        if (
            not snapshot
            or self.stopped
            or self.status != "protected"
            or self.blocked != snapshot
            or self.removals() != snapshot
        ):
            return False
        self.approved = snapshot
        self.schedule(0)
        return True

    async def deliver(self, batch, delete=False, expected=()):
        def still_current():
            return all(
                self.safe(eid) and self.signature(eid) == digest
                for eid, digest in batch.items()
            ) and (not delete or self.removals() == expected)

        for attempt in range(3):
            wait = max(
                self.next_request - self.hass.loop.time(),
                2 ** (attempt - 1) if attempt else 0,
            )
            if wait > 0:
                await asyncio.sleep(wait)
            if not still_current():
                return False
            try:
                async with asyncio.timeout(15):
                    status = await self.hook.send(list(batch), delete, still_current)
            except TimeoutError, OSError, ClientError:
                status = 503
            cooldown = max(1, self.hook.retry_after) if status == 429 else 0.25
            self.next_request = self.hass.loop.time() + cooldown
            if 200 <= status < 300:
                return True
            if status not in (401, 429) and status < 500:
                break
        self.error = f"http_{status}"
        return False

    async def run(self):
        sent = deleted = 0
        self.status = "running"
        self.error = None
        force, self.force = self.force, False
        approved, self.approved = self.approved, ()
        self.blocked = ()
        self.pending_count = 0
        self.runtime.notify()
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
            removed = tuple(
                sorted(eid for eid in self.seen - current.keys() if self.revoked(eid))
            )
            if approved and removed != approved:
                self.status = "stale"
                self.pending_count = len(removed)
                return
            if (
                self.hook.options["protect"]
                and len(removed) > 1
                and removed != approved
            ):
                self.blocked = removed
            changes = {
                eid: value
                for eid, value in current.items()
                if force or self.known.get(eid) != value
            }
            self.seen.update(current.keys() & self.known.keys())
            self.pending_count = len(changes) + len(removed)
            self.runtime.notify()
            for delete, ids in (
                (False, tuple(changes)),
                (True, () if self.blocked or force else removed),
            ):
                for group in batched(ids, 10, strict=False):
                    batch = {eid: current.get(eid) for eid in group}
                    if not await self.deliver(batch, delete, removed):
                        self.status = "failed" if self.error else "stale"
                        return
                    if delete:
                        deleted += len(group)
                    else:
                        sent += len(group)
                    updated = self.known.copy()
                    for eid in batch:
                        if delete:
                            updated.pop(eid, None)
                            self.seen.discard(eid)
                        else:
                            updated[eid] = current[eid]
                            self.seen.add(eid)
                    if delete:
                        removed = removed[len(group) :]
                    await self.store.async_save(updated)
                    self.known = updated
                    self.pending_count -= len(group)
                    self.runtime.notify()
            self.status = (
                "protected" if self.blocked else "stale" if self.pending_count else "ok"
            )
            if self.status == "ok":
                self.last_sync = dt_util.utcnow()
        except Exception:
            self.error = "sync"
            self.status = "failed"
        finally:
            if self.status != "running":
                self.history.appendleft(
                    {
                        "time": dt_util.utcnow().isoformat(timespec="seconds"),
                        "status": self.status,
                        "error": self.error,
                        "sent": sent,
                        "deleted": deleted,
                        "pending": self.pending_count,
                    }
                )
            self.runtime.notify()
            if self.pending:
                self.pending = False
                self.schedule()
