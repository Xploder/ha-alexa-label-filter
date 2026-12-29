# Migrate existing Alexa devices

Back up your YAML and record the exposed entity IDs, Alexa groups and routines. Keep your entity IDs, skill, Lambda function, OAuth settings, event gateway and `entity_config` unchanged. Renaming an entity ID normally changes its Alexa endpoint ID.

**Keep automatic Alexa updates off throughout migration.** Review the device list before asking Alexa to discover devices.

## Recommended path for a deny-all fallback

1. Manually assign the Alexa label to each entity you want to keep.
2. Install the integration files, replace the existing filter with the [exact deny-all filter](INSTALLATION.md) and restart Home Assistant once.
3. Set up **Label only**. Manual Alexa commands remain blocked until setup completes.
4. Run `alexa_label_filter.list_exposed` and compare the result with your backup before starting discovery.

## Gradual migration with a preview

Use this path if you want to keep an existing YAML allowlist active while assigning labels. **If the integration unloads, the native YAML list takes effect again**, even in **YAML and label** mode.

### 1. Keep the existing allowlist

Keep your explicit list under `alexa.smart_home`. Replace the example IDs with your existing IDs.

```yaml
filter:
  include_entities:
    - light.living_room
    - cover.awning
    - media_player.music_box
```

### 2. Review and apply labels

1. Install the integration, restart Home Assistant and select **YAML or label** with a new, empty label. Run `alexa_label_filter.list_exposed`. In this mode, removing a label leaves YAML-listed entities accessible.
2. Open **Configure** again. Leave all settings unchanged, keep automatic updates off and select **Preview YAML migration**.
3. Compare the YAML list, proposed label assignments and projected access in **Label only** mode. Save the preview for rollback. The assistant adds labels only to registered YAML entities that currently qualify for exposure. Review hidden, excluded and unsupported entries separately.
4. Select **Apply labels now** to confirm. The assistant preserves other labels. If the operation is interrupted, check for partially applied changes before retrying.
5. Optionally select **YAML and label** to check which entities meet both conditions.

### 3. Switch to Label only

Replace the YAML filter with the [deny-all rule](INSTALLATION.md) and restart Core. The previous mode will report a filter conflict. Open **Configure**, select **Label only** and reload the entry if necessary. If **Configure** is unavailable, keep the deny-all filter in place, remove the entry and add it again with the same labels.

Compare the exposed IDs again, then run Alexa discovery. Stable IDs help preserve device associations, but Amazon may still change routines. Avoid deleting existing devices preemptively.

## Rollback

1. Turn off automatic Alexa updates. If the deny-all rule is active, leave it in place while removing the integration entry. If you still use a YAML mode, review the native grants before removing the entry.
2. Restore the backed-up Alexa YAML, validate the configuration and restart Core. The original filter now controls access.
3. If desired, remove the custom integration files and only the labels added by the migration, using your saved preview.

Restoring YAML cannot recover routines that Amazon has already deleted.
