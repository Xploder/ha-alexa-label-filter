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

**Experimental 0.5.0 · MIT · Core 2026.12.3+**. Uses private Core internals. Test on a separate instance before connecting a live skill. No additional bridge, public API endpoint, Lambda change, account linking or runtime package is required. This does not manage Home Assistant Cloud.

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

## Sidebar dashboard

![Alexa Label Filter dashboard showing sample devices, Alexa names, duplicate name warnings and local sync status](docs/assets/dashboard.png)

*In this example, two lights share the Alexa name “Moon”. Select **Warnings** to find both devices.*

After restarting Home Assistant, open **Alexa Label Filter** in the sidebar or visit `/alexa-label-filter`. The panel appears for administrators when the integration is loaded and the Home Assistant frontend is available. It requires no dashboard YAML or extra card.

- Select a summary count to see exposed entities, blocked entities, warnings or pending changes. Select it again to clear the filter. Warnings include duplicate Alexa names and missing aliases.
- Filter by area or search by entity ID, Home Assistant name, Alexa name, alias or category. The entity area takes precedence over the device area.
- Edit an exposed entity to choose a name source and display category. Select several exposed entities to assign one category while keeping their names. If a selected entity changes before saving, refresh and review the selection again.
- Use the integration settings and labels to change access. The dashboard only edits discovery metadata.

The panel refreshes every 30 seconds while visible, pausing during selection or editing. Manual refresh clears the selection. Pending changes include removals and are calculated from the current local snapshot. A sent status means the last accepted discovery data matches the local version. It cannot confirm what the Alexa app currently displays.

## Configuration menu

Open **Settings → Devices & services → Alexa Label Filter → Configure**.

| Menu | What you can do |
| --- | --- |
| Devices and exposure | Check access, change a name or assign a category to several devices. |
| Filter and sync settings | Choose labels, access rules, automatic updates and deletion protection. |
| Import and migrate | Copy YAML metadata, assign labels or move Alexa names into shared aliases. |
| Backup and restore | Copy your settings as JSON or preview a restore. |
| Diagnostics and cleanup | Review sync history, blocked deletions and settings for removed devices. |

Select **Main menu** to return from a submenu, backup or sync history. On selection screens, leave the fields blank and continue. On previews, leave confirmation off. When editing a device or settings, select **Return to main menu without saving** and continue to discard the current edits.

Saved device changes take effect immediately. You can continue with another task in the same dialog. Saving changed integration options, including through a restore, reloads the integration and closes the dialog.

## Alexa names and display categories

Core versions can represent a category as text or a list. Existing overrides and backups still store one category per entity. The YAML importer accepts a single category in either format. If Core supports multiple categories on an entity, leave that list in YAML. The importer skips the list and can still copy the name.

- **Edit Alexa name and category** lists devices by Alexa name and entity ID. Select one, check its current discovery values and set either field. For example, give a cover the name `Patio shade` and the category `EXTERIOR_BLIND`. Select the Alexa-only source to type a custom name. Clear the category to inherit its YAML value or Core default. Reset clears both overrides.
- **Set a category for multiple devices** lets you select several exposed entities, such as all your exterior blinds. Review the current and proposed category for each device before confirming. The change preserves individual names and exposure rules.
- **Import and migrate → Import names and categories from YAML** previews the fields Home Assistant can copy from `entity_config`. Uncheck entries you want to skip, then confirm. See the [migration guide](docs/MIGRATION.md#import-alexa-names-and-categories).
- **Review exposure and blocked entities** groups candidates by label, YAML and blocking reason. It shows the names and categories Home Assistant would send and flags duplicate names among exposed devices. Pick a device at the bottom of the overview to edit it. The Alexa app may retain local customizations.

Editing an Alexa name leaves the Home Assistant entity ID and access rules intact. With automatic updates off, ask Alexa to discover devices after editing.

### Use native voice assistant aliases

Without an explicit UI or YAML name, Alexa follows the first Home Assistant alias. If you have enabled the default entity name, that name can occupy the first position. Existing UI and YAML names keep their precedence on upgrade. Alexa receives one discovery name per device.

Open **Configure → Devices and exposure → Edit Alexa name and category** and select a name source.

| Source | Behavior |
| --- | --- |
| Follow the first Home Assistant alias | Follows the first list entry even when a YAML name exists. |
| Choose a specific alias for Alexa | Pick an alias without changing its position for other assistants. A text alias is matched by its exact text. The starred default follows entity name changes. |
| Use an Alexa-only name | Enter a separate name for the manual Alexa skill. |
| Use YAML if available, otherwise the first alias | Removes the per-device name preference. |

For a soundbar called `HW-Q70R`, add `Soundbar` under the entity's voice assistant settings. If the default is first, choose the specific alias `Soundbar` in the integration. The default name remains first for other assistants.

The overview shows the source beside each exposed name. **HA 2** means the second alias, **★** marks the dynamic default, and **UI** marks an Alexa-only name. If a selected alias disappears or is renamed, **⚠** indicates fallback to the first alias. Select the new alias to follow its text. To change the shared order for multiple entities, see [alias migration](docs/MIGRATION.md#move-existing-alexa-names-to-shared-aliases).

## Back up and restore settings

1. Open **Configure → Backup and restore → Back up settings** and copy the entire text into a private UTF-8 JSON file. The editor displays a copy. Editing it does not change settings.
2. On the same Home Assistant instance, open **Configure → Backup and restore → Restore settings** and paste the JSON. Check the filter, selected labels, device inheritance, automatic updates, deletion protection, diagnostic options and individual device values.
3. Review new and revoked access under the current label assignments. A question mark marks a missing registry entry. **Replace settings now** replaces all integration options and UI overrides, including clearing overrides absent from the backup. If the preview changes before confirmation, start again.

Use a full Home Assistant backup for recovery of YAML, Alexa authorization, entity and device registries, or label assignments. The JSON contains registry IDs, UI names and categories and uses the existing registry identities. Keep the file private. The integration must be loaded to use this menu. See [backup limits](docs/SECURITY.md#settings-backups).

## Operations

- **Edit Alexa name and category** also shows the endpoint ID, Alexa interfaces, readable properties and properties supporting proactive reports. These come from the local discovery payload. Actual delivery depends on the gateway and skill.
- **Sync history** appears when automatic updates are enabled. It shows the last 20 completed runs in memory, newest first, with UTC timestamps, results, update counts, deletion counts and pending changes. Reloading clears history.
- **Review orphaned settings** lists saved names and categories whose registry entries no longer exist. A Repairs warning and the optional orphan count sensor flag these entries. Select only obsolete values and confirm to remove them. A temporarily unavailable device with a registry entry keeps its settings.

- Admin actions `refresh`, `list_exposed` and `sync` use the `alexa_label_filter` domain. Sync queues work only when enabled.
- Diagnostic entities show policy health, event gateway configuration and counts of exposed, excluded and unsupported candidates. Pending changes reflect the last computed sync plan. Last successful sync records completed reconciliations during this load, including runs with no changes.
- **Check exposure** updates local counts. With diagnostics and automatic updates enabled, **Sync changes** sends pending changes and **Resend all exposed devices** refreshes eligible devices without sending deletions.
- With protection enabled, use **Review blocked deletions** to approve the displayed removals once. Review Alexa routines before approving. See [event delivery](docs/SECURITY.md#event-delivery) for limits.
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
