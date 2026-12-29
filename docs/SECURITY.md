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

Automatic reporting is opt-in. The existing skill, Core token manager and configured regional gateway are reused. The integration logs no request bodies or tokens. Core and third-party debug logging are outside its control. Admin-only list_exposed returns identifiers. Store persists entity IDs and SHA-256 discovery digests per entry after HTTP success. Removal of the config entry removes this store.

Registry changes debounce for five seconds by default. One worker sends one native report per changed endpoint, with a 15-second attempt timeout, up to three attempts and exponential delays of one second then two seconds. A 401 invalidates the native token. A 403 stops delivery. Rate limits and server errors retry. Authorization can change during delivery. An ambiguous timeout or crash after delivery may result in retransmission. An HTTP success acknowledges acceptance only.

Only a previously confirmed, observed grant in this load can trigger deletion. Missing labels, disappeared entities/devices, unavailable, unknown or restored states and failed serialization suppress destructive reconciliation. Default protection blocks more than one deletion per diff. Separate single removals can still delete several endpoints over time. Do not enable automatic sync during migration. Native serialization can omit individual failed capabilities. A failed batch may leave further changes pending until the next event or manual sync. Changes while offline, renamed IDs and endpoints discovered outside this worker can leave stale devices. Audit in Alexa before removing them. No periodic polling.
