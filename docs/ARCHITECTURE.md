# Decision record – manual Smart Home v3

Compared [Core](https://github.com/home-assistant/core/tree/2026.12.3/homeassistant/components/alexa) 2025.12.0, 2026.6.0, 2026.12.3, 2026.12.4 and dev. Across these snapshots smart_home.async_setup creates a local AlexaConfig and registers SmartHomeView. Its should_expose checks a nonempty EntityFilter, otherwise defaults broadly. The newer config also calls it during alias migration. No public registration point or label rule in helpers/entityfilter.py. helpers/exposed_entities.py is absent at those paths. The [manual setup](https://www.home-assistant.io/integrations/alexa.smart_home/) and [developer site](https://developers.home-assistant.io/) provided no supported override. Discussions [1311](https://github.com/orgs/home-assistant/discussions/1311) and [3322](https://github.com/orgs/home-assistant/discussions/3322) are feature requests.

On 2026.12.3 handlers discovery checks each adapter, smart_home.async_handle_message delegates endpoint validation to state_report.AlexaDirective.load_entity before dispatch, and the proactive listener checks each state change. Already accepted work cannot be revoked. Authorization and endpoint-free directives do not check entity access. Native report senders do not recheck policy. Auth and config store remain owned by Core.

No config reference in hass.data. Use the existing POST route and the named view captured by helpers.http.request_handler_factory. This private closure is a compatibility risk. Validate exact classes, owner, path and method before shadowing only the instance method. Remove only our own override. Never patch the class, Cloud or shared filter. Reject unrecognized layouts. Use direct registry reads for immediate revocation, avoiding event delivery lag and cache invalidation races.

[alexa-local](https://github.com/marijneken/alexa-local) checks entity/device labels, listens for registry changes and delays a diff before AddOrUpdate/Delete. We use the idea independently, without copying bridge code or replacing the skill. Native senders require separate authorization and confirmed HTTP success.

## Private contract inventory

- hass.http.app.router.routes(), POST resource.canonical, route.handler closure variables view and handler, SmartHomeView.url, SmartHomeView.smart_home_config.
- smart_home.AlexaConfig.should_expose, its bound origin and signature, _config["filter"], EntityFilter.config, empty_filter and explicit inclusion/exclusion. The original bound method remains saved. Removing the instance shadow restores class lookup without overwriting a later patch.
- entities.ENTITY_ADAPTERS, interfaces(), supported_locales and serialize_discovery(). No replacement endpoint ID generator.
- should_report_state, endpoint, async_get_access_token(), async_invalidate_access_token(), state_report.async_send_add_or_update_message and async_send_delete_message. Sync is checked separately. No direct writes to Core auth preferences.

See [Core smart_home](https://github.com/home-assistant/core/blob/2026.12.3/homeassistant/components/alexa/smart_home.py), [state_report](https://github.com/home-assistant/core/blob/2026.12.3/homeassistant/components/alexa/state_report.py), [filter rules](https://github.com/home-assistant/core/blob/2026.12.3/homeassistant/helpers/entityfilter.py) and [dev](https://github.com/home-assistant/core/tree/dev/homeassistant/components/alexa). A future semantic bypass can survive signature checks. Repeat HTTP and proactive tests before accepting an upgrade.
