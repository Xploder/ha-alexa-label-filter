from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .entity import Diagnostic


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            Metric(entry, key)
            for key in (
                "exposed_entities",
                "excluded_entities",
                "orphaned_overrides",
                "unsupported_entities",
                "pending_changes",
                "last_sync",
                "sync_status",
            )
        ]
    )


class Metric(Diagnostic, SensorEntity):
    platform_domain = "sensor"

    def __init__(self, entry, key):
        super().__init__(entry, key)
        if key == "last_sync":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key == "sync_status":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = [
                "off",
                "idle",
                "running",
                "unavailable",
                "protected",
                "failed",
                "stale",
                "ok",
            ]

    @property
    def native_value(self):
        runtime = self.runtime
        sync = runtime.sync
        return {
            "exposed_entities": runtime.count,
            "excluded_entities": runtime.excluded,
            "orphaned_overrides": runtime.orphans,
            "unsupported_entities": runtime.unsupported,
            "pending_changes": sync.pending_count if sync else 0,
            "sync_status": sync.status if sync else "off",
            "last_sync": sync.last_sync if sync else None,
        }[self.key]
