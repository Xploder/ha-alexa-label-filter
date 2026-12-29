<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/alexa_label_filter/brand/dark_icon.png">
    <img src="custom_components/alexa_label_filter/brand/icon.png" width="128" height="128" alt="House-shaped label with a voice waveform">
  </picture>
</p>

<h1 align="center">Alexa Label Filter</h1>

<p align="center">Choose which Home Assistant entities Alexa can discover and control with a single label.</p>

<p align="center">
  <a href="docs/INSTALLATION.md">Installation</a> ·
  <a href="docs/MIGRATION.md">Migration</a> ·
  <a href="docs/SECURITY.md">Security</a> ·
  <a href="docs/TROUBLESHOOTING.md">Troubleshooting</a>
</p>

Keep your existing **manual Alexa Smart Home skill**. In Label only mode, add a label to grant access or remove it to block new commands immediately. You can change labels **without restarting Home Assistant**. Amazon’s device list may take longer to update.

**Experimental 0.1.1 · MIT · Core 2026.12.3+**. Uses private Core internals. Test on a separate instance before connecting a live skill. No additional bridge, HTTP endpoint, Lambda change, account linking or runtime package is required. This does not manage Home Assistant Cloud.

## Quick start

1. Back up your Alexa configuration. For existing allowlists see [Migration and rollback](docs/MIGRATION.md) first.
2. [Install from Marketplace](docs/INSTALLATION.md#home-assistant-marketplace) using **Add from link** with `https://github.com/Xploder/ha-alexa-label-filter`, or copy the component manually. Keep the existing manual skill configuration. For label-only access replace **only** its filter with the following exact deny-all rule.

```yaml
alexa:
  smart_home:
    filter:
      exclude_entity_globs:
        - "*.*"
```

3. Check configuration and restart once. Create a label named Alexa. Under Settings → Devices & services → Add integration choose Alexa Label Filter and select that label.
4. Label one low-risk entity. Run the admin action `alexa_label_filter.list_exposed` and ask Alexa to discover devices. Remove the label to revoke access. A cached Alexa device may remain visible.

| Mode | Required native filter | If the integration stops |
| --- | --- | --- |
| Label only (default) | Exact deny-all above | No manual endpoints |
| YAML or label | Nonempty include_entities | YAML access returns |
| YAML and label | Nonempty include_entities | YAML access returns, **including unlabelled entries** |

YAML modes also accept disjoint exclude_entities. Device inheritance and automatic reports are off by default. An exclusion label on the entity or its device always wins while active. Device inheritance can expose new entities automatically. Read [Security](docs/SECURITY.md) before enabling it.

## Operations

- Admin actions `refresh`, `list_exposed` and `sync` use the `alexa_label_filter` domain. Sync queues work only when enabled.
- Diagnostic entities show policy health and count. Download integration diagnostics for compatibility, event availability and sync outcome. No entity list in Recorder attributes.
- [Installation](docs/INSTALLATION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Architecture](docs/ARCHITECTURE.md) · [Compatibility and measurements](docs/COMPATIBILITY.md)

## Development

Use CPython 3.14.2+ in the 3.14 series. The optional native libturbojpeg library suppresses a Core camera warning.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
pip install homeassistant==2026.12.3 -r requirements-test.txt
pytest -q --cov=custom_components.alexa_label_filter --cov-fail-under=90
ruff check .
ruff format --check .
mypy custom_components
```

Tests use temporary Home Assistant instances, loopback HTTP, simulated authorization and mocked gateway transport. No live skill is needed.

## Artwork

The original [light](docs/assets/alexa-label-filter.svg) and [dark](docs/assets/alexa-label-filter-dark.svg) icons are included under the [MIT license](LICENSE). This independent community project is unaffiliated with Amazon and the Open Home Foundation.
