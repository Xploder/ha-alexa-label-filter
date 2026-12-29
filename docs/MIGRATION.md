# Migrate existing Alexa devices

Back up your YAML and record the exposed entity IDs, Alexa groups and routines. Keep your entity IDs, skill, Lambda function, OAuth settings, event gateway and `entity_config` unchanged. Renaming an entity ID normally changes its Alexa endpoint ID.

**Keep automatic Alexa updates off throughout migration.** Review the device list before asking Alexa to discover devices.

## Move existing Alexa names to shared aliases

This optional wizard changes Home Assistant's shared entity registry. The normal name editor only changes the manual Alexa skill. Choose the editor if other assistants should keep their current first alias.

1. Make a full Home Assistant backup. The integration JSON backup saves the source preference and selected alias, but cannot restore the shared alias list. Version 0.4 accepts older version 1 backups and exports version 2.
2. Open **Configure → Import and migrate → Use Alexa names as shared aliases**. The wizard lists registered entities with a UI or YAML name, including devices currently blocked from Alexa. A UI name takes priority over YAML.
3. Review the current and proposed first alias for each entity. Select only the entries you want to migrate and confirm. If the preview has changed, open it again.
4. An existing matching alias moves to the front. Other aliases retain their relative order, including the dynamic default when present. The integration removes the selected UI name and follows the first alias even if a YAML name remains. Categories, label assignments and YAML files stay unchanged.
5. Check the exposure overview and test discovery. If interrupted, inspect the shared aliases before retrying. To undo, restore the previous alias order in each entity's voice assistant settings and restore the previous name source or integration backup.

## Import Alexa names and categories

This import works in every filter mode, including **Label only**. The separate label assignment wizard reads `filter.include_entities`. You do not need to restore that list to copy names.

1. Keep the existing `alexa.smart_home.entity_config` section in place. If you have just edited YAML, validate the configuration and restart Home Assistant to load it.
2. Open **Settings → Devices & services → Alexa Label Filter → Configure → Import and migrate**. Choose **Import names and categories from YAML**.
3. Review the preselected entries and uncheck any devices you want to skip. You can import skipped devices later. A dash means that field will not be copied. The preview skips missing registry entries and protects existing UI values field by field. It includes registered entities even if they are currently blocked.
4. Select **Import selected values** and confirm. If the proposed changes have changed, open the preview again. No labels or YAML files are edited.
5. Under **Devices and exposure**, check **Review exposure and blocked entities** and use **Edit Alexa name and category** to verify individual values. You can leave the YAML in place as a fallback. UI overrides take precedence while the integration is active.
6. If you want to remove duplicate YAML, remove only verified `name` and `display_categories` fields and any resulting empty entries. Keep descriptions, other settings and skipped entries. Validate and restart before checking discovery again.

Overrides are stored with the integration entry. Removing the integration removes them. Resetting an override uses the currently loaded YAML or the Core default. Renaming a Home Assistant entity ID retains its overrides through the registry but can break Alexa routines. Check old devices in Alexa manually.

## Recommended path for a deny-all fallback

1. Manually assign the Alexa label to each entity you want to keep.
2. Install the integration files, replace the existing filter with the [exact deny-all filter](INSTALLATION.md) and restart Home Assistant once.
3. Set up **Label only**. Manual Alexa commands remain blocked until setup completes.
4. Run `alexa_label_filter.list_exposed` and compare the result with your backup before starting discovery.

## Gradual migration with a preview

Use this path if you want to keep an existing YAML allowlist active while assigning labels. **If the integration unloads, the native YAML list takes effect again**, even in **YAML and label** mode.

### Convert domain rules to individual IDs first

A filter that combines `include_entities` with `include_domains` can expose future entities automatically. Both YAML modes require explicit IDs. For example, if you currently include the entire `scene` and `script` domains, open **Developer tools → Template** and run this read-only template.

```jinja
{% for id in (states.scene | list + states.script | list) | map(attribute='entity_id') | sort %}
- {{ id }}
{% endfor %}
```

This lists currently loaded scenes and scripts. It cannot confirm which ones Alexa discovered. Review their actions and check for missing or unavailable entities. Append only the IDs you want to keep to your existing `include_entities` list, using the same indentation and avoiding duplicates. Remove the entire `include_domains` block. Keep `entity_config` unchanged. Validate the YAML and restart Home Assistant. Reloading the custom integration alone does not reload the native Alexa YAML.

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
2. Keep automatic updates off. Open **Configure → Import and migrate → Assign labels from the YAML list**.
3. Compare the YAML list, proposed label assignments and projected access in **Label only** mode. Save the preview for rollback. The assistant adds labels only to registered YAML entities that currently qualify for exposure. Review hidden, excluded and unsupported entries separately.
4. Select **Apply labels now** to confirm. The assistant preserves other labels. If the operation is interrupted, check for partially applied changes before retrying.
5. Optionally select **YAML and label** to check which entities meet both conditions.

### 3. Switch to Label only

Replace the YAML filter with the [deny-all rule](INSTALLATION.md) and restart Core. The previous mode will report a filter conflict. Open **Configure**, choose **Filter and sync settings** if the menu appears, select **Label only** and reload the entry if necessary. If **Configure** is unavailable, keep the deny-all filter in place. Back up your UI overrides before removing an entry. Removing the entry deletes those overrides.

Compare the exposed IDs again, then run Alexa discovery. Stable IDs help preserve device associations, but Amazon may still change routines. Avoid deleting existing devices preemptively.

## Rollback

1. Turn off automatic Alexa updates. If the deny-all rule is active, leave it in place while removing the integration entry. If you still use a YAML mode, review the native grants before removing the entry.
2. Restore the backed-up Alexa YAML, validate the configuration and restart Core. The original filter now controls access.
3. If desired, remove the custom integration files and only the labels added by the migration, using your saved preview.

Restoring YAML cannot recover routines that Amazon has already deleted.
