# Changelog

## Unreleased · 0.5.1

- Adapt Alexa display categories to the installed Core schema while preserving existing settings and backups.
- Preserve multi-category YAML entries and import single-category lists as text.
- Run compatibility checks on main and pull requests, skipping tag pushes and documentation-only changes.

## 0.5.0

- Add an English and German admin dashboard with searchable entities, area filters, exposure reasons, warnings and local sync status.
- Edit Alexa names and choose existing aliases or assign a display category to multiple exposed entities. Reject stale selections before saving.

- Organize configuration tasks into five menus with English and German descriptions.
- Return to the main menu after copying a backup, reviewing history or saving device changes.
- Discard edits, exit previews and return from empty results without reopening the integration.

## 0.4.0

- Show ordered Home Assistant aliases and the effective name source in English and German.
- Follow the first alias, select a specific alias, keep a separate Alexa name or inherit YAML.
- Preview and migrate selected UI and YAML names to shared first aliases.
- Store alias preferences in version 2 JSON backups and accept version 1 backups.

## 0.3.0

### Backups and device details

- Export and restore integration options and UI overrides as JSON with a preview of access changes.
- Show the Alexa endpoint, supported interfaces and reported properties in the device editor.
- Keep a 20-run sync history with error guidance and counts in diagnostics.
- Detect orphaned UI overrides, create a Repairs warning and allow selective cleanup.

### Device management

- Separate device tasks from filter settings in the Home Assistant options menu.
- Preview a shared display category for multiple devices and select which YAML entries to import.
- Identify duplicate Alexa names across exposed devices and open the editor directly from the overview.

### Synchronization

- Batch and pace native gateway requests, honor numeric retry delays and reconcile returning devices after startup.
- Preview and confirm protected removals and flag entity ID changes in Repairs.

### Alexa metadata and diagnostics

- Edit Alexa names and display categories in English and German. Preview and import YAML values without changing access.
- Review exposure sources, effective names, categories and blocking reasons.
- Add diagnostic counts, sync status, last success, pending changes, event availability and buttons for checking exposure and sending updates.

## 0.1.1

- Show saved label names when reopening settings, including renamed labels.
- Explain YAML filter conflicts before saving and in Home Assistant Repairs.
- Clarify the preview and confirmation steps for assigning labels to YAML entities in English and German.
- Add light and dark icons and Marketplace installation instructions.

## 0.1.0 – Initial development version

- Manual Alexa instance filter, three policies, label selectors, migration preview and guarded native event delivery.
- German and English configuration, diagnostics, admin actions, local Core regression tests and compatibility workflows.
