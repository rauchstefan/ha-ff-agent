# Eigener Automations-Auslöser "Alarm eingegangen"

Stand: 2026-12-27 (alle Quellen an diesem Tag abgerufen). Kein Code geändert.

## 1. Fragestellung

Welche Form soll ein Auslöser "Alarm eingegangen" haben, ab welcher HA-Version ist sie
nutzbar, wie sieht die API aus, und feuert sie bei Reload, Neustart oder `unavailable`?

## 2. Kurzfazit

- Empfohlen: eigene Trigger-Plattform `trigger.py` mit `triggers.yaml`, Schlüssel
  `ff_agent.alarm_received`, Ziel = FF-Agent-Event-Entitäten.
- Läuft ab 2026.3.0 ohne Labs-Schalter (belegt für das Backend und den Editor-Code).
- Device Triggers sind Alt-Bestand: neue werden laut HA-Doku nicht mehr angenommen.
- Wichtigster Fallstrick: Ab 2026.7 ruft Core `async_attach_runner` mit **zwei**
  Argumenten auf. Ohne `did_not_trigger=None` feuert der Trigger dort nie.
- `event.received` gibt es in 2026.3 nicht (2026.4–2026.6 nur Labs, ab 2026.7 Standard).

## 3. Befunde

Hinweis zur Belegqualität: Quelltexte wurden über WebFetch gelesen, das Inhalte durch ein
kleines Modell zusammenfasst. Zitierte Signaturen vor der Umsetzung am Original prüfen.
Die Entwicklerdoku leitet von developers.home-assistant.io auf
contributors.home-assistant.io weiter.

Basis der Core-Links: `https://github.com/home-assistant/core/blob/<tag>/homeassistant/`

### 3.1 Formen (Frage 1)

| Form | Status | Beleg |
|---|---|---|
| Trigger-Plattform (`trigger.py`, `async_get_triggers`, `triggers.yaml`) | empfohlen, laut Doku aber "jung" und noch häufig geändert | [Triggers and conditions](https://contributors.home-assistant.io/core/integrations/triggers-and-conditions/) |
| Device Trigger (`device_trigger.py`) | Bestand funktioniert weiter, neue Implementierungen werden nicht angenommen | [Device automations](https://contributors.home-assistant.io/core/integrations/device-automations/) |
| Eingebauter `event.received` | vorhanden ab 2026.4 | [Doku](https://www.home-assistant.io/triggers/event.received/), `components/event/trigger.py` |
| `state`-Trigger auf die Event-Entität | heutiger Weg, braucht die Filter | eigene Blueprints |

Abgeleitet: Die Aussage "nicht angenommen" ist eine Regel für Core. Technisch ginge ein
Device Trigger in einer Custom-Integration noch, sinnvoll ist er nicht.

### 3.2 Versionen (Frage 2)

- Purpose-specific Triggers: ab 2025.12 in Labs, ab 2026.7 Standard
  ([Release 2026.7](https://www.home-assistant.io/blog/2026/07/01/release-20267/)).
- 2026.3.0: Labs sperrt nur eine feste Liste von Core-Domains
  (`_EXPERIMENTAL_TRIGGER_PLATFORMS`, `components/automation/__init__.py`). `ff_agent`
  steht nicht darin, `event` auch nicht.
- 2026.3.0: `components/event/trigger.py` existiert nicht (HTTP 404).
- 2026.4.0: `event.received` existiert, `event` steht in der Labs-Liste.
- Frontend 20260304.0 (angenommen als Stand von 2026.3): Integrations-Trigger werden
  ohne Labs-Prüfung abonniert und angezeigt; nur der Reiter "Targets" hängt am Flag
  ([Dialog](https://github.com/home-assistant/frontend/blob/20260304.0/src/panels/config/automation/add-automation-element-dialog.ts)).

Änderungen seit 2026.3:

| Ab | Änderung | Folge für uns |
|---|---|---|
| 2026.7 | `async_attach_runner(run_action, did_not_trigger)`; in 2026.3 und 2026.6 nur `run_action` | **Bruch.** Parameter mit Default `None` aufnehmen. Praxisfall: [Saver PR #66](https://github.com/PiotrMachowski/Home-Assistant-custom-components-Saver/pull/66) |
| 2026.7 | mehrere Trigger-Schlüssel umbenannt, Optionen `any/last` zu `each/all` | betrifft uns nicht |
| 2026.9 | Validierung über Probatio; `import voluptuous` funktioniert weiter ([Blog](https://developers.home-assistant.io/blog/2026/09/30/probatio-validation-engine), nur Suchergebnis gelesen) | keine |
| 2026.12 (spätestens) | `helpers/trigger.py` ist ein Paket (`trigger/models.py`, `entity_trigger.py`) | Importe nur aus `homeassistant.helpers.trigger` (abgeleitet, Re-Export im Test prüfen) |
| 2027.1 | `visible`-Bedingungen für Felder in `triggers.yaml` ([Blog](https://contributors.home-assistant.io/blog/2026/12/18/action-trigger-condition-fields-visible/)) | nicht nötig; in 2026.3 nicht verwenden |

Ebenfalls: Das Flag `home_assistant_start` von `async_initialize_triggers` ist
abgekündigt (Entfernung 2027.8); betrifft Aufrufer, nicht Trigger-Plattformen.

Auch die Basisklassen für Entity-Trigger haben sich geändert (`_domain` in 2026.3,
`_domain_specs` und `StatelessEntityTriggerBase` in 2026.12). Abgeleitet: **Nicht** von
`EntityTriggerBase` erben, sondern direkt von `Trigger`.

### 3.3 API zum Tag 2026.3.0 (Frage 3)

Aus `helpers/trigger.py`:

```python
class Trigger(abc.ABC):
    @classmethod async def async_validate_config(cls, hass, config) -> ConfigType  # abstrakt
    def __init__(self, hass, config: TriggerConfig)
    async def async_attach_runner(self, run_action: TriggerActionRunner) -> CALLBACK_TYPE  # abstrakt

TriggerConfig(key: str, target: dict | None, options: dict | None)
run_action(extra_trigger_payload: dict, description: str, context: Context | None = None)

async def async_get_triggers(hass) -> dict[str, type[Trigger]]
```

Versionsübergreifend (abgeleitet):
`async def async_attach_runner(self, run_action, did_not_trigger=None)`.
`TriggerNotTriggeredReporter` gibt es in 2026.3 nicht, also nicht zur Laufzeit importieren.

Zielverfolgung, `helpers/target.py`:
`async_track_target_selector_state_change_event(hass, target_config, action, entity_filter=...)`,
`action` erhält `TargetStateChangedData(state_change_event, targeted_entity_ids)`.
In 2026.3 ist die Funktion synchron (`def`), in 2026.12 `async def` mit zusätzlichen
optionalen Parametern. **Das wäre ein zweiter Bruch** (ohne `await` käme ab der Änderung
eine Coroutine statt des Abmelde-Callbacks). Die Version der Umstellung ist unbekannt.
Umsetzung also: Ergebnis mit `inspect.isawaitable` prüfen, oder die Funktion nicht
verwenden und nur `entity_id`-Ziele mit `async_track_state_change_event` verfolgen.
Vorher am Original bestätigen.

`triggers.yaml` (Vorlage `components/button/triggers.yaml`), Vorschlag:

```yaml
alarm_received:
  target:
    entity:
      integration: ff_agent
      domain: event
```

Übersetzungen (Core: `components/button/strings.json`; bei uns `translations/de.json`
und `en.json`):

```json
"triggers": { "alarm_received": { "name": "...", "description": "..." } }
```

Optionale Felder stehen unter `fields` in `triggers.yaml` und in der Übersetzung.

`icons.json` (Vorlage `components/button/icons.json`):

```json
"triggers": { "alarm_received": { "trigger": "mdi:alarm-light" } }
```

Die genaue Form des Icon-Eintrags ist aus der Core-Konvention abgeleitet, die
Zusammenfassung der Datei zeigte sie nicht wörtlich.

### 3.4 Editor und Blueprints (Frage 4)

- Editor 2026.3: Gruppe nach Integration im Auslöser-Dialog. Unsere Manifest-Angabe ist
  `integration_type: service`; in welcher Rubrik die Gruppe landet, ist zu testen. Mit
  Labs bzw. ab 2026.7 auch über das Ziel wählbar.
- YAML (Schreibweise wie bei `event.received`):

```yaml
triggers:
  - trigger: ff_agent.alarm_received
    target:
      entity_id: event.beispiel_alarm
```

- Blueprint (abgeleitet, ungetestet): vorhandenen Eingang `alarm_entities` (Entity-Selektor,
  `multiple: true`) behalten und als `target: {entity_id: !input alarm_entities}`
  einsetzen. So bleiben bestehende Automationen beim Blueprint-Update gültig.
  Ein `target`-Selektor direkt im Trigger ist nicht belegt.
- `min_version: 2026.3.0` kann bleiben.

### 3.5 unavailable, Reload, Neustart (Frage 5)

| Form | Verhalten | Güte |
|---|---|---|
| `event.received` 2026.4, 2026.5 | feuert nicht, wenn vorher `unavailable`; neuer Zustand darf nicht `unavailable`/`unknown` sein; `unknown` als Ausgang erlaubt | belegt, `components/event/trigger.py` |
| `event.received` 2026.12 | gleich (`StatelessEntityTriggerBase`), fehlende Zustände (`None`) werden übersprungen | belegt, `helpers/trigger/entity_trigger.py` |
| Basis `EntityTriggerBase` 2026.3 | verwirft Ausgang `unavailable` **und** `unknown`; `button.pressed` überschreibt das, damit der erste Druck zählt | belegt |
| Device Trigger / `state` | keine eingebaute Filterung | bekannt aus den eigenen Blueprints |
| Eigener `Trigger` | so gut wie unsere Filter | Entwurf |

Antwort: Der eingebaute Event-Trigger feuert beim Wiederherstellen nicht. Das beruht
darauf, dass HA eine entladene Entität als `unavailable` führt und sie danach mit dem
alten Zeitstempel zurückkommt (abgeleitet aus HA-Grundverhalten und unserem bisherigen
Filter, nicht per Lauf geprüft). Eine eigene Restore-Behandlung hat der Code nicht.

Filter für den eigenen Trigger (abgeleitet):
- `from_state` und `to_state` nicht `None` (Aktivieren, Umbenennen)
- `from_state.state != "unavailable"`; `unknown` bleibt erlaubt (erster Alarm)
- `to_state.state` nicht `unavailable`/`unknown`
- `from_state.state != to_state.state`
- `event_type == "alarm"`

## 4. Offene Punkte

- Keine Laufzeitprüfung möglich (lokal kein Python). Editor-Darstellung in 2026.3 nur am
  Frontend-Code belegt.
- Version, ab der `async_track_target_selector_state_change_event` asynchron ist.
- Nur der Nutzer: Soll die Mindestversion bei 2026.3.0 bleiben? Sollen "simuliert" und
  "Probealarm" als Trigger-Optionen wählbar sein oder wie bisher Blueprint-Bedingungen
  bleiben?

## 5. Empfehlung

1. `ff_agent.alarm_received` als eigene `Trigger`-Klasse, direkt von `Trigger` abgeleitet,
   zustandsbasiert auf den Event-Entitäten mit den Filtern aus 3.5. Kein Dispatcher-Signal,
   damit die Zielauswahl und deaktivierte Entitäten wie erwartet wirken.
2. `did_not_trigger=None` von Anfang an.
3. Als Payload mindestens `entity_id`, `from_state`, `to_state` liefern, damit die
   Vorlagen der Blueprints (`trigger.to_state...`) unverändert funktionieren.
4. Kein Device Trigger.
5. CI zusätzlich gegen die aktuelle HA-Version laufen lassen (falls noch nicht), mit Tests
   für Reload, Neustart/Restore, ersten Alarm und Deaktivieren/Umbenennen.
6. Nur `event.received` zu dokumentieren wäre die Alternative ohne Code, setzt aber
   2026.7 voraus und filtert weder "simuliert" noch "Probealarm".
