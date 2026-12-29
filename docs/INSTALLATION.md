# Install Alexa Label Filter in Home Assistant Container

You need a working [manual Alexa Smart Home skill](https://www.home-assistant.io/integrations/alexa.smart_home/). Back up your Home Assistant configuration. If you already expose devices, read [Migration and rollback](MIGRATION.md) before changing your filter.

## Install the files

### Home Assistant Marketplace

1. Open **Settings → Marketplace → Add from link**. Connect GitHub if prompted.
2. Enter `https://github.com/Xploder/ha-alexa-label-filter` and select **Add**. Choose **Integration** if prompted.
3. Open **Alexa Label Filter** and install the latest release. For a first installation, configure the fallback below before restarting.

If Marketplace already manages this repository, use **Settings → Updates** and restart Home Assistant after the update. Keep your existing integration entry and labels. [Marketplace](https://www.home-assistant.io/integrations/marketplace/) checks custom repositories every 48 hours while GitHub is connected.

### Manual installation

Copy `custom_components/alexa_label_filter` into the `custom_components` folder in your Home Assistant configuration directory. On Unraid, use the host directory mapped to `/config`. Check that the container can see `/config/custom_components/alexa_label_filter/manifest.json`.

A manual file copy alone does not register the repository for Marketplace updates. Back up your configuration and custom component before switching installation methods.

## Configure the native fallback

In `configuration.yaml`, replace only the `filter` section under the existing `alexa.smart_home` block. Keep your locale, regional endpoint, credentials, entity IDs, names and display categories. Do not add a second `alexa` block.

The following example assumes an English-language UK skill with an authorized EU event gateway and existing secrets.

```yaml
alexa:
  smart_home:
    locale: en-GB
    endpoint: https://api.eu.amazonalexa.com/v3/events
    client_id: !secret alexa_client_id
    client_secret: !secret alexa_client_secret
    filter:
      exclude_entity_globs:
        - "*.*"
    entity_config:
      light.living_room:
        name: Living Room Light
```

**Use the exact deny-all filter shown above for Label only.** An empty filter can expose nearly every entity. Without an event gateway, you can still filter entities and run discovery manually.

## Set up and verify access

1. Check your configuration and restart Home Assistant once.
2. Open **Settings → Areas, labels & zones → Labels**. Create an **Alexa** label and, optionally, **Alexa Exclude**.
3. Go to **Settings → Devices & services → Add integration** and select **Alexa Label Filter**. Choose your labels and **Label only**. Leave **Include device labels** and **Send automatic Alexa updates** off for now.
4. Assign the Alexa label to one low-risk entity. Under **Developer tools → Actions**, run `alexa_label_filter.list_exposed` and check that only the expected ID appears. Verify that `binary_sensor.alexa_label_filter_healthy` is on.
5. Say “Alexa, discover devices.” Remove the label and run the action again. The entity should disappear from the list immediately. Amazon may still display a cached device.

Use **Configure → Filter and sync settings** to change options later. If the integration could not load, **Configure** opens the settings form directly. Automatic updates require native event authorization. Even with **Block multiple deletions** enabled, removing one label can delete a device from Alexa. Review [Security](SECURITY.md) before enabling updates.
