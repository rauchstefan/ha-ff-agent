# Plan 261227: Geplante Probealarme erkennen

- **TODO:** 261227-probealarm-zeitfenster, ein eigener PR vor 261226-ausloeser, Squash-Merge
  nach Gate.
- **Ziel:** Der Nutzer hinterlegt bis zu drei feste Probealarm-Termine. Alarme, die FF Agent
  in diesen Zeitfenstern schickt, schalten „Probealarm aktiv“ statt „Einsatz aktiv“. Optional
  gelten nur die ersten x Eingänge im Fenster als Probealarm, der nächste ist ein echter Alarm.
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen
  sind `action-setup`, `docs-actions`, `docs-configuration-parameters`,
  `docs-known-limitations`, `entity-category`, `entity-translations`,
  `exception-translations` und `icon-translations`.

**Entscheidungen des Nutzers (2026-12-27):**

- Zwei Binary-Sensoren „Probealarm aktiv“ und „Einsatz aktiv“. Ein Probealarm schaltet
  „Einsatz aktiv“ nicht ein. Erst der Eingang nach den ersten x schaltet **auch** „Einsatz
  aktiv“ ein.
- „Probealarm aktiv“ lässt sich zurücksetzen und endet sonst mit dem Zeitfenster.
- Eigener Sensor „Letzter Probealarm“, Schwelle und Eingangs-Sensor je Termin.
- Beim eigenen Test ist wählbar, welcher Sensor schaltet: zwei Buttons „Einsatz testen“ und
  „Probealarm testen“, beide rein lokal.
- Entitäten zu nicht Konfiguriertem sind versteckt.
- Eigene Dialoge zum Anlegen, Ändern und Löschen der Termine.
- Zusage und Absage bleiben möglich. Zwei getrennte Schalter in den Blueprints.

**Nicht-Ziele:** Events unterdrücken, Termine im Einrichtungs-Flow, Ausnahmen für Feiertage,
eine Änderung der Eintragsversion.

## Begriffe

| Begriff | Herkunft | Event-Attribute | Schaltet ein | Zusage/Absage |
|---|---|---|---|---|
| Selbst ausgelöst: „Einsatz testen“ (heutiger simulierter Alarm) | Button oder Action in Home Assistant | `simulated: true`, `scheduled_test: false` | „Einsatz aktiv“ | gesperrt |
| **Selbst ausgelöst: „Probealarm testen“ (neu)** | Button oder Action in Home Assistant | `simulated: true`, `scheduled_test: true` | „Probealarm aktiv“ | gesperrt |
| **Geplanter Probealarm (neu)** | Eingang von FF Agent im Zeitfenster | `simulated: false`, `scheduled_test: true` | „Probealarm aktiv“ | **geht wirklich an FF Agent** |
| Echter Alarm | jeder andere Eingang von FF Agent | beide `false` | „Einsatz aktiv“ | geht an FF Agent |

Englisch heißt der neue Fall „scheduled test“, nie „test alarm“. Damit bleibt er von den
Testalarmen in FF Agent getrennt.

- **Eingang:** ein angenommener Aufruf von FF Agent, gezählt vor dem 30-Sekunden-Schutz.
- **Schwelle x:** Zahl der Eingänge, die als Probealarm gelten. Bei x = 4 ist der 5. echt. Das
  Beispiel im TODO (N = 5) entspricht x = 4. Der Wert des Eingangs-Sensors lässt sich so direkt
  übernehmen.

## Entscheidungen

### a) Zwei getrennte Zustände

| | „Einsatz aktiv“ | „Probealarm aktiv“ |
|---|---|---|
| Schlüssel | `alarm` (heutiges „Alarm aktiv“) | `scheduled_test` (neu) |
| Ein | echter Alarm | geplanter Probealarm |
| Aus | Rücksetzzeit `reset_minutes`, „Alarm zurücksetzen“, Reload, Neustart | **Ende des Zeitfensters**, „Geplanten Probealarm zurücksetzen“, Reload, Neustart |

- Beide sind unabhängig. Nach dem Eingang x+1 sind beide an.
- Ohne Schwelle geht „Einsatz aktiv“ im Fenster nie an.
- Läuft vor dem Fenster schon ein Einsatz, bleibt „Einsatz aktiv“ an. Ein Probealarm
  verlängert dessen Rücksetzzeit nicht.
- **Umbenennung von „Alarm aktiv“ in „Einsatz aktiv“ (en „Mission active“):**
  - `unique_id` und vorhandene `entity_id` bleiben. Bestehende Automationen und Dashboards
    laufen weiter. Nur der Anzeigename ändert sich, sofern der Nutzer ihn nicht angepasst hat.
  - Neue Installationen erhalten eine andere `entity_id`
    (`binary_sensor.ff_agent_einsatz_aktiv`). README-Beispiele anpassen und beide nennen.
  - Alle Texte mit „Alarm aktiv“ ziehen nach: Übersetzungen, README, `docs/architektur.md`.
  - Das Verhalten ändert sich nur mit eingerichteten Terminen: Automationen auf diesen Sensor
    starten dann im Fenster nicht mehr. Das gehört in CHANGELOG und README.
  - Der Button „Alarm zurücksetzen“ behält seinen Namen und wirkt nur auf „Einsatz aktiv“.

### b) Kennzeichnung am Event: Attribut `scheduled_test`

- Das Event „Alarm“ kommt bei jeder Art, der Event-Typ bleibt `alarm`. `scheduled_test` steht an
  jedem Event.
- Die Attribute sind unabhängig: `simulated` sagt, woher der Alarm kommt („nur in Home
  Assistant, Zusage gesperrt“), `scheduled_test` sagt, wie er zu behandeln ist. Bei
  „Probealarm testen“ sind beide `true`. Eine Automation, die `scheduled_test` prüft, verhält
  sich dann genau wie beim geplanten Probealarm.
- Automationen auf das Event laufen also auch beim geplanten Probealarm. Wer das nicht will,
  prüft das Attribut.

### c) Regeln im `AlarmManager`

Maßgeblich ist `received_at`. Für jeden Eingang gilt in dieser Reihenfolge:

1. **Zählen.** Bei jedem Termin, in dessen Fenster der Eingang liegt, steigt der Zähler, auch
   wenn der Eingang gleich als Wiederholung verworfen wird.
2. **Einordnen.** Geplanter Probealarm, wenn der Eingang in mindestens einem Fenster liegt und
   bei keinem dieser Termine der Zähler über x liegt. Sonst echter Alarm. Nach den ersten x
   sind also **alle** weiteren im Fenster echt.
3. **30-Sekunden-Schutz je Art:**
   - Ein echter Alarm ist nur dann eine Wiederholung, wenn auch der zuletzt gemeldete Alarm
     echt war und höchstens 30 s zurückliegt. Der Eingang x+1 scheitert deshalb nie daran.
   - Ein Probealarm ist eine Wiederholung, wenn der letzte Probealarm unter 30 s zurückliegt
     und das Fenster nicht später endet als bei diesem. So geht ein direkt anschließender
     Termin nicht verloren.
4. **Selbst ausgelöster Test aktiv (beide Arten):** Jeder Eingang von FF Agent beendet ihn samt Sperre,
   ohne Prüfung auf Wiederholung.
5. **Melden:** Event auslösen, dann den passenden Binary-Sensor schalten.

| Lage | Verhalten |
|---|---|
| Eingänge 1 bis 4 binnen 10 s, x = 4 | Ein Event mit `scheduled_test: true`, „Probealarm aktiv“ an, Zähler 4 |
| 5. Eingang 2 s später | Neues Event, beide Attribute `false`; „Einsatz aktiv“ geht zusätzlich an |
| 6. Eingang binnen 30 s nach dem 5. | Wiederholung, Zähler 6 |
| Weiterer Eingang nach über 30 s, noch bis x | Neues Event mit `scheduled_test: true` |
| Eingang nach Fensterende, auch binnen 30 s | Echter Alarm |
| „Probealarm aktiv“ zurückgesetzt, Eingang danach | Der Zähler bleibt. Binnen 30 s passiert nichts, später geht der Sensor wieder an |
| Selbst ausgelöster Test, während ein geplanter Probealarm von FF Agent aktiv ist | Abgelehnt (`scheduled_test_active`), sonst wäre die Zusage zu einem möglichen Einsatz gesperrt |
| Selbst ausgelöster Test, während ein echter Alarm aktiv ist | Abgelehnt (`real_alarm_active`, wie heute) |
| Selbst ausgelöster Test im Fenster ohne Eingang | Erlaubt, zählt nicht |

**Selbst ausgelöste Tests** („Einsatz testen“, „Probealarm testen“) sind rein lokal. Es ist
immer höchstens einer aktiv:

- Ein zweiter Druck auf denselben Button löst das Event erneut aus und startet die Zeit neu
  (wie heute). Der jeweils andere Button beendet den laufenden Test und startet seinen eigenen.
- „Einsatz testen“ endet wie heute nach `reset_minutes` oder über „Alarm zurücksetzen“.
- „Probealarm testen“ hat kein Zeitfenster und endet nach **fest 5 Minuten** (Standardlänge
  eines Fensters) oder über „Geplanten Probealarm zurücksetzen“. Die Rücksetzzeit passt nicht,
  denn „Probealarm aktiv“ hängt nie an ihr; die Länge eines Termins wäre bei mehreren Terminen
  mehrdeutig und ohne Termin nicht vorhanden.
- Mit dem Ende des Tests endet auch die Sperre für Zusage und Absage.
- Beide ändern weder Zähler noch „Letzter Alarm“, „Letzter Probealarm“ oder den
  30-Sekunden-Schutz. Die Schwelle x testen sie nicht.

**Überlappende Termine** behalten eigene Zähler und Schwellen. Ein Eingang in der Überlappung
zählt bei beiden. Überschreitet einer sein x, gilt der Alarm als echt (sichere Richtung).
„Probealarm aktiv“ endet mit dem spätesten beteiligten Fenster. Die README rät von
Überlappungen ab.

### d) Weitere Entitäten

- **„Letzter Alarm“:** zeigt nur noch als echt gewertete Alarme.
- **„Letzter Probealarm“** (`last_scheduled_test`, `TIMESTAMP`): letzter gemeldeter geplanter
  Probealarm, nach einem Neustart wiederhergestellt. Selbst ausgelöste ändern ihn nicht.
- **„Eingänge beim letzten Probealarm (Termin 1)“ bis „(Termin 3)“**
  (`scheduled_test_calls_1` bis `_3`): Zahl **aller** Eingänge im letzten Fenster des Termins,
  in dem etwas ankam, auch derer über x. Sie zählen live mit. `EntityCategory.DIAGNOSTIC`,
  keine `state_class`, keine Attribute. Vor dem ersten Eingang unbekannt.
- **Button „Geplanten Probealarm zurücksetzen“** und Action `ff_agent.reset_scheduled_test`
  (`config_entry_id`): schaltet nur „Probealarm aktiv“ aus. Ohne aktiven passiert nichts.
- **Button „Einsatz testen“:** der heutige Button „Probealarm auslösen“, nur umbenannt. Schlüssel
  `simulate_alarm` und `unique_id` bleiben.
- **Button „Probealarm testen“** (`simulate_scheduled_test`): neu.
- **Action `ff_agent.simulate_alarm`** bleibt eine einzige Action und bekommt das optionale Feld
  `kind`: `mission` (Standard, heutiges Verhalten) oder `scheduled_test`. Sie nimmt
  `scheduled_test` auch ohne eingerichteten Termin an.
- **Alarmzähler (6/7):** zählt geplante Probealarme nicht. Er filtert über
  `AlarmEvent.scheduled_test`.

### e) Entitäten zu nicht Konfiguriertem sind versteckt

Grundsatz für die ganze Integration: Solange der Nutzer eine Funktion nicht eingerichtet hat,
werden ihre Entitäten angelegt, aber versteckt. Sie bleiben über den Filter für versteckte
Entitäten auffindbar.

- **Ohne jeden Termin versteckt:** „Probealarm aktiv“, „Letzter Probealarm“, die Buttons
  „Geplanten Probealarm zurücksetzen“ und „Probealarm testen“. „Einsatz testen“ ist immer
  sichtbar.
  **Je Termin:** sein Eingangs-Sensor.
- **Beim ersten Anlegen:** `_attr_entity_registry_visible_default` folgt der Konfiguration.
  Home Assistant setzt dann `hidden_by: integration`.
- **Später nur bei einem Wechsel:** Der Store aus g) merkt sich, was zuletzt konfiguriert war.
  Das Setup vergleicht vor dem Laden der Plattformen:
  - neu konfiguriert und `hidden_by` ist `integration`: einblenden
  - nicht mehr konfiguriert und `hidden_by` ist leer: mit `integration` verstecken
  - ohne Wechsel oder bei `hidden_by: user`: nichts ändern
- So bleiben Entscheidungen des Nutzers erhalten. Ein bloßer Abgleich bei jedem Start würde
  von Hand eingeblendete Entitäten wieder verstecken. Fehlt der gemerkte Stand, wird nur
  eingeblendet.
- **Vorhandene Entitäten:** Einziger Kandidat ist die Einrichtung über „Trotzdem fortfahren“
  ohne erreichbaren Alarmweg. „Alarm“, „Einsatz aktiv“, „Letzter Alarm“ und „Alarm
  zurücksetzen“ könnten dort als nicht konfiguriert gelten. Alle außer „Letzter Alarm“ nutzt
  aber auch „Einsatz testen“. Dieser PR ändert daran nichts.

### f) Zeitfenster

- Ein Termin besteht aus Häufigkeit, Wochentag, Uhrzeit, Länge (1 bis 60 Minuten, Standard 5)
  und optional x (1 bis 50).
- Das Fenster umfasst Beginn ≤ Eingang < Beginn + Länge: 19:00:00 bis vor 19:05:00.
- **Zeitzone:** die in Home Assistant eingestellte, bei jedem Eingang neu gelesen.
- **Sommerzeit:** Der Beginn ist Ortszeit und wird mit `fold=0` nach UTC umgerechnet; Länge
  und Vergleich laufen in UTC. Fällt die Uhrzeit in die ausgelassene Stunde, liegt das
  Fenster eine Stunde später (02:30 wird 03:30). In der doppelten Stunde gilt nur der erste
  Durchlauf.
- **Mitternacht:** Es zählt der Tag des Beginns. Geprüft werden Termine von heute und gestern.

### g) Zähler übersteht Reload und Neustart

- Ginge der Zähler im Fenster verloren, bliebe ein echter Alarm als Probealarm gekennzeichnet.
  Deshalb liegen Fensterbeginn (UTC) und Anzahl je Termin in einem `Store`
  (`ff_agent.<entry_id>`), dazu der gemerkte Stand aus e).
- Das Objekt lebt in `hass.data` und bleibt beim Reload im Speicher. Die Datei wird je
  Home-Assistant-Start einmal gelesen, bevor Webhook oder ntfy angeschlossen werden.
- Gespeichert wird mit 1 s Verzögerung und beim Beenden von Home Assistant.
- Die beiden Aktiv-Zustände bleiben flüchtig wie heute. Nach Reload oder Neustart sind sie aus.
- **Verworfen:** Wiederherstellen über den Sensor. Die Einordnung hinge an einer Entität, die
  man deaktivieren kann und die erst nach dem Alarmeingang geladen wird.

### h) Wiederholungen durch das Netzwerk und Alarmweg

- **Webhook:** Die Aufrufe tragen keine Kennung. Eine Wiederholung nach einem Netzwerkfehler
  sieht aus wie eine weitere Gruppe und zählt mit. Ob FF Agent überhaupt wiederholt, ist
  unbelegt (A3). Folge: x wird eher zu früh überschritten, also Richtung „echter Alarm“.
- **ntfy:** Jede angenommene Meldung zählt einmal. Die Filter in `ntfy_source.py` bleiben,
  wiederhergestellte alte Werte zählen nicht. Gehen Meldungen verloren, wird x später oder
  nicht überschritten.
- Mehrere Webhooks in FF Agent auf dieselbe Adresse vervielfachen die Eingänge. Abgelehnte
  Aufrufe (Token) zählen nicht.
- Die Zählung sitzt in `async_handle_alarm`, dem gemeinsamen Weg beider Quellen.

### i) Dialoge

„Konfigurieren“ öffnet künftig ein Menü. Das vorhandene Formular bleibt inhaltlich gleich und
liegt einen Klick tiefer.

```text
init (Menü)
 ├─ settings            vorhandenes Formular (bisher init), im ntfy-Modus Schritt ntfy
 └─ test_schedules      Menü mit Übersicht der Termine und beiden Hinweisen
     ├─ add_schedule    nur bei weniger als 3 Terminen
     ├─ edit_schedule   nur bei mindestens 1 Termin
     └─ delete_schedule nur bei mindestens 1 Termin, mit Bestätigung
```

- **Ohne Termine** zeigt das Menü „Noch kein Termin eingerichtet“ und nur „Termin hinzufügen“.
- **Ändern und Löschen:** Bei mehreren Terminen fragt `choose_schedule` zuerst, welcher gemeint
  ist. Bei genau einem entfällt das.
- **Formular** (Anlegen und Ändern gleich): `frequency`, `weekday`, `time`, `duration`,
  `limit_enabled` (Standard aus) und `test_calls` (x). Beim Ändern vorbelegt.
- Jeder Dialog speichert einen Termin und schließt. Der letzte Schritt sagt wie heute, dass
  Speichern die Integration neu lädt und einen aktiven Alarm zurücksetzt.
- **Übersicht:** Text aus den Auswahl-Übersetzungen (`async_get_translations`, Kategorie
  `selector`) in der Systemsprache, als `description_placeholders`. Beispiel: „Termin 1: jede
  Woche, Mittwoch, 19:00, 5 min, bis 4 Eingänge“.
- **Verworfen:** Config-Subentries. Sie brächten Löschen und Ändern fertig mit, brauchen für das
  Neuladen aber einen Update-Listener, der sich nach unserem Kenntnisstand nicht mit dem
  genutzten `OptionsFlowWithReload` verträgt (nicht nachgeprüft).

**Änderungen während eines laufenden Fensters.** Das Speichern lädt neu, beide Aktiv-Sensoren
gehen aus. Für die Zählung gilt:

| Änderung | Wirkung |
|---|---|
| Termin angelegt, sein Fenster läuft gerade | Gilt ab dem nächsten Eingang, frühere zählen nicht nachträglich |
| Länge oder x geändert | Der Zähler läuft weiter; das neue x gilt ab dem nächsten Eingang |
| Beginn geändert (Tag, Uhrzeit, Häufigkeit) | Neues Fenster, neuer Zähler. Der Sensor zeigt den alten Wert bis zum nächsten Eingang |
| Termin gelöscht | Eingänge gelten ab sofort als echt; Zähler gelöscht, Sensor versteckt |
| Letzter Termin gelöscht | Zusätzlich werden die übrigen Probealarm-Entitäten versteckt. „Letzter Probealarm“ behält seinen Wert |

### j) Datenmodell

```python
options = {
    ...,
    "test_schedules": {   # slots "1" to "3"; the key is missing without a schedule
        "1": {"frequency": "weekly", "weekday": "wed", "time": "19:00:00",
              "duration": 5, "test_calls": 4},
        "3": {"frequency": "last", "weekday": "sat", "time": "11:00:00",
              "duration": 10},  # no test_calls: every call is a test
    },
}
```

`frequency`: `weekly`, `first`, `second`, `third`, `fourth`, `last`. `weekday`: `mon` bis
`sun`. Die Nummer bleibt fest, damit Sensor und Zähler zum Termin passen. Ein neuer Termin
bekommt die kleinste freie. Eine Migration entfällt.

### k) Blueprints

Alle Vorlagen hören auf das Event. Die Umbenennung und die neuen Binary-Sensoren berühren sie
nicht.

- **Licht und Durchsage:** zwei getrennte Schalter, beide standardmäßig an.
  - `run_on_simulated` (vorhanden) gilt nur noch für „Einsatz testen“. Neuer Name:
    „Auch bei „Einsatz testen““ / „Also for "Simulate mission"“.
  - „Probealarm testen“ folgt allein `run_on_scheduled_test`, damit der Test zeigt, was beim
    geplanten Probealarm passiert. Bedingung: bei `is_scheduled_test` zählt
    `run_on_scheduled_test`, sonst `run_on_simulated or not is_simulated`.
  - `run_on_scheduled_test` (neu): „Auch beim geplanten Probealarm“ / „Also for a scheduled
    test“. Die Beschreibung warnt: Ist er aus, bleibt es auch bei einem echten Einsatz im
    Zeitfenster still, bis die eingestellte Zahl überschritten ist.
  - Ein Start von Hand gilt wie „Einsatz testen“.
- **Durchsage und Handy-Meldung:** Bei `is_scheduled_test` gilt der neue Vorspann, auch wenn
  `is_simulated` zugleich `true` ist. Neuer Vorspann `scheduled_prefix` bzw.
  `scheduled_title_prefix`, Standard „Geplanter Probealarm.“ bzw. „Geplanter Probealarm:“,
  englisch „Scheduled test.“ bzw. „Scheduled test:“.
- **Handy-Meldung:** Die Knöpfe **senden** beim geplanten Probealarm **wirklich**. Nur
  `is_simulated` verhindert das Senden, also auch bei „Probealarm testen“.
- Gelesen wird mit `attributes.get('scheduled_test', false)`. So laufen die Vorlagen auch mit
  dem letzten Release, denn der Import kommt direkt von `main`.

## Umsetzung

Pfade ohne Angabe liegen unter `custom_components/ff_agent/`.

1. **`const.py`:** Schlüssel, Auswahlwerte und Grenzwerte, `ATTR_SCHEDULED_TEST`,
   `SERVICE_RESET_SCHEDULED_TEST`, `SIGNAL_TEST_CALLS = "ff_agent_test_calls_{entry_id}"`
   (ohne Nutzdaten).
2. **`schedule.py` (neu, reine Logik):**
   - `AlarmSchedule` (frozen dataclass). Nicht `Test…` nennen, sonst sammelt pytest die Klasse
     ein.
   - `parse_schedules(options) -> dict[int, AlarmSchedule]`: Ungültige Einträge überspringen
     und nur ihre Anzahl loggen, nie eine Exception.
   - `AlarmSchedule.window(instant) -> tuple[datetime, datetime] | None`: Beginn und Ende (UTC)
     des Fensters, das den Zeitpunkt enthält. Monatsregel: n-ter Wochentag über
     `(day - 1) // 7 + 1`, letzter über `day + 7 > Tage im Monat`.
   - `dt_util.get_default_time_zone()` erst beim Aufruf lesen.
3. **`entry_store.py` (neu):** `EntryStore` um einen `Store`: `async_load()`, `count(slot)`,
   `async_add(slot, start) -> int` (neuer Beginn setzt auf 1), `async_forget(slots)`,
   `configured` (Stand aus e) oder `None`) und `async_remove()`. Kaputte Speicherinhalte
   ergeben einen leeren Stand.
4. **`models.py`:** `AlarmEvent.scheduled_test: bool = False`; `FFAgentData` bekommt
   `EntryStore` und Termine.
5. **`alarm.py`:** Optionale Parameter `schedules` und `store`. Neue Felder `test_active`,
   `test_active_until`, `last_scheduled_test`, `_last_was_test`. `last_alarm` steht nur noch
   für echte Alarme. Kern von `async_handle_alarm`:

   ```python
   test_end = self._async_classify(received_at)  # counts; window end, None if real
   if self.simulated:
       self._async_end()
   elif self._is_repetition(received_at, test_end):
       ...  # unchanged: count and return False
   self._last_was_test = test_end is not None
   if test_end is not None:
       self.last_scheduled_test = received_at
       self._async_activate_test(test_end)
   else:
       self.last_alarm = received_at
       self.alarms_total += 1
       self._async_activate(simulated=False)
   ...  # AlarmEvent(received_at, scheduled_test=...), then the state signal
   ```

   - `_async_classify` zählt **alle** passenden Termine, bevor es entscheidet.
   - `_async_activate_test` setzt einen eigenen Timer auf das Fensterende
     (`async_track_point_in_utc_time`). `async_shutdown` bricht beide Timer ab.
   - `async_reset_test()` analog zu `async_reset()`; `last_scheduled_test` und das gemerkte
     Fensterende für den Wiederholungsschutz bleiben.
   - `async_simulate(*, scheduled_test: bool = False)`: Ist ein Sensor an und `simulated`
     `false`, ablehnen (`real_alarm_active` hat Vorrang vor `scheduled_test_active`). Läuft die
     andere Art von Test, zuerst `_async_end()`. Dann den passenden Sensor schalten, beim
     Probealarm bis jetzt + `DEFAULT_TEST_DURATION` (5 Minuten).
   - `simulated` gilt für beide Arten von Test; die Sperre in `reply.py` bleibt so unverändert.
     Jedes Ende (Timer, Reset, Eingang) setzt es zurück. `_async_activate_test` setzt es bei
     einem Eingang von FF Agent auf `false`. `_async_end()` beendet, wenn `simulated` gesetzt
     ist, den jeweils laufenden Test, sonst nur „Einsatz aktiv“.
   - `SIGNAL_SIMULATED_ALARM` bekommt `scheduled_test` (bool) als Nutzdaten.
6. **`__init__.py`:** `EntryStore` holen oder anlegen und laden, **bevor** Webhook oder ntfy
   starten. Gelöschte Termine vergessen, Sichtbarkeit nach e) abgleichen (Suche über
   `unique_id`), dann die Plattformen laden. In `async_remove_entry` Datei und Eintrag in
   `hass.data` löschen, auch wenn der Eintrag nie geladen war.
7. **`event.py`:** `scheduled_test` aus dem `AlarmEvent`, beim selbst ausgelösten aus den Nutzdaten des
   Signals.
8. **`binary_sensor.py`:** `ScheduledTestBinarySensor`; beide hören auf `SIGNAL_ALARM_STATE`.
9. **`sensor.py`:** `LastAlarmSensor` ignoriert Events mit `scheduled_test`,
   `LastScheduledTestSensor` nimmt nur diese (gemeinsame Basisklasse).
   `ScheduledTestCallsSensor` je Nummer, Wert aus dem `EntryStore`.
10. **`button.py`, `services.py`, `services.yaml`:** Zurücksetzen, „Probealarm testen“
    und Feld `kind` nach d).
11. **`config_flow.py`:** Menüs und Schritte nach i). `_async_submit` behält `test_schedules`
    über `kept`; die Terminschritte ändern nur diesen Schlüssel.
12. **`diagnostics.py`:** im Block `alarm`: `scheduled_test_active`, `last_scheduled_test`,
    je Termin `window_start` und `calls`. Termine sind kein Geheimnis.
13. **`icons.json`:** alle neuen Entitäten und die Action.
14. **`translations/de.json`, `en.json`:** Texte unten; `options.step.init` wird zum Menü, der
    bisherige Inhalt zieht nach `settings`.
15. **Blueprints:** alle sechs Dateien nach k), beide Sprachen mit gleicher Logik.
16. **Doku:**
    - `README.md` (de/en): neuer Abschnitt „Geplante Probealarme“ (Einrichtung, Zählbeispiel
      mit 4 Gruppen, beide Hinweise, Risiken, Beispielbedingung auf `scheduled_test`),
      Umbenennung nach a), Entitätentabelle mit 15 Entitäten (2 Binary-Sensoren, 1 Event,
      6 Sensoren, 6 Buttons; 7 davon ohne Termine versteckt), Action, Optionen, Blueprints,
      Einschränkungen. „Probealarm“ präzisieren, wo nur der selbst ausgelöste gemeint ist,
      besonders bei „sendet nie etwas an FF Agent“.
    - `CHANGELOG.md` unter `[Unreleased]`, `docs/quality-scale.md`.
    - `docs/architektur.md`: Struktur, Entitäten, Optionen, Regeln aus c) bis i). Dazu ein
      eigener Abschnitt „Entitäten zu nicht Konfiguriertem sind versteckt“ mit Grundsatz und
      Wechsel-Regel, verbindlich auch für künftige Entitäten.

### Zentrale Texte

| Stelle | de | en |
|---|---|---|
| Menü `init` | Allgemeine Einstellungen · Regelmäßige Probealarme | General settings · Regular tests |
| Menü `test_schedules` | Termin hinzufügen · Termin ändern · Termin löschen | Add a time · Change a time · Delete a time |
| Hinweis 1 in `test_schedules` und im Formular | **Auch ein echter Einsatz in diesem Zeitfenster gilt als Probealarm.** Home Assistant bekommt keine Einsatzdaten und kann beides nicht unterscheiden. Prüfe im Zweifel FF Agent oder deinen Meldeempfänger. Zusagen und Absagen gehen wie bei jedem Alarm an FF Agent. | **A real mission in this time window counts as a scheduled test, too.** Home Assistant gets no mission data and cannot tell them apart. If in doubt, check FF Agent or your pager. Accepting and declining are sent to FF Agent as with every alarm. |
| `limit_enabled` | Weitere Alarme im Zeitfenster als echten Einsatz werten | Treat further alarms in the time window as a real mission |
| `test_calls` | Eingänge, die als Probealarm gelten | Calls that count as a test |
| Hinweis 2 (Beschreibung von `test_calls`) | Ein Probealarm kann mehrere Eingänge auslösen, zum Beispiel einen je Gruppe. Wie viele es sind, hängt von FF Agent und deiner Leitstelle ab. Teste es: Der Sensor „Eingänge beim letzten Probealarm“ zeigt die Zahl, die du hier einträgst. Bei 4 gilt der 5. Eingang als echter Einsatz. | One test can cause several calls, for example one per group. How many depends on FF Agent and your dispatch centre. Try it out: the sensor "Calls during the last test" shows the number to enter here. With 4, the 5th call counts as a real mission. |
| `delete_schedule` | {schedule} löschen? Alarme zu dieser Zeit gelten danach als echter Einsatz. | Delete {schedule}? Alarms at this time then count as a real mission. |
| Binary-Sensoren | Einsatz aktiv · Probealarm aktiv | Mission active · Scheduled test active |
| Sensoren | Letzter Probealarm · Eingänge beim letzten Probealarm (Termin 1) | Last scheduled test · Calls during the last test (time 1) |
| Button und Action | Geplanten Probealarm zurücksetzen | Reset scheduled test |
| Buttons zum Testen | Einsatz testen · Probealarm testen | Simulate mission · Simulate scheduled test |
| Action `simulate_alarm`, Feld `kind` | Alarm testen; Art: Einsatz · Probealarm | Simulate alarm; kind: Mission · Scheduled test |
| Fehler `simulated_alarm_active` | Gerade läuft ein Test aus Home Assistant, deshalb wurde nichts an FF Agent gesendet. Beende ihn mit „Alarm zurücksetzen“ oder „Geplanten Probealarm zurücksetzen“, um wieder zu- oder abzusagen. | A test from Home Assistant is running, so nothing was sent to FF Agent. End it with "Reset alarm" or "Reset scheduled test" to accept or decline again. |
| Attribut `scheduled_test` | Geplanter Probealarm | Scheduled test |
| Fehler `scheduled_test_active` | Gerade läuft ein geplanter Probealarm von FF Agent. Setze ihn zuerst zurück oder warte das Ende des Zeitfensters ab. | A scheduled test from FF Agent is running. Reset it first or wait for the end of the time window. |

## Testfälle

**`tests/test_schedule.py`** (Zeitzone Europe/Berlin)
1. Wöchentlich: 18:59:59 nein, 19:00:00 ja, 19:04:59 ja, 19:05:00 nein, falscher Tag nein.
2. Erster bis vierter und letzter Wochentag, in Monaten mit vier und mit fünf davon, Februar
   und Jahreswechsel.
3. Fenster über Mitternacht, auch über das Monatsende.
4. Beide Zeitumstellungen: ausgelassene und doppelte Stunde.
5. Ungültige gespeicherte Termine werden übersprungen. Geänderte Zeitzone wirkt sofort.

**`tests/test_alarm.py`, `tests/test_alarm_scenarios.py`, `tests/test_entities.py`**

6. Jede Zeile der Tabelle in c). Ohne Schwelle: 20 Eingänge, „Einsatz aktiv“ bleibt aus.
7. x = 4, fünf Eingänge binnen 10 s: Das Event kommt beim 1. und beim 5. Eine Automation auf
   „Einsatz aktiv“ (`to: "on"`) läuft nur beim 5., danach sind beide Sensoren an.
8. Echter Alarm um 18:59:50, x+1 um 19:00:10: Der Eingang gilt als neuer Alarm.
9. „Probealarm aktiv“ endet genau mit dem Fenster, auch bei kürzerer und längerer
   Rücksetzzeit. „Einsatz aktiv“ läuft davon unabhängig weiter.
10. Jeder Reset wirkt nur auf seinen Sensor. Nach dem Reset des Probealarms zählt es weiter.
11. Laufender Einsatz vor dem Fenster: Ein Probealarm ändert dessen Rücksetzzeit nicht.
12. Überlappende und anschließende Termine; getrennte Termine mit eigenen Schwellen.
13. Ohne Termine ändert sich gegenüber heute nur das Attribut `scheduled_test: false`.
14. Zusage während eines geplanten Probealarms sendet genau eine Anfrage.
15. Reload und Neustart nach 4 Eingängen: Der 5. ist echt, auch mit deaktiviertem
    Eingangs-Sensor. Das nächste Fenster beginnt bei 1.
16. „Letzter Alarm“ bleibt beim Probealarm stehen, „Letzter Probealarm“ beim echten Alarm.
17. Sichtbarkeit: ohne Termin sieben versteckt, mit einem Termin zwei. Anlegen blendet ein,
    Löschen versteckt. `hidden_by: user` bleibt; vom Nutzer Eingeblendetes bleibt sichtbar.
18. Kaputte Speicherdatei: Einrichtung gelingt. Löschen des Eintrags entfernt die Datei. Zwei
    Einträge zählen getrennt.
19. Update eines vorhandenen Eintrags: `entity_id` und `unique_id` von `alarm` unverändert.

**`tests/test_webhook.py`, `tests/test_ntfy_source.py`**

20. Fünf Aufrufe über Webhook bzw. ntfy: gleiches Ergebnis. Abgelehnte Aufrufe und
    wiederhergestellte ntfy-Werte zählen nicht.

**`tests/test_options_flow.py`**

21. Vorhandene Tests über das Menü führen; das Speichern der Einstellungen lässt Termine stehen.
22. Anlegen, Ändern und Löschen mit null bis drei Terminen, in beiden Alarmwegen. Menüpunkte
    passen zum Stand, Nummern bleiben fest, die kleinste freie wird vergeben.
23. Abbruch ändert nichts. Grenzwerte für Länge und x. Schwelle aus: `test_calls` fehlt.
24. Jede Zeile der Tabelle „Änderungen während eines laufenden Fensters“.

**`tests/test_button.py`, `tests/test_services.py`, `tests/test_blueprints.py`,
`tests/test_metadata.py`, `tests/test_diagnostics.py`**

25. Button und Action zum Zurücksetzen. Beide Test-Buttons und `kind` (ohne Angabe: Einsatz):
    richtiger Sensor, richtige Attribute, keine Anfrage an FF Agent, Zusage gesperrt und nach
    dem Ende wieder frei. Zähler und Zeitstempel bleiben. „Probealarm testen“ endet nach 5
    Minuten, auch bei anderer Rücksetzzeit. Wechsel zwischen beiden Tests. Ein Eingang von FF
    Agent beendet jeden Test und wird gemeldet, im und außerhalb des Fensters. Beide werden
    bei aktivem echten Alarm und aktivem geplanten Probealarm abgelehnt.
26. Blueprints: eigener Vorspann; beide Schalter in allen vier Kombinationen; der Eingang x+1
    läuft immer. Die Handy-Meldung sendet wirklich. Ohne das Attribut gilt der Alarm als echt.
27. Übersetzungen, Icons, Diagnosefelder, Entitätenzahl.

## Risiken

- **Echter Einsatz im Fenster gilt als Probealarm.** Vom Nutzer akzeptierte technische Grenze.
  „Einsatz aktiv“ und „Letzter Alarm“ zeigen ihn dann nicht. Ohne Schwelle gibt es im Fenster
  keinen Ausweg; Dialog und README sagen das.
- **Schwelle passt nicht.** Zu niedrig: Der Probealarm wird zum Einsatz. Zu hoch oder fehlende
  Eingänge: Ein Einsatz bleibt Probealarm. Ändert sich die Zahl der Gruppen, muss der Nutzer
  nachstellen.
- **Nachzügler nach Fensterende** gelten als echter Alarm. Die README rät, das Fenster etwas
  länger zu wählen.
- **Umbenennung:** Forenbeiträge, Screenshots und Anleitungen nennen „Alarm aktiv“. CHANGELOG
  und README nennen den alten Namen einmal.
- **Modus `single`:** Ein noch laufender Lauf vom Probealarm blockiert den Eingang x+1. Die
  README empfiehlt `mode: restart`; die Blueprints nutzen ihn.
- **Gleiche Millisekunde:** Zwei Events in derselben Millisekunde sähe ein `state`-Trigger auf
  die Event-Entität als eines. Praktisch nur bei x = 1 denkbar; wird hingenommen.
- **Absturz oder Stromausfall** binnen 1 s nach einem Eingang kann diesen aus der Zählung
  verlieren.

## Definition of Done

- [ ] Verhalten wie in a) bis k), alle Testfälle vorhanden, CI grün, Abdeckung mindestens 95 %.
- [ ] Test belegt: Bis x bleibt „Einsatz aktiv“ aus, x+1 schaltet ihn auch binnen 30 s ein.
- [ ] Test belegt: „Probealarm aktiv“ endet mit dem Fenster und lässt sich zurücksetzen.
- [ ] Test belegt: Die Zählung übersteht Reload und Neustart mitten im Fenster.
- [ ] Test belegt: Termine lassen sich nachträglich anlegen, ändern und löschen, auch im
      laufenden Fenster.
- [ ] Test belegt: Nicht konfigurierte Entitäten sind versteckt, Nutzerentscheidungen bleiben.
- [ ] Test belegt: Zusage und Absage werden beim geplanten Probealarm gesendet, bei beiden
      selbst ausgelösten Tests nie.
- [ ] Beide Hinweise stehen im Dialog und in der README, de und en.
- [ ] Kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] README, CHANGELOG, `docs/architektur.md` und `docs/quality-scale.md` aktualisiert.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
