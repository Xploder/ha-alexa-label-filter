# Security boundary

**Only Label only with the exact native deny-all rule provides a deny-all fallback.** With no plugin, delayed setup, a disabled entry, or a failed hook, Core still owns access. An absent or empty filter can expose nearly everything. The plugin refuses unsafe configurations and raises a Repair. It cannot retroactively secure an unsafe running native skill. Fix YAML and restart. Never rely on this plugin as a security boundary against malicious code running inside Home Assistant.

A registered state, enabled and visible entity, existing enabled device if assigned, valid configured labels and a native locale-compatible interface are required. Missing selected labels block all grants. Registry exceptions deny the current request. Rename a label freely. Deleting and recreating a label can reuse its ID, so verify options and assignments. Entity and device exclusion labels outrank both grant paths. The device exclusion is checked even when device grants are disabled. The technical *.* rule is bypassed only in Label only with no other rules. YAML modes require explicit include_entities and accept only disjoint exclude_entities. Native domain and glob mixtures can default to allow (EntityFilter case 5). A reload of a YAML mode can temporarily restore YAML access.

| Target | Policy while loaded |
| --- | --- |
| lock, alarm_control_panel, camera, cover including garage doors | Explicit entity selection only. Consider physical access, surveillance and PIN policies. |
| button, script, scene, group, automation and other domains outside the inheritance list | Explicit only. Review all downstream actions. A script or group can affect unlabelled devices. |
| light, switch, fan, climate, media_player, binary_sensor, sensor | Optional device inheritance except diagnostic and configuration entries. A relay may open a door. Device labels apply to future eligible entities too. |

Explicit selection means an individual entity label or explicit YAML ID as permitted by the mode. Core adapters determine supported device classes and capabilities. Hidden and disabled entries remain blocked. This does not grant capabilities or add authentication checks. A command already dispatched or a queued Core report may finish after revocation.

## Event delivery

The sidebar serves a static JavaScript module containing no household data. Both dashboard WebSocket commands require administrator privileges. Each write rechecks exposure, registry identity and displayed metadata for the whole selection before saving. Dashboard edits cannot grant access or change labels.

Automatic reporting is opt-in. The existing skill, Core token manager and configured regional gateway are reused. The integration logs no request bodies or tokens. Core and third-party debug logging are outside its control. Admin-only list_exposed returns identifiers. Restrict access to the sync buttons to trusted users. The integration entry stores UI names and categories by registry ID. Downloadable diagnostics omit those values. Store persists entity IDs and SHA-256 discovery digests per entry after HTTP success. Removal of the config entry removes this store.

Registry changes debounce for five seconds by default. A single worker starts after Home Assistant has started and checks again when selected entities become available. It sends separate update and deletion batches of up to ten endpoints with at least 250 ms between requests, with a 15-second attempt timeout, up to three attempts and exponential delays of one second then two seconds. A 401 invalidates the native token. A 403 stops delivery. Rate limits and server errors retry. A numeric Retry-After header on HTTP 429 extends the delay. Authorization can change during delivery. An ambiguous timeout or crash after delivery may result in retransmission. An HTTP success acknowledges acceptance only.

Only a previously confirmed, observed grant in this load can trigger deletion. Missing labels, disappeared entities/devices, unavailable, unknown or restored states and failed serialization suppress destructive reconciliation. Default protection blocks more than one deletion per diff. Approval applies to the exact preview once. The worker checks the remaining set before each deletion batch. Separate single removals can still delete several endpoints over time. Do not enable automatic sync during migration. Native serialization can omit individual failed capabilities. A failed batch may leave further changes pending until the next event or manual sync. Changes while offline, renamed IDs and endpoints discovered outside this worker can leave stale devices. Audit in Alexa before removing them. No periodic polling.

## Settings backups

Use only trusted JSON exported from this Home Assistant instance. The file is unencrypted and contains labels, filter and sync options, entity registry identifiers and UI overrides. It excludes the manual Alexa configuration, OAuth credentials, live device states, history, delivery digests and label assignments. The format is versioned. The restore form accepts up to one million characters, printable nonempty names of up to 128 characters and uppercase category identifiers. Keep an independent Home Assistant backup, especially when using custom YAML values outside those limits.

Restoring can grant access through the current label assignments, enable device inheritance, or enable automatic synchronization. Check the preview and back up your current settings before confirming. Recreating a device with the same entity ID does not transfer an override to a different registry ID. Review orphaned settings after restoring. Cleanup affects only selected overrides and never sends an explicit device removal request.

The sync history in downloaded diagnostics includes UTC times, counts and status or error codes. It omits individual device IDs, names, credentials and response bodies.
