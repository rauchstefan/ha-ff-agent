# Plan 261226: Drei Automations-Blueprints

- **TODO:** 261226-blueprints (Funktionspaket 2/7), ein eigener PR, Squash-Merge nach Gate.
- **Ziel:** Nutzer importieren drei fertige Vorlagen per Knopf in der README: Licht,
  Durchsage und Handy-Meldung mit „Zusagen“ und „Absagen“.
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen
  ist `docs-examples`.

**Nicht-Ziele:** kein Code unter `custom_components/`, keine automatische Installation der
Blueprints, kein Licht-Aus, keine Lautstärke-Steuerung, keine Meldung, die „Lautlos“
durchbricht, keine Wahl des Verkehrsmittels in der Meldung (kommt mit 5/7).

## Befund vorab: Der dokumentierte Filter verliert den ersten Alarm

README und `docs/architektur.md` verlangen `not_from: [unavailable, unknown]`. Eine frisch
eingerichtete Event-Entität steht auf `unknown` (belegt in `tests/test_entities.py`). Der
**erste Alarm** wechselt von `unknown` auf den Zeitstempel, und der Filter verwirft ihn. Das
träfe jeden, der die Integration einrichtet und dann den Probealarm drückt.

Der richtige Filter ist:

```yaml
not_from: unavailable
not_to: [unavailable, unknown]
```

Reload und Neustart bleiben abgefangen, denn dort kommt der alte Zeitstempel immer aus
`unavailable`. Der PR korrigiert deshalb auch die README-Beispiele und die Architektur-Doku.

## Entscheidungen

### Ablage und Import

Je Vorlage eine Datei auf Deutsch und eine auf Englisch (Entscheidung des Nutzers,
2026-12-26), unterschieden durch die Endung `_de` bzw. `_en`:

| Dateien unter `blueprints/automation/ff_agent/` | Name in Home Assistant (de / en) |
|---|---|
| `alarm_light_de.yaml`, `alarm_light_en.yaml` | FF Agent: Licht bei Alarm / Light on alarm |
| `alarm_announcement_de.yaml`, `alarm_announcement_en.yaml` | FF Agent: Durchsage bei Alarm / Announcement on alarm |
| `alarm_notification_de.yaml`, `alarm_notification_en.yaml` | FF Agent: Handy-Meldung mit Zusagen und Absagen / Phone notification with accept and decline |

- Der Ordner liegt im Repo-Wurzelverzeichnis. HACS kopiert nur `custom_components/ff_agent`;
  Import und Aktualisierung laufen deshalb getrennt über Home Assistant („Erneut importieren“).
- Import-URL: `https://github.com/rauchstefan/ha-ff-agent/blob/main/blueprints/automation/ff_agent/<datei>`.
  Home Assistant wandelt sie selbst in die Raw-URL um [1]. Dieselbe URL steht als `source_url`
  im Blueprint.
- Knopf in der README, die Import-URL prozentkodiert [2]:
  `[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=<URL>)`
- **Dateinamen sind ab dem Merge fest.** Ein Umbenennen bricht Knöpfe und erneuten Import.

### Mindestversion

`min_version: 2026.3.0` in allen Dateien, gleich wie in `hacs.json`. Das deckt alles
Verwendete ab: Eingabe-Abschnitte ab 2024.6 [3], Variablen aus inneren Blöcken ab 2025.4 [4].

### Sprache

Home Assistant kann Blueprint-Texte nicht übersetzen. Deshalb gibt es **je Sprache einen
Satz Dateien** (Entscheidung des Nutzers, 2026-12-26). Die doppelte Pflege sichert ein Test
ab: Beide Fassungen müssen ohne Namen, Beschreibungen, Textstandards, Aliase,
`stop`-Gründe und `source_url` gleich sein. Damit das geht, steht **kein Text in Vorlagen
(Templates)**; auch der Vorspann beim Probealarm ist eine Eingabe (`simulated_prefix` bei
der Durchsage, `simulated_title_prefix` bei der Meldung). Die Tabellen unten nennen die
deutschen Standardwerte.

Die Handy-Meldung **durchbricht den Lautlos-Modus nicht** (Entscheidung des Nutzers). Auf
iOS ist sie `time-sensitive`: Sie kann in einem Fokus erscheinen, wenn der Nutzer das
erlaubt, ändert aber nichts an der Stummschaltung.

### Gemeinsame Regeln

- **Trigger:** `state` auf die Event-Entität mit dem Filter von oben. Zusätzlich die Bedingung
  `{{ trigger.from_state is not none and trigger.to_state is not none }}`: Beim
  Wiedereinschalten einer deaktivierten Entität gibt es keinen alten Zustand, und der
  wiederhergestellte Zeitstempel sähe wie ein Alarm aus. Beim Deaktivieren oder Umbenennen
  gibt es keinen neuen Zustand, und `not_to` lässt das durch.
- **`mode: restart`:** Ein echter Alarm wird nie von einem wartenden Lauf blockiert.
- **Probealarm:** Gleiche Variable in allen Dateien. Fehlt das Attribut (Version 1.0.0), gilt
  der Alarm als echt. Ein Start von Hand über „Ausführen“ gilt als Probealarm.

  ```yaml
  is_simulated: >-
    {{ trigger.to_state is not defined
       or (trigger.to_state is not none
           and trigger.to_state.attributes.get('simulated', false)) }}
  ```

  Ohne neuen Zustand darf die Vorlage nicht auf `.attributes` zugreifen: Variablen werden
  vor den Bedingungen gerendert.

## Blueprint 1 und 2: Licht und Durchsage

| Eingabe | Licht | Durchsage | Selektor | Standard |
|---|---|---|---|---|
| `alarm_entities` Alarm-Entitäten | ja | ja | `entity`, Filter `integration: ff_agent`, `domain: event`, `multiple: true` | Pflicht |
| `light_target` Lichter | ja | – | `target`, `entity: domain: light` | Pflicht |
| `brightness` Helligkeit | ja | – | `number` 1 bis 100, `%` | 100 |
| `tts_entity` Sprachausgabe | – | ja | `entity`, `domain: tts` | Pflicht |
| `media_players` Lautsprecher | – | ja | `entity`, `domain: media_player`, `multiple: true` | Pflicht |
| `message` Text | – | ja | `text`, `multiline: true` | „Achtung, Alarm!“ |
| `simulated_prefix` Vorspann beim Probealarm | – | ja | `text` | „Probealarm.“ |
| `run_on_simulated` Auch beim Probealarm | ja | ja | `boolean` | an |
| `extra_conditions` Zusätzliche Bedingungen | ja | ja | `condition` | `[]` |

- **Licht:** `light.turn_on` mit `target: !input light_target` und `brightness_pct`.
- **Durchsage:** `tts.speak` mit `target.entity_id` = Sprachausgabe, `media_player_entity_id`
  = Lautsprecher und dem Text. Beim Probealarm steht `simulated_prefix` davor. Home Assistant
  spielt den Text als Ansage ab (`announce`) [5].
- **Bedingungen:** Vorlage für die Zustände, dann `{{ run_on_simulated or not is_simulated }}`,
  dann `condition: and` mit `conditions: !input extra_conditions`. Damit lässt sich etwa die
  Durchsage nachts abschalten.
- **Mehrere Personen:** Eine Automation genügt. Werden zwei Personen kurz nacheinander
  alarmiert, beginnt die Durchsage von vorn; das steht in der Beschreibung.

## Blueprint 3: Handy-Meldung mit Zusagen und Absagen

### Eingaben

| Eingabe | Selektor | Standard |
|---|---|---|
| `alarm_entity` Alarm-Entität der Person | `entity`, Filter wie oben, **nur eine** | Pflicht |
| `notify_device` Handy der Person | `device`, Filter `integration: mobile_app` | Pflicht |
| `valid_minutes` Antwort möglich für | `number` 1 bis 240, Minuten | 30 |
| `require_unlock` Nur bei entsperrtem Handy | `boolean` | aus |
| `alarm_title`, `alarm_message` | `text` | „Alarm“, „Du wurdest über FF Agent alarmiert.“ |
| `accept_title`, `reject_title` | `text` | „Zusagen“, „Absagen“ |
| `simulated_title_prefix` | `text` | „Probealarm:“ |
| `accepted_message` | `text` | „Zusage an FF Agent gesendet.“ |
| `rejected_message` | `text` | „Absage an FF Agent gesendet.“ |
| `failed_message` | `text` | „Unklar, ob die Rückmeldung angekommen ist. Bitte in FF Agent prüfen und dort antworten.“ |
| `simulated_message` | `text` | „Probealarm: Der Knopf funktioniert. An FF Agent wurde nichts gesendet.“ |

Die Texte liegen in einem eingeklappten Abschnitt „Texte“ (`collapsed: true`); dafür braucht
jede Eingabe einen Standardwert [3].

### Richtiger Eintrag, richtige Meldung

- **Der Eintrag wird nicht abgefragt, sondern abgeleitet:** `config_entry_id(alarm_entity)` [6].
  So kann niemand die Alarm-Entität von Person A mit dem Eintrag von Person B kombinieren.
- **Eine Automation je Person und Handy.** Zwei Handys einer Person: zwei Automationen, die an
  denselben Eintrag antworten. Teilen sich zwei Personen ein Gerät, trennt der `tag` die
  Meldungen; der Titel sollte dann den Namen nennen.
- **Aktions-IDs sind je Lauf eindeutig:** `FF_AGENT_ACCEPT_<context.id>` und
  `FF_AGENT_REJECT_<context.id>`, wie in der Doku der Companion-App empfohlen [7].
- **`tag`:** `ff_agent_<entry_id>`. Ein neuer Alarm ersetzt so die alte Meldung.

### Veraltete Meldungen

1. Nur der wartende Lauf reagiert auf seine IDs. Nach Ablauf, neuem Alarm, Neustart oder
   Neuladen der Automationen ist jeder alte Knopf **wirkungslos**, auch wenn die Meldung noch
   auf dem Handy steht.
2. Nach `valid_minutes` löscht der Lauf die Meldung (`clear_notification`). Android entfernt sie
   zusätzlich selbst über `timeout` [8].
3. Beim **Probealarm** ruft der Lauf nie `ff_agent.accept` oder `ff_agent.reject` auf. Das gilt
   auch, wenn der Probealarm beim Tippen schon beendet ist. Das Risiko „alte Handy-Meldung“
   aus dem Plan 261226-probealarm entfällt damit für den Blueprint.
4. Weil ein toter Knopf still bleibt, folgt auf jede Antwort eine Bestätigung. Fehlt sie, ist
   **unklar, ob die Antwort angekommen ist** (Zeitüberschreitung, Neustart, verlorene Push,
   neuer Alarm während der Anfrage). Beschreibung und README sagen: in FF Agent prüfen und
   dort antworten.
5. Ein Probealarm kann eine noch offene Meldung verdrängen; das steht in der Beschreibung.

Verworfen: ein dauerhafter Trigger auf die Knöpfe. Er überstünde einen Neustart, ließe aber
auch alte Meldungen echte Rückmeldungen senden.

### Ablauf

Gekürzt um Aliase und den Block `blueprint:`.

```yaml
mode: restart
triggers:
  - trigger: state
    entity_id: !input alarm_entity
    not_from: unavailable
    not_to: [unavailable, unknown]
conditions:
  - "{{ trigger.from_state is not none and trigger.to_state is not none }}"
variables:
  alarm_entity: !input alarm_entity
  entry_id: "{{ config_entry_id(alarm_entity) }}"
  is_simulated: ...  # siehe „Gemeinsame Regeln“
  valid_minutes: !input valid_minutes
  # dazu alarm_title und die vier Ergebnistexte als Variablen
actions:
  - variables:
      tag: "ff_agent_{{ entry_id }}"
      accept_id: "FF_AGENT_ACCEPT_{{ context.id }}"
      reject_id: "FF_AGENT_REJECT_{{ context.id }}"
      reply_sent: false
  - domain: mobile_app
    type: notify
    device_id: !input notify_device
    title: "{{ simulated_title_prefix ~ ' ' if is_simulated else '' }}{{ alarm_title }}"
    message: !input alarm_message
    data:
      tag: "{{ tag }}"
      ttl: "{{ (valid_minutes * 60 * 1000) | int }}"  # Android, Millisekunden
      priority: high            # Android
      timeout: "{{ (valid_minutes * 60) | int }}"  # Android, Sekunden
      push:
        interruption-level: time-sensitive  # iOS
      actions:
        - action: "{{ accept_id }}"
          title: !input accept_title
          authenticationRequired: !input require_unlock
        - action: "{{ reject_id }}"
          title: !input reject_title
          authenticationRequired: !input require_unlock
  - wait_for_trigger:
      - trigger: event
        event_type: mobile_app_notification_action
        event_data:
          action: "{{ accept_id }}"
      - trigger: event
        event_type: mobile_app_notification_action
        event_data:
          action: "{{ reject_id }}"
    timeout:
      minutes: !input valid_minutes
    continue_on_timeout: true
  - if: "{{ wait.trigger is none }}"
    then:
      - ...  # mobile_app notify: message clear_notification, data.tag
      - stop: "Keine Antwort"
  - variables:
      accepted: "{{ wait.trigger.event.data.action == accept_id }}"
  - if: "{{ is_simulated }}"
    then:
      - ...  # mobile_app notify: simulated_message, gleicher tag
      - stop: "Probealarm"
  - continue_on_error: true
    sequence:
      - if: "{{ accepted }}"
        then:
          - action: ff_agent.accept
            data:
              config_entry_id: "{{ entry_id }}"
        else:
          - action: ff_agent.reject
            data:
              config_entry_id: "{{ entry_id }}"
      - variables:
          reply_sent: true
  - ...  # mobile_app notify, gleicher tag: accepted_/rejected_message oder failed_message
```

- **Fehler beim Senden:** `continue_on_error` steht am äußeren `sequence`. Scheitert die
  Rückmeldung, entfällt der Rest des Blocks, `reply_sent` bleibt `false`, und die
  Fehlermeldung geht raus [9]. Der Fehler steht weiterhin im Log und in der Ablaufverfolgung.
- **`ttl`** verfällt mit der Antwortzeit und zählt in Millisekunden: Das Push-Gateway reicht
  den Wert an das Firebase-Admin-SDK weiter [11]. `ttl: 0` aus der Companion-Doku verwirft es
  (`if (req.body.data.ttl)`), dann gälte der Standard von vier Wochen. `priority: high` sorgt
  für die sofortige Zustellung.
- **Verkehrsmittel und Standort** gibt der Blueprint nicht an. Es gelten die Optionen des
  Eintrags.
- **Datenschutz:** Die Meldung läuft über die Push-Dienste von Apple bzw. Google. Sie enthält
  keine Einsatzdaten, der `tag` nur die zufällige Eintrags-ID.

## Umsetzung

1. Die sechs Blueprint-Dateien anlegen. Kopf jeweils mit `name`, `description`, `domain`,
   `author: rauchstefan`, `source_url`, `homeassistant.min_version`. Hinweis in jeder
   Beschreibung: inoffizielles Projekt, kein Ersatz für die offizielle Alarmierung.
2. Keine neuen Testabhängigkeiten: Das Paket `mobile_app` importiert Cloud, Kamera,
   Konversation und weitere Bibliotheken, ein Pin von `PyNaCl` reicht nicht. Der Test setzt
   ein leeres Paket an seine Stelle und lädt die echte Datei `device_action.py`.
3. `tests/test_blueprints.py` anlegen (siehe unten).
4. `tests/test_metadata.py`: `blueprints/**/*.yaml` in die Prüfung auf den Herstellernamen
   aufnehmen.
5. `tests/test_entities.py`: Test ergänzen, dass der **erste** Alarm (`unknown` zu Zeitstempel)
   die Beispiel-Automation mit dem README-Filter startet.
6. `README.md` (de und en):
   - Neuer Abschnitt „Blueprints“ vor den Beispiel-Automationen: je Vorlage ein
     Satz, der Knopf (deutscher Teil auf `_de`, englischer auf `_en`) und die Felder; dazu Import, Aktualisieren per „Erneut importieren“, eine
     Automation je Person und Handy, „Ohne Bestätigung ist unklar, ob die Antwort angekommen ist“.
   - Beispiel 2 (Meldung mit festen Aktions-IDs) durch den Verweis auf den Blueprint ersetzen.
   - `unknown` aus allen `not_from` und dem Hinweis „Pflichtfilter“ entfernen, Grund nennen.
   - „Alte Handy-Meldung“ unter „Weitere Hinweise“ auf eigene Automationen einschränken.
7. `docs/architektur.md`: Filterregel korrigieren, Ordner `blueprints/` und die Regel „eine alte
   Meldung sendet nie“ ergänzen.
8. `CHANGELOG.md` unter `[Unreleased]`, de und en: Blueprints und der korrigierte Filter, mit dem
   Rat, ihn in bestehenden Automationen anzupassen.
9. `docs/quality-scale.md`: Nachweis bei `docs-examples` ergänzen.

## Tests und CI

`pytest` läuft bereits in `tests.yml`; ein neuer Workflow ist nicht nötig. Das Laden folgt dem
Muster aus Home Assistant selbst: `DomainBlueprints._load_blueprint` patchen und die Automation
mit `use_blueprint` einrichten [10].

**Statisch, für jede Datei im Ordner**
1. `models.Blueprint(..., expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA)` lädt;
   `validate()` liefert `None`. Das findet benutzte, aber nicht definierte Eingaben.
2. Jede definierte Eingabe wird benutzt (`yaml_util.extract_inputs`). Home Assistant prüft das
   nicht.
3. `min_version` gleich `hacs.json`, `source_url` passt zum Pfad, `mode` ist `restart`.
4. Jede Datei hat genau einen Import-Knopf im README-Teil ihrer Sprache. Solange die README
   noch keinen Knopf hat, wird der Test übersprungen. Kein Link zur FF-Agent-Website.
5. Beide Sprachfassungen haben dieselbe Logik (siehe „Sprache“).

**Verhalten, mit der echten Integration und `async_mock_service`**

5. Alle drei: Erster Alarm löst aus; Reload und Wiedereinschalten der Entität nicht.
6. Licht und Durchsage: Aufrufdaten stimmen; Probealarm mit `run_on_simulated` an und aus;
   Zusatzbedingung blockiert; leere Zusatzbedingung lässt durch; zwei Entitäten.
7. Fehlt `simulated`, gilt der Alarm als echt.
8. Meldung, echter Alarm: Zusagen und Absagen senden genau einen Request, danach die passende
   Bestätigung mit demselben `tag`.
9. Zwei Personen: Ein Tippen bei B sendet nur an die Rückmelde-URL von B.
10. Fremde oder alte Aktions-ID: kein Request. Neuer Alarm: neue IDs, alte ohne Wirkung.
11. Ablauf: `clear_notification` geht raus, ein späteres Tippen sendet nichts.
12. Probealarm: Tippen während und nach dessen Ende sendet nichts, `simulated_message` kommt.
    Ebenso nach einem Start von Hand (`automation.trigger`).
13. Fehler beim Senden (HTTP 500, Timeout, Eintrag nicht geladen): `failed_message`, keine
    Bestätigung.
14. Echter Alarm während der Lauf des Probealarms wartet: neue Meldung, Zusage wird gesendet.

Die Nummern der Verhaltenstests (5 bis 14) sind unabhängig von den statischen.
Für die Meldung `webhook_id_from_device_id` und `get_notify_service` in
`homeassistant.components.mobile_app.device_action` patchen und die Notify-Action mocken. So
prüft der Test die gerenderten Daten. Wartende Läufe nicht mit `async_block_till_done` abwarten,
sondern wie im Core-Test mit kurzen `asyncio.sleep(0)`-Schleifen.

**Nicht automatisch prüfbar:** Darstellung und Knöpfe auf Android und iOS. Der Nutzer prüft das
nach dem Merge mit dem Probealarm; dabei geht nichts an FF Agent.

## Risiken

- **Neustart in der Antwortzeit:** Der Lauf endet, die Knöpfe sind tot und bestätigen nichts.
  README und Beschreibung nennen das; Zusagen geht weiter über Button oder FF Agent.
- **Zustellung ist nicht garantiert.** Energiesparen auf Android kann Meldungen trotz `ttl` und
  `priority` verzögern. Der Blueprint ist kein Ersatz für die offizielle Alarmierung.
- **Knöpfe am Sperrbildschirm:** Ohne `require_unlock` kann jeder antworten, der das Handy hält.
  Android unterstützt die Sperre ab Version 12 [7].
- **Erfolg heißt nur HTTP 2xx** (Annahme A7). Deshalb „gesendet“, nicht „verbucht“.
- **Import vom Branch `main`:** Änderungen sind sofort öffentlich, auch ohne Release. Neue
  Funktionen der Integration dürfen Blueprints nur mit Rückfall für das letzte Release nutzen.
- **Erneutes Importieren** kann Automationen brechen, wenn Eingaben umbenannt werden. Schlüssel
  bleiben stabil, neue Eingaben bekommen einen Standardwert.
- Der eigene Auslöser (3/7) ersetzt später den `state`-Trigger; Dateien und Eingaben bleiben.

## Definition of Done

- [ ] Drei Blueprints wie oben in je zwei Sprachen, alle Testfälle vorhanden, CI grün, Abdeckung mindestens 95 %.
- [ ] Test belegt: Eine Antwort geht nur an den Eintrag der Person, eine alte Meldung und ein
      Probealarm senden nie etwas.
- [ ] README mit sechs Import-Knöpfen (de und en), falscher Filter überall korrigiert.
- [ ] Kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] CHANGELOG, `docs/architektur.md`, `docs/quality-scale.md` aktualisiert.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
- [ ] Nach dem Merge: Import über alle Knöpfe einmal geprüft.

## Quellen (abgerufen 2026-12-26)

1. `homeassistant/components/blueprint/importer.py`, Tag 2026.3.0
2. https://my.home-assistant.io/create-link/ und https://www.home-assistant.io/integrations/my/
   (aus Suchergebnissen; der Redirect `blueprint_import` antwortet)
3. https://www.home-assistant.io/docs/blueprint/schema/, Selektoren:
   https://www.home-assistant.io/docs/blueprint/selectors/
4. https://www.home-assistant.io/building-blocks/variables/; Version 2025.4 nur aus
   Sekundärquellen, Test 8 sichert das Verhalten ab
5. `homeassistant/components/tts/services.py` und `entity.py`, Tag 2026.10.4
6. https://www.home-assistant.io/template-functions/config_entry_id/
7. https://companion.home-assistant.io/docs/notifications/actionable-notifications/
8. https://companion.home-assistant.io/docs/notifications/notifications-basic/; `ttl` und
   `priority`: https://companion.home-assistant.io/docs/notifications/critical-notifications/
9. `homeassistant/helpers/script.py` (`_handle_exception`), Tag 2026.3.0
10. `tests/components/automation/test_blueprint.py` und
    `homeassistant/components/blueprint/models.py`, Tag 2026.3.0; Geräte-Aktion:
    `homeassistant/components/mobile_app/device_action.py`, Tag 2026.10.4
 11. `home-assistant/mobile-apps-fcm-push`, `functions/android.js`, und
    `firebase/firebase-admin-node`, `messaging-api.ts` (`AndroidConfig.ttl`)
