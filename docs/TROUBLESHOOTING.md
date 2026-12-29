# Troubleshooting

## The integration is missing

Check that `/config/custom_components/alexa_label_filter/manifest.json` exists inside the container. Restart Home Assistant. If the interface still shows outdated text, clear the browser cache.

## Home Assistant reports a filter conflict

Check the active native Alexa YAML immediately. **Label only** requires the [exact deny-all filter](INSTALLATION.md). Both YAML modes require a nonempty `include_entities` list. An optional `exclude_entities` list must contain different IDs. The integration never edits YAML.

## The manual Alexa view is unavailable

Verify that `alexa.smart_home` is configured and check your [Core version](COMPATIBILITY.md). The integration retries setup. If this happens after an update, verify the deny-all fallback first. Return to a tested Core version if the internal API has changed.

## A device is missing

Check both labels, device assignment, visibility, entity registry membership, native Alexa support and locale. Run `alexa_label_filter.refresh`, then `alexa_label_filter.list_exposed`. The diagnostic count can lag behind registry changes. Each incoming command checks the registry directly.

## Alexa updates are delayed or missing

Open **Configure → Diagnostics and cleanup → Sync history** when automatic updates are enabled. Review the most recent result and the error guide below the entries. Download integration diagnostics before reloading if you need to keep the last 20 results.

| Status | What to check |
| --- | --- |
| `off` | Use manual Alexa discovery if automatic updates are disabled. |
| `unavailable` | Check native event authorization, `client_id`, `client_secret` and the regional `endpoint`. |
| `failed` | Review the error code and resolve the cause before retrying. |
| `protected` | Check the selected labels and proposed removals before taking further action. |
| `stale` | Retry once the registry changes have settled. |

With automatic updates enabled, run `alexa_label_filter.sync` to queue another attempt. Manual discovery may leave old devices visible in Alexa.

## A device still responds after label removal

Check **YAML or label**, inherited device labels, groups, scripts and other connected skills such as Home Assistant Cloud or the manufacturer's skill. If access is unexpected, disable the manual access path while you investigate. Never share tokens or full request logs.
