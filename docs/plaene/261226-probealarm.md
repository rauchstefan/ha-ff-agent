# Plan 261226: Probealarm nur in Home Assistant

- **TODO:** 261226-probealarm (Funktionspaket 1/7), ein eigener PR, Squash-Merge nach Gate.
- **Ziel:** Ein Button und eine Action lösen in Home Assistant einen Alarm aus, damit Nutzer
  ihre Automationen testen können. FF Agent erfährt davon nichts.
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen
  sind `action-setup`, `action-exceptions`, `docs-actions`, `entity-category`,
  `entity-translations`, `exception-translations` und `icon-translations`.

**Nicht-Ziele:** kein Sensor „Probealarm aktiv“, keine eigene Rücksetzzeit, kein Zähler für
Probealarme, keine Änderung am Options-Flow, an `manifest.json` oder an der Eintragsversion.

## Entscheidungen

### Begriffe und Namen

FF Agent kennt bereits „Testalarme“. Sie kommen über den echten Weg an und zählen hier als
echter Alarm. Damit beides nicht verwechselt wird, heißt die neue Funktion auf Deutsch immer
„Probealarm“ und auf Englisch „simulated alarm“, nie „test alarm“.

| Was | Schlüssel | de | en |
|---|---|---|---|
| Button | `simulate_alarm` | Probealarm auslösen | Simulate alarm |
| Action | `ff_agent.simulate_alarm` | Probealarm auslösen | Simulate alarm |
| Event-Attribut | `simulated` | Probealarm | Simulated alarm |

Der Button bekommt `EntityCategory.DIAGNOSTIC`. So steht er auf der Geräteseite getrennt von
„Zusagen“ und „Absagen“ und erscheint nicht in automatisch erzeugten Dashboards.

### a) Kennzeichnung: Attribut `simulated` am Event, Event-Typ bleibt `alarm`

- Die Event-Entität „Alarm“ meldet auch den Probealarm mit `event_type: alarm`. Das Attribut
  `simulated` ist beim Probealarm `true` und bei jedem echten Alarm `false`.
- **Grund:** Bestehende Automationen laufen beim Probealarm unverändert mit. Ein eigener
  Event-Typ ginge an allen Automationen vorbei, die auf `event_type: alarm` filtern.
- Wer etwas beim Probealarm auslassen will (Tor, Sirene), prüft
  `trigger.to_state.attributes.simulated`.
- Der Binary-Sensor „Alarm aktiv“ bleibt ohne Attribute.

### b) Echter Alarm und Probealarm

| Lage | Verhalten |
|---|---|
| Probealarm, kein Alarm aktiv | Event mit `simulated: true`, „Alarm aktiv“ an, Zusage und Absage gesperrt |
| Probealarm während eines Probealarms | Neues Event, Rücksetzzeit beginnt neu |
| Probealarm während eines echten Alarms | Abgelehnt mit Fehlermeldung; Zustand, Timer und Rückmeldung bleiben unberührt |
| Echter Alarm während eines Probealarms | Echter Alarm gewinnt immer: **keine Dedup-Prüfung**, Sperre weg, volle Rücksetzzeit, Event mit `simulated: false` |
| Echter Alarm nach einem beendeten Probealarm | Normaler Weg; der Probealarm hat das Dedup-Fenster nicht verändert |
| „Alarm zurücksetzen“ während eines Probealarms | Beendet ihn und hebt die Sperre auf |

- **Wechsel aus und wieder an:** Gewinnt ein echter Alarm, geht „Alarm aktiv“ kurz auf aus und
  sofort wieder an. Die README nennt den Trigger `to: "on"` auf diesen Sensor als Alternative.
  Bliebe der Sensor an, verpassten diese Automationen den echten Alarm.
- **Warum die Dedup-Prüfung ganz entfällt:** Beispiel: echter Alarm, von Hand zurückgesetzt,
  Probealarm, dann eine Wiederholung des echten Alarms, alles binnen 30 s. Als Wiederholung
  gezählt, bliebe die Zusage zu einem laufenden Einsatz gesperrt. Ein doppeltes Event ist das
  kleinere Übel.
- **Sperre:** Sie sitzt in `async_send_reply`, dem gemeinsamen Weg von Buttons und Actions.
  Sie wirft einen übersetzten `ServiceValidationError`, bevor ein Request entsteht. „Letzte
  Rückmeldung“ und die Rückmelde-Zähler ändern sich nicht. Stilles Überspringen ist
  verworfen, weil es wie eine gesendete Zusage aussähe.

### c) „Letzter Alarm“ und Alarmzähler

- „Letzter Alarm“ zeigt nur echte Alarme und bleibt beim Probealarm unverändert. Sonst stünde
  nach einem Neustart ein Probealarm als letzter Einsatz da.
- Der Probealarm nutzt ein **eigenes Dispatcher-Signal**, auf das nur die Event-Entität hört.
  `SIGNAL_ALARM`, `AlarmManager.last_alarm` und `alarms_total` bleiben echten Alarmen
  vorbehalten. Der Zähler (261226-alarmzaehler) muss deshalb nichts filtern.

### d) Rücksetzzeit, Reload, Neustart

- Es gilt dieselbe Rücksetzzeit wie beim echten Alarm (`reset_minutes`). So lässt sich auch
  testen, was beim Ausgehen passiert. Früher endet er über „Alarm zurücksetzen“.
- Reload und Neustart beenden den Probealarm und die Sperre, denn der `AlarmManager` startet
  leer. Es gibt nichts zu speichern oder zu migrieren.
- Die Event-Entität stellt danach ihr letztes Event samt `simulated` wieder her. Das Attribut
  beschreibt also das letzte Event, nicht „Probealarm läuft gerade“.

## Umsetzung

Alle Pfade unter `custom_components/ff_agent/`.

1. **`const.py`:** `SERVICE_SIMULATE_ALARM = "simulate_alarm"`, `ATTR_SIMULATED = "simulated"`,
   `SIGNAL_SIMULATED_ALARM = "ff_agent_simulated_alarm_{entry_id}"` (ohne Nutzdaten).
2. **`alarm.py`:**
   - Neues Feld `self.simulated = False`: Der aktive Alarm ist ein Probealarm.
   - Zwei Helfer ziehen Vorhandenes zusammen: `_async_activate(simulated)` setzt `active`,
     `simulated` und `active_until` und startet den Timer neu. `_async_end()` stoppt den Timer,
     setzt alle drei Felder zurück und sendet das State-Signal. `_async_reset` und
     `async_reset` nutzen `_async_end()`.
   - `async_handle_alarm`: Die Dedup-Prüfung läuft nur, wenn kein Probealarm aktiv ist.

     ```python
     if self.simulated:
         # A real alarm always wins. Off and on again, so that automations on the
         # binary sensor start as well.
         self._async_end()
     elif last is not None and ZERO <= received_at - last < DEDUP_WINDOW:
         ...  # unchanged
     ```
   - Neu `async_simulate() -> None`: Nach `async_shutdown` passiert nichts. Ist ein echter
     Alarm aktiv, `ServiceValidationError` mit `real_alarm_active`. Sonst
     `_async_activate(simulated=True)`, dann `SIGNAL_SIMULATED_ALARM`, dann das State-Signal.
     `last_alarm` und die Zähler nicht anfassen.
   - Reihenfolge der Signale beibehalten (Event vor Binary-Sensor), damit `simulated` schon
     stimmt, wenn der Binary-Sensor umschaltet.
3. **`event.py`:** Zusätzlich auf `SIGNAL_SIMULATED_ALARM` hören. Beide Handler rufen
   `_trigger_event(EVENT_TYPE_ALARM, {ATTR_SIMULATED: <bool>})` auf. Docstring anpassen: Das
   einzige Attribut ist `simulated`, weiterhin keine Einsatzdaten.
4. **`reply.py`:** Als erste Prüfung in `async_send_reply`: Ist
   `entry.runtime_data.alarm.simulated` gesetzt, `ServiceValidationError` mit
   `simulated_alarm_active`.
5. **`button.py`:** `SimulateAlarmButton` mit `EntityCategory.DIAGNOSTIC`; `async_press` ruft
   `self._manager.async_simulate()` auf.
6. **`services.py`, `services.yaml`:** Action `simulate_alarm` mit Pflichtfeld
   `config_entry_id`, gebaut wie `reset_alarm`.
7. **`diagnostics.py`:** `"simulated": alarm.simulated` im Block `alarm`.
8. **`icons.json`:** Button und Action mit `mdi:alarm-light-outline`.
9. **`translations/de.json` und `en.json`** (gleiche Schlüssel in beiden):

| Schlüssel | de | en |
|---|---|---|
| `entity.button.simulate_alarm.name` | Probealarm auslösen | Simulate alarm |
| `entity.event.alarm.state_attributes.simulated.name` | Probealarm | Simulated alarm |
| `services.simulate_alarm.name` | Probealarm auslösen | Simulate alarm |
| `services.simulate_alarm.description` | Löst nur in Home Assistant einen Alarm aus, damit du deine Automationen testen kannst. Sie laufen dabei wirklich. An FF Agent wird nichts gesendet. Zusagen und Absagen sind gesperrt, bis der Probealarm endet. | Triggers an alarm in Home Assistant only, so you can test your automations. They really run. Nothing is sent to FF Agent. Accepting and declining are blocked until the simulated alarm ends. |
| `services.simulate_alarm.fields.config_entry_id.name` | Eintrag | Entry |
| `services.simulate_alarm.fields.config_entry_id.description` | Der FF-Agent-Eintrag der Person, für die der Probealarm gilt. | The FF Agent entry of the person the simulated alarm is for. |
| `exceptions.simulated_alarm_active.message` | Gerade läuft ein Probealarm, deshalb wurde nichts an FF Agent gesendet. Beende ihn mit „Alarm zurücksetzen“, um wieder zu- oder absagen zu können. | A simulated alarm is running, so nothing was sent to FF Agent. End it with "Reset alarm" to accept or decline again. |
| `exceptions.real_alarm_active.message` | Gerade ist ein echter Alarm aktiv. Ein Probealarm ist erst möglich, wenn „Alarm aktiv“ aus ist. | A real alarm is active. You can simulate an alarm once "Alarm active" is off. |

10. **Doku:**
    - `README.md` (de und en):
      - Funktionsliste und Entitätentabelle ergänzen, neue Action beschreiben, die Zahl der
        Entitäten auf acht und der Buttons auf vier anheben.
      - „Sie löst keine Alarme aus“ präzisieren zu „Sie löst **in FF Agent** keine Alarme aus“,
        englisch entsprechend.
      - Neuer Abschnitt „Automationen testen“ mit den Hinweisen aus „Risiken“ und einer
        Beispiel-Bedingung auf `simulated`.
    - `CHANGELOG.md`: Eintrag unter `[Unreleased]`, de und en.
    - `docs/architektur.md`: Tabelle der Entitäten, Actions und die Regeln aus b) und c).
      „Von HA aus werden niemals Alarme ausgelöst“ präzisieren zu „in FF Agent“.
    - `docs/quality-scale.md`: Nachweise für die Actions ergänzen.

## Testfälle

**`tests/test_alarm.py` (AlarmManager)**
1. Probealarm: `active` und `simulated` an, `active_until` gesetzt, nur das Probealarm-Signal
   und ein State-Signal. `last_alarm`, `alarms_total` und `deduplicated_total` unverändert.
2. Nach der Rücksetzzeit und nach `async_reset()` sind `active` und `simulated` aus.
3. Zweiter Probealarm: erneutes Signal, der Timer läuft ab dem zweiten.
4. Echter Alarm 1 s nach dem Probealarm: `True`, `simulated` aus, `alarms_total == 1`, volle
   Rücksetzzeit, State-Signale für aus und an.
5. Echter Alarm, Reset, Probealarm, echter Aufruf, alles binnen 30 s: gilt als neuer Alarm.
6. Echter Alarm kurz nach einem beendeten Probealarm: neuer Alarm. Eine Wiederholung danach
   wird normal dedupliziert.
7. Probealarm während eines echten Alarms: `ServiceValidationError`; `active_until`,
   `last_alarm`, `simulated` und die Signale unverändert.
8. Probealarm nach `async_shutdown`: kein Signal, kein Timer.

**`tests/test_entities.py`, `tests/test_alarm_scenarios.py`**

9. Probealarm: Event mit `event_type: alarm` und `simulated: true`, Binary-Sensor an,
   „Letzter Alarm“ unverändert. Echter Alarm: `simulated: false`.
10. Die Beispiel-Automation auf das Event läuft beim Probealarm und danach beim echten Alarm.
    Dasselbe für eine Automation auf den Binary-Sensor mit `to: "on"`.
11. Reload während eines Probealarms: Binary-Sensor aus, Sperre weg, die Beispiel-Automation
    löst nicht erneut aus.
12. Echter Alarm über ntfy während eines Probealarms gewinnt (`tests/test_ntfy_source.py`).
13. Vorhandene Prüfungen anpassen: Attributmenge des Events um `simulated` erweitern,
    Unique-IDs um `_simulate_alarm`, 8 statt 7 Entitäten.

**`tests/test_button.py`, `tests/test_services.py`**

14. Button und Action lösen den Probealarm aus, `aioclient_mock.call_count == 0`.
15. Zusage und Absage, je über Button und Action, während eines Probealarms: Fehler
    `simulated_alarm_active`, kein HTTP-Aufruf, „Letzte Rückmeldung“ und Zähler unverändert.
16. Nach Reset und nach einem echten Alarm während des Probealarms wird die Zusage gesendet.
17. Probealarm bei echtem Alarm: Fehler `real_alarm_active`, die Zusage geht weiterhin.
18. Zwei Einträge: Ein Probealarm bei A sperrt B nicht.
19. `simulate_alarm` in die Parametrisierungen für unbekannten, fremden, nicht geladenen und
    fehlenden Eintrag aufnehmen. Button-Namen de/en und `EntityCategory.DIAGNOSTIC` prüfen.

**`tests/test_metadata.py`, `tests/test_diagnostics.py`**

20. Icons, Übersetzungen, `services.yaml` und das Diagnosefeld `simulated` prüfen.

## Risiken

- **Automationen laufen wirklich.** Tore, Sirenen und Durchsagen gehen los. Die README sagt
  das deutlich und zeigt die Bedingung auf `simulated`.
- **Noch laufende Automation blockiert den echten Alarm.** Im Modus `single` startet eine
  Automation nicht neu, solange ihr Lauf vom Probealarm noch wartet. Die README empfiehlt
  `mode: restart`; die Blueprints (2/7) sollten das übernehmen.
- **Zusage in einer Automation bricht ab.** Ruft eine Automation `ff_agent.accept` auf, endet
  sie beim Probealarm dort mit der Fehlermeldung. Das ist gewollt und steht in der README.
- **Alte Handy-Meldung.** Tippt jemand nach dem Ende des Probealarms in dessen Meldung auf
  „Zusagen“, geht eine echte Rückmeldung an FF Agent. Die Integration kann die Herkunft des
  Tippens nicht erkennen. Die README rät, die Meldung nach dem Test zu löschen.
- **Lange Rücksetzzeit** (bis 24 h) heißt lange Sperre, falls ein echter Alarm Home Assistant
  nicht erreicht. Die Fehlermeldung nennt deshalb den Ausweg „Alarm zurücksetzen“.

## Definition of Done

- [ ] Verhalten wie in a) bis d), alle Testfälle vorhanden, CI grün, Abdeckung mindestens 95 %.
- [ ] Test belegt: Der Probealarm sowie Zusage und Absage währenddessen senden nichts.
- [ ] Test belegt: Ein echter Alarm gewinnt auch innerhalb von 30 s und hebt die Sperre auf.
- [ ] de und en vollständig; kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] README, CHANGELOG, `docs/architektur.md` und `docs/quality-scale.md` aktualisiert.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
