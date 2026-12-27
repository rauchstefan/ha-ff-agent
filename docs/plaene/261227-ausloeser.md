# Plan 261227: Eigener Auslöser „Alarm eingegangen“

- **TODO:** 261226-ausloeser (Funktionspaket 3/7), ein eigener PR, Squash-Merge nach Gate.
- **Ziel:** Automationen hören mit `ff_agent.alarm_received` auf Alarme, ohne die Filter für
  `unavailable`, `unknown` und fehlende Zustände selbst zu bauen.
- **Grundlage:** `docs/recherche/261227-ausloeser.md`
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Für
  Auslöser gibt es keine eigene Regel; betroffen sind `icon-translations` und `docs-examples`.

**Nicht-Ziele:** keine Änderung an den Blueprints, an `event.py`, `alarm.py`, `manifest.json`
oder `hacs.json`; kein Device Trigger; keine eigenen Bedingungen (`condition.py`).

## Geprüfte Schnittstellen

Gelesen an den Rohdateien der Tags, über WebFetch. Das Werkzeug gibt Auszüge wieder, nicht die
ganze Datei; den Beweis liefern die beiden CI-Läufe (siehe „CI“).

| Punkt | 2026.3.0 | 2026.10.4 (CI) | 2026.12.3 (aktuell) |
|---|---|---|---|
| Aufruf durch Core | `async_attach_runner(run_action)` | `async_attach_runner(run_action, did_not_trigger)`, positional | wie 2026.10.4 |
| `async_track_target_selector_state_change_event` | `def`, liefert den Abmelde-Callback | `async def` | `async def` |
| Vierter Parameter `entity_filter(set[str]) -> set[str]` | ja | ja | ja |
| `run_action(payload, description, context=None)` | ja | nicht einzeln geprüft | ja |
| `TriggerConfig(key, target, options)` | ja | nicht einzeln geprüft | ja |
| `helpers/trigger` | Modul | Paket | Paket, `Trigger`, `TriggerConfig`, `TriggerActionRunner` in `__all__` |

- Eine Klasse mit nur einem Argument scheitert ab der neuen Signatur beim Anhängen mit
  `TypeError`. Der Parameter `did_not_trigger=None` ist deshalb Pflicht.
- Bis 2026.3 darf das Ergebnis der Zielverfolgung nicht erwartet werden (`await`), später muss es.
  Lösung: `inspect.isawaitable`.
- Core übergibt der Klasse nur `target` und `options` zur Prüfung.

## Entscheidungen

### 1. Optionen

Ein Ziel (Pflicht) und ein Feld `alarm_type`:

| Wert | de | Feuert bei |
|---|---|---|
| `all` (Standard) | Einsatz und Probealarm | jedem Event der Entität |
| `mission` | Nur Einsatz | `scheduled_test` falsch oder nicht vorhanden |
| `scheduled_test` | Nur Probealarm | `scheduled_test` wahr |

- **Standard `all`:** Er entspricht den Blueprints (beide Schalter an). Vor allem verpasst er
  keinen echten Einsatz: Im Zeitfenster eines Termins gilt auch ein echter Einsatz als
  Probealarm. Wer `mission` wählt, nimmt das bewusst in Kauf; die Feldbeschreibung sagt es.
- **Simulierte Alarme feuern immer**, passend zu ihrer Art: „Einsatz testen“ bei `all` und
  `mission`, „Probealarm testen“ bei `all` und `scheduled_test`. Sie sind dafür da, genau diese
  Automation zu testen. Ein Schalter dagegen ließe den Test still ins Leere laufen, was wie ein
  Fehler aussähe. Wer Tor oder Sirene beim Test auslassen will, nutzt die Bedingung
  `{{ not trigger.simulated }}`. Damit bleibt der Schalter `run_on_simulated` abbildbar.
- Die Werte `mission` und `scheduled_test` sind dieselben wie bei `ff_agent.simulate_alarm`.

### 2. Daten in `trigger.*`

| Schlüssel | Inhalt |
|---|---|
| `entity_id` | ausgelöste Event-Entität |
| `simulated` | `bool`, fehlendes Attribut ergibt `false` |
| `scheduled_test` | `bool`, fehlendes Attribut ergibt `false` |
| `from_state`, `to_state` | wie bei Core-Auslösern; vorhandene Vorlagen laufen weiter |

- `platform`, `id`, `idx`, `alias` und `description` ergänzt Core.
- Der Eintrag steht nicht darin: `{{ config_entry_id(trigger.entity_id) }}` liefert ihn.
- Die Daten landen im Automations-Trace. Es sind nur Werte, die der Zustand schon enthält;
  keine Einsatzdaten, keine Geheimnisse. Der Auslöser schreibt keine Logs.

### 3. Blueprints bleiben beim `state`-Auslöser

- **Grund:** `min_version` prüft Home Assistant, nicht die Version der Integration. Ein
  unbekannter Auslöser macht die ganze Automation ungültig, einen Rückfall im YAML gibt es nicht.
  Wer 1.0.0 nutzt und neu importiert, bekäme bei einem Alarm nichts. Das gilt auch noch nach dem
  Release für alle, die nicht aktualisiert haben. Der Nutzen wäre dagegen nur kürzeres YAML, denn
  die Filter der Blueprints sind bereits getestet.
- **Absicherung:** Ein statischer Test verbietet `ff_agent.`-Auslöser in `blueprints/`, bis diese
  Entscheidung bewusst geändert wird.
- **Falls später doch nötig:** neue Dateien unter neuem Namen anlegen, die alten unverändert
  lassen. Frühestens nach dem Release.
- **Verworfen:** Import-URL auf ein Release-Tag. `source_url` zeigte dann auf einen festen Stand,
  und „Erneut importieren“ brächte keine Korrekturen mehr.

### 4. Verhalten

Der Auslöser feuert nur, wenn alles zutrifft:

1. alter und neuer Zustand sind vorhanden,
2. der alte ist nicht `unavailable` (`unknown` ist erlaubt),
3. der neue ist weder `unavailable` noch `unknown`,
4. der Zeitstempel hat sich geändert,
5. `event_type` ist `alarm`,
6. `alarm_type` passt.

| Lage | Verhalten |
|---|---|
| Reload, Options-Änderung | `unavailable` und zurück zum alten Zeitstempel: feuert nicht (2, 3) |
| Neustart | HA hängt Auslöser erst nach dem Start an; lädt der Eintrag später, gilt 2 |
| Automation während eines aktiven Alarms neu geladen | feuert nicht nachträglich |
| Erster Alarm | `unknown` zu Zeitstempel: feuert |
| Neuer Eintrag | Anlegen feuert nicht (1). Ist sein Gerät, Bereich oder Label das Ziel, folgt die Zielverfolgung der Registry, und sein erster Alarm feuert. Eine einzelne Entität muss der Nutzer im Ziel ergänzen |
| Deaktivieren, Aktivieren, Umbenennen | feuert nicht (1, 4) |
| Wiederholung binnen 30 s | kein Event, also feuert nichts; der Auslöser hat **keine eigene** Dedup |
| Zwei Personen im Ziel | je Person einmal; `trigger.entity_id` unterscheidet sie |
| Eingang von FF Agent während eines Tests | feuert erneut, mit `simulated: false` |

**Bekannte Grenze (wie bisher):** Die Event-Entität meldet sich vor den Binary-Sensoren. Eine
Bedingung auf „Einsatz aktiv“ kann den alten Stand sehen; die README verweist auf `trigger.*`.

## Umsetzung

Alle Pfade unter `custom_components/ff_agent/`, soweit nicht anders genannt.

1. **`const.py`:** `TRIGGER_ALARM_RECEIVED = "alarm_received"`, `CONF_ALARM_TYPE = "alarm_type"`,
   `ALARM_TYPE_ALL = "all"`, `ALARM_TYPES = (ALARM_TYPE_ALL, KIND_MISSION, KIND_SCHEDULED_TEST)`.
2. **`trigger.py`** (neu), direkt von `Trigger` abgeleitet. Importe nur aus
   `homeassistant.helpers.trigger` und `homeassistant.helpers.target`. Kern:

   ```python
   _SCHEMA = vol.Schema(
       {
           vol.Required(CONF_TARGET): cv.TARGET_FIELDS,
           vol.Optional(CONF_OPTIONS, default=dict): {
               vol.Optional(CONF_ALARM_TYPE, default=ALARM_TYPE_ALL): vol.In(ALARM_TYPES)
           },
       }
   )


   class AlarmReceivedTrigger(Trigger):
       @classmethod
       async def async_validate_config(cls, hass, config):
           return _SCHEMA(config)

       def __init__(self, hass, config):
           super().__init__(hass, config)
           self._hass = hass
           self._target = config.target
           self._alarm_type = config.options[CONF_ALARM_TYPE]

       def _entity_filter(self, entities: set[str]) -> set[str]:
           # Only the alarm entities: a device has buttons and sensors as well.
           registry = er.async_get(self._hass)
           return {
               entity_id
               for entity_id in entities
               if split_entity_id(entity_id)[0] == EVENT_DOMAIN
               and (entry := registry.async_get(entity_id)) is not None
               and entry.platform == DOMAIN
           }

       # Home Assistant passes did_not_trigger in newer versions only (not in 2026.3).
       async def async_attach_runner(self, run_action, did_not_trigger=None):
           @callback
           def _state_changed(data: TargetStateChangedData) -> None:
               event = data.state_change_event
               from_state = event.data["old_state"]
               to_state = event.data["new_state"]
               if not _is_new_alarm(from_state, to_state):
                   return
               scheduled_test = bool(to_state.attributes.get(ATTR_SCHEDULED_TEST, False))
               if self._alarm_type != ALARM_TYPE_ALL and scheduled_test != (
                   self._alarm_type == KIND_SCHEDULED_TEST
               ):
                   return
               run_action({...}, f"alarm of {to_state.entity_id}", event.context)

           unsubscribe = async_track_target_selector_state_change_event(
               self._hass, self._target, _state_changed, self._entity_filter
           )
           # A plain function in 2026.3, a coroutine function in newer versions.
           if inspect.isawaitable(unsubscribe):
               unsubscribe = await unsubscribe
           return unsubscribe


   async def async_get_triggers(hass):
       return {TRIGGER_ALARM_RECEIVED: AlarmReceivedTrigger}
   ```

   `_is_new_alarm(from_state, to_state)` ist eine Modulfunktion mit den Regeln 1 bis 5. Vollständig
   typisieren; `TriggerNotTriggeredReporter` gibt es in 2026.3 nicht, also `did_not_trigger: Any`.
3. **`triggers.yaml`** (neu):

   ```yaml
   alarm_received:
     target:
       entity:
         integration: ff_agent
         domain: event
     fields:
       alarm_type:
         required: true
         default: all
         selector:
           select:
             translation_key: alarm_type
             options:
               - all
               - mission
               - scheduled_test
   ```

   Kein `visible` (erst ab 2027.1).
4. **`icons.json`:** `"triggers": {"alarm_received": {"trigger": "mdi:alarm-light"}}`.
5. **`translations/de.json`, `en.json`:**

   | Schlüssel | de | en |
   |---|---|---|
   | `triggers.alarm_received.name` | Alarm eingegangen | Alarm received |
   | `triggers.alarm_received.description` | Startet bei jedem neuen Alarm, auch bei einem Test aus Home Assistant. Neuladen und Neustart lösen ihn nicht aus. | Triggers on every new alarm, including a test from Home Assistant. A reload or restart does not trigger it. |
   | `triggers.alarm_received.fields.alarm_type.name` | Art des Alarms | Kind of alarm |
   | `triggers.alarm_received.fields.alarm_type.description` | Im Zeitfenster eines geplanten Probealarms gilt auch ein echter Einsatz als Probealarm. „Nur Einsatz“ bleibt dann still, bis die eingestellte Zahl an Eingängen überschritten ist. | In the time window of a scheduled test, a real mission counts as a test as well. "Missions only" then stays silent until the set number of calls is exceeded. |
   | `selector.alarm_type.options.all` | Einsatz und Probealarm | Missions and scheduled tests |
   | `selector.alarm_type.options.mission` | Nur Einsatz | Missions only |
   | `selector.alarm_type.options.scheduled_test` | Nur Probealarm | Scheduled tests only |

6. **CI, `.github/workflows/tests.yml`** (im Repo-Stamm): siehe „CI“.
7. **Doku (`doku`):**
   - `README.md`, de und en: Der Auslöser wird der empfohlene Weg, mit Optionen, Daten,
     Verhalten bei Tests und dem Hinweis „ab der Version nach 1.0.0“. Die drei Beispiele je Sprache
     mit Event-Filter umstellen: Licht an (ohne Option), „ohne geplanten Probealarm“
     (`alarm_type: mission`), „nur echter Alarm“ (`mission` plus `{{ not trigger.simulated }}`).
     Der Kasten „Pflichtfilter“ bleibt für `state`-Auslöser, mit einem vollständigen Beispiel für
     1.0.0. Bei „Ausführen“ fehlen die `trigger`-Daten; das Beispiel mit `simulated` prüft sie nur
     in Bedingungen, die „Ausführen“ überspringt. Beispiel:

     ```yaml
     triggers:
       - trigger: ff_agent.alarm_received
         target:
           entity_id: event.ff_agent_alarm
         options:
           alarm_type: mission
     ```
   - `CHANGELOG.md` unter `[Unreleased]`, de und en.
   - `docs/architektur.md`: `trigger.py` und `triggers.yaml` in die Struktur; Abschnitt „Auslöser“
     mit den Regeln aus 1, 2 und 4; Blueprint-Regel aus 3; Fallstrick „beide API-Stände“ mit der
     Tabelle oben. Damit ist kein ADR nötig.

## CI

Heute testet die CI nur gegen **HA 2026.10.4** (`pytest-homeassistant-custom-component` 0.13.375).
Dort gilt schon der neue Stand beider Schnittstellen, der alte bliebe ungetestet.

- **Neuer Job `pytest-min`** („Pytest (minimum Home Assistant)“): installiert
  `pytest-homeassistant-custom-component==0.13.317` (HA **2026.3.1**; für 2026.3.0 gibt es in der
  Release-Liste kein Paket) und `habluetooth==5.8.0` (Pin von 2026.3.0), dann
  `pytest tests/test_trigger.py --no-cov`.
- Die Versionen stehen **direkt im Workflow**, nicht in einer `requirements*.txt`, damit Dependabot
  sie nicht anhebt. Kommentar mit Verweis auf `hacs.json`.
- Nur diese Datei, weil andere Tests neuere HA-Funktionen nutzen (etwa
  `async_get_device_by_identifier`, fehlt in 2026.3.0). `tests/test_trigger.py` darf das nicht.
- Der Job läuft damit auch durch Setup, Event-Plattform und Übersetzungen auf 2026.3. Findet er dort
  einen Fehler außerhalb des Auslösers, meldet `entwickler` ihn dem Projektleiter.
- **2026.12** ist nicht testbar, solange es kein Testpaket dafür gibt. Beide kritischen Signaturen
  sind dort gleich wie in 2026.10.4; neue Pakete bringt Dependabot.

## Testfälle (`tests/test_trigger.py`)

Echte Automation mit dem Auslöser, dazu die echte Integration; Aktion ist ein Mock-Service, der die
`trigger`-Daten festhält. Aufbau der Helfer wie in `tests/test_blueprints.py`.

1. Erster Alarm (`unknown` zu Zeitstempel) feuert einmal; ein zweiter nach 31 s erneut.
2. **Reload** nach einem Alarm: feuert nicht. Ein Alarm danach feuert.
3. **Neustart:** `CoreState.not_running`, Zustand aus dem Restore-Cache
   (`mock_restore_cache_with_extra_data`), dann Start: feuert nicht. Variante: Eintrag lädt erst
   nach dem Start. Ein Alarm danach feuert.
4. Deaktivieren, Aktivieren samt Reload, Umbenennen des Anzeigenamens: feuert nicht.
5. Automation neu laden, während „Einsatz aktiv“ an ist: feuert nicht.
6. Wiederholung binnen 30 s: feuert nicht.
7. Matrix: drei Werte von `alarm_type` mal vier Ereignisse (Einsatz, geplanter Probealarm, beide
   simuliert). Ohne `options` gilt `all`. Der Eingang über der Zahl zählt als `mission`.
8. Eingang von FF Agent während eines Tests: zweiter Lauf mit `simulated: false`.
9. Daten: `entity_id`, `simulated`, `scheduled_test`, `from_state`, `to_state`; fehlende Attribute
   ergeben `false`.
10. Ziel Gerät: ein Lauf je Alarm, kein Lauf durch Buttons oder Sensoren. Zwei Personen: je ein
    Lauf mit der richtigen `entity_id`.
11. Neuer Eintrag mit Label als Ziel, nach dem Anhängen angelegt und mit dem Label versehen: Das
    Anlegen feuert nicht, sein erster Alarm schon.
12. Fremde Event-Entität (`ntfy`) als Ziel: feuert nie.
13. Ungültiger `alarm_type` und fehlendes Ziel: Die Automation ist ungültig.
14. Automation ausschalten: Danach feuert nichts mehr (Abmeldung wirkt in beiden API-Ständen).
15. Signatur: `async_attach_runner` lässt sich mit einem und mit zwei Argumenten aufrufen
    (`inspect.signature(...).bind`).

**`tests/test_metadata.py`:** `triggers.yaml` gegen `ALARM_TYPES`, Übersetzungen (Name, Beschreibung,
Feld, Optionen) und Icon. **`tests/test_blueprints.py`:** kein Auslöser beginnt mit `ff_agent.`.

## Risiken

- **Schnittstelle ist jung** und kann sich wieder ändern. Dann hängt Core den Auslöser nicht an,
  und die Automation bleibt beim Alarm still. Gegenmaßnahmen: schlanke Klasse ohne
  Entity-Basisklassen, Tests an beiden Enden, Dependabot-PRs nur bei grünem `test_trigger.py`.
- **Editor-Darstellung** (Rubrik, Auswahl in 2026.3) ist nur am Frontend-Code belegt. Der Nutzer
  prüft sie nach dem Release in seiner Instanz.
- **Downgrade auf 1.0.0** macht Automationen mit dem Auslöser ungültig. Hinweis im CHANGELOG.
- **0.13.317 auf Python 3.14** ist nicht ausprobiert. Lässt es sich nicht installieren, nimmt
  `entwickler` 0.13.318 bis 0.13.320 (2026.3.2 bis 2026.3.4) und passt den `habluetooth`-Pin an.

## Definition of Done

- [ ] `ff_agent.alarm_received` verhält sich wie in 1, 2 und 4; alle Testfälle vorhanden.
- [ ] Tests belegen: Reload und Neustart lösen nicht aus, der erste Alarm schon.
- [ ] Beide pytest-Jobs (HA 2026.3.1 und 2026.10.4), ruff, hassfest und HACS grün; Abdeckung
      mindestens 95 %.
- [ ] Blueprints unverändert, der Schutztest ist da.
- [ ] de und en vollständig; kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] README, CHANGELOG und `docs/architektur.md` aktualisiert.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
