# Bestehende Geräte sicher übernehmen

Sichere YAML, die aktuell freigegebenen IDs und deine Alexa-Gruppen und Routinen. Ändere weder Entity IDs noch Skill, Lambda, OAuth, Gateway oder entity_config. Lass die automatische Synchronisierung aus. Eine neue Entity ID ergibt normalerweise eine neue Alexa Endpoint ID.

## Empfohlen bei höheren Sicherheitsanforderungen

Weise das Label Alexa vorab manuell nur den gewünschten Entitäten zu. Ersetze die Liste durch den [Sperrfilter](INSTALLATION.md), installiere die Dateien und starte einmal neu. Richte „Nur Label“ ein. Bis dahin sind Befehle gesperrt. Vergleiche list_exposed mit der Sicherung, bevor du die Gerätesuche startest.

## Schrittweise Übernahme mit Vorschau

1. Behalte zunächst eine explizite Liste wie diese unter alexa.smart_home bei.

```yaml
filter:
  include_entities:
    - light.wohnzimmer
    - cover.markise
    - media_player.toniebox
```

2. Installiere die Integration, starte neu und wähle „YAML oder Label“ mit einem eigenen, leeren Label. Prüfe die Antwort von list_exposed. Die nativen Freigaben funktionieren beim Entladen weiter. Das Entfernen eines Labels sperrt in diesem Modus keinen YAML-Eintrag.
3. Öffne Konfigurieren erneut. Lass alle Einstellungen unverändert und die Synchronisierung aus. Wähle „YAML-Übernahme prüfen“. Vergleiche YAML-Liste, geplante Zuweisungen und zukünftige Freigaben. Sichere die Vorschau für den Rückbau. Nur aktuell freigabefähige, registrierte YAML-Entitäten werden ergänzt. Versteckte, gesperrte oder nicht unterstützte Einträge prüfst du separat. Erst die Bestätigung schreibt Labels über die Registry. Andere Labels bleiben erhalten. Bei Abbruch während der Zuweisung prüfe mögliche Teiländerungen.
4. Optional prüft „YAML und Label“ die Schnittmenge. Bei Ausfall greift wieder die native YAML-Liste. Für dauerhaften Schutz ersetze filter durch die exakte Sperre und starte Core neu. Der alte Modus meldet dann einen Filterkonflikt. Wähle über Konfigurieren „Nur Label“ und lade den Eintrag bei Bedarf neu. Falls Konfigurieren nicht verfügbar ist, entferne den Eintrag bei aktiver Sperre und füge ihn mit denselben Labels neu hinzu.
5. Vergleiche die freigegebenen IDs erneut. Prüfe anschließend die Alexa-Gerätesuche. Gleiche IDs erleichtern die Zuordnung. Amazon garantiert keinen Erhalt der Routinen. Lösche vorhandene Geräte nicht vorsorglich.

## Rollback

Deaktiviere zuerst den Abgleich. Entferne den Integrationseintrag, solange die Sperre aktiv ist. Stelle die gesicherte Alexa-YAML wieder her, prüfe sie und starte Core neu. Die ursprüngliche Liste gilt wieder. Entferne nur bei Bedarf die laut Vorschau neu vergebenen Labels und die Custom-Integration-Dateien. Die Rückkehr zur YAML stellt bei Amazon bereits gelöschte Routinen nicht wieder her.
