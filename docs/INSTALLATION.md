# Installation im Home Assistant Container

1. Sichere die vollständige Konfiguration. Prüfe bei bestehenden Freigaben zuerst die [Migration](MIGRATION.md). Voraussetzung ist die funktionierende manuelle Alexa Smart Home Integration mit eigenem Skill.
2. Kopiere den Ordner `custom_components/alexa_label_filter` in das auf Unraid nach `/config` gemountete Verzeichnis. Prüfe den Pfad `/config/custom_components/alexa_label_filter/manifest.json`. Sobald der Code auf GitHub verfügbar ist, kann auch das benutzerdefinierte HACS-Repository `Xploder/ha-alexa-label-filter` vom Typ Integration verwendet werden. Es gibt noch keine bestätigte HACS-Veröffentlichung.
3. Bearbeite den vorhandenen Alexa-Block in configuration.yaml. Ersetze nur filter. Lege keinen zweiten Alexa-Block an. Beispiel für eine bereits autorisierte EU-Installation mit vorhandenen Secrets:

```yaml
alexa:
  smart_home:
    locale: de-DE
    endpoint: https://api.eu.amazonalexa.com/v3/events
    client_id: !secret alexa_client_id
    client_secret: !secret alexa_client_secret
    filter:
      exclude_entity_globs:
        - "*.*"
    entity_config:
      light.wohnzimmer:
        name: Wohnzimmerlicht
```

Behalte Region, Namen, Kategorien und Anmeldedaten deiner Installation. Ohne Event Gateway funktioniert die Filterung mit manueller Gerätesuche. Der Sperrfilter muss allein stehen. Ein leerer Filter kann fast alle Geräte freigeben.

4. Prüfe die Konfiguration, starte Home Assistant einmal neu und lege unter Einstellungen → Bereiche, Labels & Zonen das Label Alexa an. Lege bei Bedarf Alexa Exclude an.
5. Öffne Einstellungen → Geräte & Dienste → Integration hinzufügen → Alexa Label Filter. Wähle die Labels und „Nur Label“. Lass Geräte-Labels und Synchronisierung zunächst aus.
6. Markiere eine ungefährliche einzelne Entität. Prüfe in Entwicklerwerkzeuge → Aktionen die Antwort von `alexa_label_filter.list_exposed`. Prüfe den Sensor `binary_sensor.alexa_label_filter_healthy`. Sage „Alexa, suche Geräte“. Entferne das Label testweise und kontrolliere die Liste erneut. Die Freigabe endet sofort. Die Anzeige bei Amazon kann bestehen bleiben.
7. Passe Optionen später über Konfigurieren an. Automatischer Abgleich benötigt native Event-Autorisierung. Ein einzelner Entzug kann bei aktiviertem Abgleich trotz Massenschutz ein Gerät bei Amazon löschen. Details unter [Sicherheit](SECURITY.md).
