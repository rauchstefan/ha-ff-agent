# Plan 261228: Testfeedback – Ereignis „Probealarm“ und deaktivierte Entitäten

- **TODO:** 261228-ereignis-probealarm (PR 1), danach 261228-probealarm-deaktivieren (PR 2).
  Zwei PRs nacheinander, je Squash-Merge nach Gate. Kein Versionssprung.
- **Ersetzt teilweise:** `261227-probealarm-zeitfenster.md` b), e), k) und
  `261227-ausloeser.md` 1 (Ziel) und 3 (Schalter der Blueprints).
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Neu erfüllt:
  `entity-disabled-by-default` (PR 2).
- **Maßstab:** v1.0.0 kennt weder Termine noch Tests, Auslöser, `simulated` oder
  `scheduled_test`. Alles davon ist unveröffentlicht und darf sich ändern. Ohne Termin bleibt das
  Verhalten von „Alarm“ wie in v1.0.0.

**Nicht-Ziele:** Einordnung, Zähler, Zusagen, Dedup und Wiederholschutz ändern; „Alarmweg
verbunden“ umstellen; Blueprints auf den Auslöser `ff_agent.alarm_received` umstellen.

# PR 1: Ereignis „Probealarm“

> **Nutzerentscheidung 2026-12-28, geht allem Folgenden vor:**
> - Blueprint-Schalter wird durch die Auswahl ersetzt (wie in 3.).
> - Der Auslöser mit Ziel „Alarm“ startet **nur bei Einsätzen**. Abschnitt 2 ist damit hinfällig:
>   Der Auslöser hört **wörtlich auf die gewählten Event-Entitäten** („Alarm“, „Probealarm“ oder
>   beide; Gerät, Bereich und Label erfassen beide). Keine Auflösung auf die Schwester-Entität.
> - Folgerung (Projektleiter): Die Option `alarm_type` **entfällt** samt `triggers.yaml`-Feld,
>   Selektor, Konstanten und Texten, sonst gäbe es stumme Kombinationen (Ziel „Alarm“ mit
>   `scheduled_test`). Der Auslöser war nie in einem Release. `trigger.scheduled_test` bleibt.
>   Testfälle 7 und 8 und die Texte zu `alarm_type` entsprechend anpassen; Testliste und README
>   sagen, dass eine gespeicherte Auslöser-Automation mit `alarm_type` neu angelegt werden muss.

## Entscheidungen

### 1. Zwei Event-Entitäten

| | „Alarm“ (vorhanden) | „Probealarm“ (neu), en „Scheduled test“ |
|---|---|---|
| Key, `unique_id` | `alarm`, unverändert | `scheduled_test` (`KEY_SCHEDULED_TEST`), `<entry_id>_scheduled_test` |
| Entity-ID (neu, de) | `event.ff_agent_alarm` | `event.ff_agent_probealarm` |
| Event-Typ | `alarm` | `scheduled_test` |
| Feuert bei | echter Einsatz, Eingang über der Zahl x, „Einsatz testen“, `simulate_alarm` mit `kind: mission` | geplanter Probealarm, „Probealarm testen“, `simulate_alarm` mit `kind: scheduled_test` |
| Attribut `simulated` | ja | ja |

- Jeder gemeldete Eingang löst **genau eines** der beiden Ereignisse aus.
- Die `unique_id` ist je Plattform eindeutig, der gleiche Key wie beim Binary-Sensor stört nicht.
- **Attribut `scheduled_test` entfällt an beiden Entitäten.** Die Art folgt aus der Entität und
  dem `event_type`. Es war nie in einem Release. Bereits importierte Blueprints lesen es mit
  Rückfall `false` und behandeln „Alarm“ damit richtig als echt.
- `trigger.scheduled_test` im Auslöser bleibt, berechnet aus dem `event_type`.
- „Probealarm“ folgt in PR 1 der heutigen Sichtbarkeitsregel: ohne Termin versteckt.

**Folge, die überall stehen muss:** Ein echter Einsatz im Zeitfenster meldet sich nur noch über
„Probealarm“. Eine Automation, die nur auf „Alarm“ hört, bleibt dann still, bis die Zahl x
überschritten ist, ohne Zahl im ganzen Fenster.

### 2. Auslöser `ff_agent.alarm_received`

**Das Ziel bestimmt die Person, `alarm_type` bestimmt die Art.** Aus jeder gewählten
Event-Entität der Integration ermittelt der Auslöser den Eintrag und hört auf dessen passende
Entitäten:

| `alarm_type` | Hört auf |
|---|---|
| `all` (Standard) | „Alarm“ und „Probealarm“ |
| `mission` | „Alarm“ |
| `scheduled_test` | „Probealarm“ |

- Automationen mit dem Ziel „Alarm“ laufen damit unverändert weiter, auch mit `all` und
  `scheduled_test`. Gerät, Bereich und Label funktionieren wie bisher, je Alarm ein Lauf.
- Ohne diese Auflösung wären „Alarm“ mit `scheduled_test` und „Probealarm“ mit `mission` stumm.
- Wer „Probealarm“ wählt und `all` stehen lässt, bekommt auch Einsätze. Das ist die sichere
  Richtung; Beschreibung und README sagen es.
- `trigger.entity_id` nennt die Entität, die gefeuert hat. `config_entry_id(trigger.entity_id)`
  liefert weiter den richtigen Eintrag.
- **Machbarkeit:** Der `entity_filter` der Zielverfolgung darf IDs ergänzen. Sein Ergebnis wird in
  2026.3.0 und 2026.10.4 unverändert verfolgt und bei jedem Registry-Ereignis neu berechnet
  (`helpers/target.py`, über WebFetch gelesen). Beweis sind die Tests in beiden CI-Jobs.
- **Verworfen:** `alarm_type` streichen und nur die Entität entscheiden lassen. Das macht
  vorhandene Automationen ungültig, und das Ziel „Gerät“ könnte nicht mehr unterscheiden.

### 3. Blueprints

Sie bleiben beim `state`-Auslöser (v1.0.0 kennt keinen anderen). Ein `state`-Auslöser kann die
zweite Entität nicht selbst ermitteln, deshalb wählt der Nutzer sie aus.

- **Eine Auswahl für beide Ereignisse:** „Alarm“ jeder Person, für den Probealarm zusätzlich
  „Probealarm“. Die Schlüssel `alarm_entities` und `alarm_entity` bleiben.
- **Der Schalter `run_on_scheduled_test` entfällt.** Die Auswahl übernimmt ihn. Beides
  nebeneinander ergäbe den stillen Fall „Schalter an, Entität nicht gewählt“. Gespeicherte Werte
  des alten Schalters sollten ohne Wirkung bleiben (Annahme: Home Assistant prüft nur fehlende
  Eingaben, nicht überzählige; Testfall 10 belegt es).
- `run_on_simulated` bleibt und gilt nur für „Einsatz testen“. Bedingung:
  `{{ is_scheduled_test or run_on_simulated or not is_simulated }}`.
- `is_scheduled_test` folgt aus `trigger.to_state.attributes.get('event_type') == 'scheduled_test'`.
  Vorspänne und das Sperren der Knöpfe bei `is_simulated` bleiben.
- **Handy-Meldung:** `alarm_entity` erlaubt jetzt mehrere Entitäten (`multiple: true`). Ein
  gespeicherter einzelner Wert läuft weiter. Der Eintrag folgt aus der auslösenden Entität, damit
  die Antwort nie an eine andere Person geht:

  ```yaml
  entry_id: >-
    {{ config_entry_id(trigger.entity_id | default(
         (alarm_entity if alarm_entity is list else [alarm_entity]) | first)) }}
  ```

- **Bestehende Automationen aus dem Teststand** laufen beim Probealarm erst wieder, wenn der
  Nutzer das Blueprint neu importiert und „Probealarm“ ergänzt. Mit v1.0.0 ändert sich nichts.

### 4. Unverändert

- `alarm.py` einschließlich Signalen und Reihenfolge: Event vor Binary-Sensor, Zählung vor Event.
  Damit bleiben Zusagen, Alarm- und Zusagezähler, Dedup und Wiederholschutz gleich.
- Diagnose: Sie liest den `AlarmManager`, nicht die Entität. Keine Änderung.
- Schema von `ff_agent.simulate_alarm`.

## Umsetzung

Pfade ohne Angabe liegen unter `custom_components/ff_agent/`.

1. **`const.py`:** `EVENT_TYPE_SCHEDULED_TEST = "scheduled_test"`. `ATTR_SCHEDULED_TEST` bleibt nur
   als Schlüssel der Trigger-Daten; Kommentar anpassen.
2. **`event.py`:** gemeinsame Basisklasse mit `_scheduled_test: bool` und `_event_type: str`, davon
   `AlarmEventEntity` (`alarm`) und `ScheduledTestEventEntity` (`KEY_SCHEDULED_TEST`,
   `visible=bool(entry.runtime_data.schedules)`). Beide hören auf `SIGNAL_ALARM` und
   `SIGNAL_SIMULATED_ALARM` und ignorieren die jeweils andere Art. Attribute: nur `simulated`.
3. **`__init__.py`:** `(Platform.EVENT, KEY_SCHEDULED_TEST)` in `SCHEDULE_ENTITIES`.
4. **`trigger.py`:**
   - `_entity_filter`: `config_entry_id` aller eigenen Event-Entitäten sammeln, dann je Eintrag die
     Keys zur Art über `registry.async_get_entity_id(EVENT_DOMAIN, DOMAIN, f"{entry_id}_{key}")`
     auflösen. `_matches_type` entfällt.
   - `_is_new_alarm`: `event_type` muss `alarm` oder `scheduled_test` sein.
   - Docstrings anpassen. `triggers.yaml` bleibt.
5. **`icons.json`:** `event.scheduled_test`: `mdi:calendar-clock`.
6. **`translations/de.json`, `en.json`:** Texte unten; Attribut `scheduled_test` bei `event.alarm`
   entfernen.
7. **Blueprints:** alle sechs Dateien nach 3., gleiche Logik in beiden Sprachen.
8. **README, de und en:**
   - „Geplante Probealarme“: beide Ereignisse; Warnkasten um die Folge aus 1. ergänzen; Hinweise
     zu Automationen auf „Alarm“ und zu den Blueprints neu fassen.
   - Entitätentabelle: neue Zeile, 26 Entitäten, davon acht ohne Termin versteckt.
   - Auslöser: Ziel gleich Person, Tabelle aus 2. Beispiele mit `event.ff_agent_alarm` bleiben
     gültig.
   - Beispiel für 1.0.0: Hinweis, dass ein `state`-Trigger auf „Alarm“ in neueren Versionen im
     Zeitfenster still bleibt; dort zusätzlich `event.ff_agent_probealarm` eintragen.
   - „Automationen testen“: welcher Test welches Ereignis auslöst; `scheduled_test: true`
     streichen.
   - Blueprints: Felder und Abschnitt „Zwei Schalter“ ersetzen.
   - Beispiel-Dashboard: keine neue Zeile. „Letzter Probealarm“ zeigt den Zeitpunkt schon, das
     Ereignis ist für Automationen da.
9. **`CHANGELOG.md`, `[Unreleased]`, de und en:** neuer Eintrag „Ereignis „Probealarm““ mit der
   Folge aus 1. Die unveröffentlichten Einträge zu Tests, Auslöser und „Blueprints mit zwei
   Schaltern“ berichtigen, statt eine Änderung an nie Veröffentlichtem zu beschreiben.
10. **`docs/architektur.md`** (Struktur, Entitäten, Tests, Auslöser, Blueprints) und
    **`docs/testliste-naechstes-release.md`** (Ereignis, neu importieren, „Probealarm“ ergänzen).

### Zentrale Texte

| Stelle | de | en |
|---|---|---|
| `event.scheduled_test.name` und Zustand von `event_type` | Probealarm | Scheduled test |
| `event.scheduled_test`, Attribut `simulated` | Selbst ausgelöster Test | wie bei `event.alarm` |
| Zusatz in `options.step.test_schedules`, `add_schedule`, `edit_schedule` | Das Ereignis „Alarm“ bleibt dabei still, stattdessen meldet sich das Ereignis „Probealarm“. Automationen, die auch dann laufen sollen, brauchen beide. | The event "Alarm" stays silent then; the event "Scheduled test" reports instead. Automations that should run then as well need both. |
| `triggers.alarm_received.description` | Startet bei jedem neuen Alarm der gewählten Personen, auch bei einem Test aus Home Assistant. Neuladen und Neustart lösen ihn nicht aus. | Triggers on every new alarm of the selected people, including a test from Home Assistant. A reload or restart does not trigger it. |
| `fields.alarm_type.description`, vorangestellt | Entscheidet, ob Einsätze, Probealarme oder beide zählen, egal ob du „Alarm“ oder „Probealarm“ als Ziel wählst. | Decides whether missions, scheduled tests or both count, no matter whether you target "Alarm" or "Scheduled test". |
| Blueprints, Beschreibung der Auswahl | Wähle „Alarm“ jeder Person. Soll die Automation auch beim geplanten Probealarm laufen, wähle zusätzlich „Probealarm“. **Ohne „Probealarm“ bleibt es auch bei einem echten Einsatz im Zeitfenster still**, bis die eingestellte Zahl an Eingängen überschritten ist. | Select "Alarm" of each person. If the automation should also run for a scheduled test, select "Scheduled test" as well. **Without it, a real mission in the time window stays silent, too**, until the set number of calls is exceeded. |

## Testfälle

**`tests/test_entities.py`, `tests/test_scheduled_tests.py`**

1. Matrix über Webhook, ntfy, Buttons und Action: Es feuert genau die Entität aus der Tabelle in
   1., mit richtigem `event_type` und `simulated`; die andere behält ihren Zustand.
2. x = 4, fünf Eingänge binnen 10 s: „Probealarm“ beim 1., „Alarm“ beim 5.
3. Ohne Termin: Eingänge lösen nur „Alarm“ aus, „Probealarm“ bleibt `unknown`.
4. Keine der Entitäten hat `scheduled_test`. 26 Entitäten; `unique_id` und `entity_id` von „Alarm“
   unverändert.
5. Gespeichertes Event mit altem Attribut `scheduled_test: true`: Nach dem Laden feuert nichts, der
   nächste Alarm entfernt es.
6. Vorhandene Tests zu Zählern, Zusagen, Wiederholschutz und Diagnose laufen **ohne inhaltliche
   Änderung** weiter.

**`tests/test_trigger.py`** (beide CI-Jobs)

7. Ziel „Alarm“, „Probealarm“, beide, Gerät, jeweils mal drei Arten mal vier Ereignisse: gleiche
   Läufe unabhängig vom Ziel, höchstens einer je Ereignis, richtige `entity_id`.
8. „Probealarm“ versteckt oder umbenannt: Ziel „Alarm“ mit `all` feuert weiter. Zwei Personen: Nur
   die gewählte löst aus.
9. Reload und Neustart lösen bei beiden Entitäten nicht aus, der erste Probealarm schon.

**`tests/test_blueprints.py`, `tests/test_metadata.py`**

10. Alle sechs Vorlagen: nur „Alarm“ gewählt (Probealarm still, Eingang x+1 läuft), beide gewählt
    (beides läuft, richtiger Vorspann), `run_on_simulated: false` beeinflusst „Probealarm testen“
    nicht. Ein gespeicherter alter Schalterwert bleibt ohne Fehler und Wirkung.
11. Handy-Meldung: einzelner Wert als Text läuft; Antwort nach geplantem Probealarm geht an den
    Eintrag der auslösenden Entität; bei beiden Tests wird nie gesendet; „Ausführen“ ohne
    `trigger` funktioniert.
12. Ein Alarm von v1.0.0 (Event ohne Attribute) gilt als echt.
13. Übersetzungen, Icon und Namensverbot.

## Definition of Done

- [ ] Verhalten nach den Tabellen in 1. und 2., alle Testfälle vorhanden.
- [ ] `alarm.py`, `reply.py`, `entry_store.py` und `diagnostics.py` sind im Diff nicht enthalten.
- [ ] Kein `scheduled_test`-Attribut mehr in Code, Übersetzungen der Entität, Blueprints und README.
- [ ] README, CHANGELOG, Architektur und Testliste aktuell, de und en; kein Herstellername, kein
      Link zur FF-Agent-Website.
- [ ] CI grün einschließlich `pytest-min`, Abdeckung mindestens 95 %, `tester` PASS, `reviewer`
      „freigegeben“.

# PR 2: Probealarm-Entitäten ohne Termin deaktivieren

## Entscheidungen

### 1. Umfang

- **Ohne jeden Termin deaktiviert:** „Probealarm aktiv“, „Letzter Probealarm“, „Geplanten Probealarm
  zurücksetzen“, „Probealarm testen“, Ereignis „Probealarm“.
- **Je Termin:** sein Eingangs-Sensor.
- „Einsatz testen“ bleibt immer aktiv.
- **„Alarmweg verbunden“ bleibt beim Verstecken.** Er wird ohne Neuladen eingeblendet; ein
  Aktivieren bräuchte immer eins.

### 2. Zwei Mechanismen, beide nötig

- **Neue Entitäten:** `_attr_entity_registry_enabled_default` folgt der Konfiguration. Home
  Assistant setzt dann `disabled_by: integration`. Auf vorhandene Einträge wirkt das nicht.
- **Vorhandene Entitäten:** `_async_follow_schedules` ändert `disabled_by` in der Registry, **vor**
  dem Laden der Plattformen und wie heute nur bei einem Wechsel der Termine.

| Wechsel | `disabled_by` vorher | Aktion |
|---|---|---|
| Termin eingerichtet | `integration` | aktivieren (`None`) |
| Termin eingerichtet | `user` oder anderer Wert | nichts |
| Termin gelöscht | leer | deaktivieren (`integration`) |
| Termin gelöscht | `user` oder anderer Wert | nichts |
| kein Wechsel | beliebig | nichts, außer der Umstellung in 3. |

- Vom Nutzer Deaktiviertes wird nie aktiviert. Ohne Termin von Hand Aktiviertes bleibt über Reload
  und Neustart aktiv.
- **Grenze:** Home Assistant speichert nicht, wer aktiviert hat. Legt der Nutzer danach einen
  Termin an und löscht ihn wieder, wird die Entität deaktiviert.
- Ein unbekannter gemerkter Stand zählt wie heute als „kein Termin“: Er kann nur aktivieren.
- **Zustand entfernen:** Beim Entladen schreibt Home Assistant für aktive Einträge `unavailable`.
  Wird der Eintrag erst danach deaktiviert, bliebe dieser Rest nach unserem Kenntnisstand bis zum
  Neustart stehen. Deshalb nach dem Deaktivieren `hass.states.async_remove(entity_id)`; Testfall 2
  belegt es.

### 3. Umstellung versteckter Einträge

Bei jedem Setup, vor dem Vergleich der Termine, für jede Entität aus 1. mit
`hidden_by: integration`:

- `hidden_by` leeren. Ohne passenden Termin und bei leerem `disabled_by` im selben Aufruf
  `disabled_by: integration` setzen.
- `hidden_by: user` bleibt immer unangetastet, ebenso ein vorhandenes `disabled_by`.
- Ohne Termin sichtbar gemachte Entitäten bleiben aktiv: Das war eine Entscheidung des Nutzers.
- Die Umstellung läuft von selbst nur einmal, weil die Markierung danach fehlt. Betroffen sind nur
  Installationen des Teststands, v1.0.0 hat diese Entitäten nicht. Keine neue Eintragsversion.

### 4. Zweites Neuladen nach 30 Sekunden

- Speichern lädt den Eintrag neu, dabei wird aktiviert; die Entitäten sind **sofort** da.
- Home Assistant bemerkt das Aktivieren und lädt den Eintrag **30 s später noch einmal**
  (`EntityRegistryDisabledHandler`, `RELOAD_AFTER_UPDATE_DELAY = 30` in 2026.10.4). Unser eigenes
  Neuladen bricht das nicht ab.
- **Wann:** nach jedem neuen Termin, weil dessen Eingangs-Sensor aktiviert wird. Nicht beim Ändern,
  beim Löschen, bei der Umstellung oder beim Neustart.
- **Folge:** Ein Einsatz oder Test, der in diesen 30 s beginnt, wird wie bei jedem Neuladen
  zurückgesetzt: Aktiv-Zustände aus, Dedup offen, eine Zusage zählt nicht mehr. Die Zähler der
  Eingänge bleiben. **Wird hingenommen** und in Dialog und README genannt.
- **Keine Schleife:** Der zweite Durchlauf sieht keinen Wechsel und ändert nichts.
- **Verworfen:** ein Umweg über `disabled_by: config_entry`, den Home Assistant ignoriert. Er nutzt
  ein internes Detail und hinterlässt bei einem Abbruch einen falschen Zustand.

### 5. Gespeicherte Werte

- **„Letzter Probealarm“:** Home Assistant hält den letzten Wert einer entfernten Entität 7 Tage.
  Bei einem neuen Termin innerhalb dieser Zeit erscheint er wieder, sonst „unbekannt“ bis zum
  nächsten Probealarm. Hingenommen: Ohne Termin gibt es keinen neuen Wert, und nichts rechnet
  damit. Kein zusätzlicher Speicher.
- **Terminzähler:** liegen im `EntryStore` und laufen auch bei vom Nutzer deaktiviertem Sensor.
  Beim Löschen eines Termins werden sie wie bisher vergessen.
- **Einordnung, Schwelle, Zusagen:** hängen an keiner Entität.

### 6. Nichts läuft still ins Leere

- **`simulate_alarm` mit `kind: scheduled_test` und der Button „Probealarm testen“:** Ohne Termin
  und mit fehlendem oder deaktiviertem Ereignis „Probealarm“ kommt ein übersetzter Fehler
  `scheduled_test_not_set_up`. Sonst liefe keine Automation, und Zusagen wären trotzdem 5 Minuten
  gesperrt. Der Test ändert dann nichts.
- Ohne Termin, aber mit von Hand aktiviertem Ereignis läuft der Test. Mit Termin läuft er immer.
- `real_alarm_active` und `scheduled_test_active` haben Vorrang.
- **`reset_scheduled_test`:** unverändert; ohne aktiven Probealarm passiert nichts.
- **Auslöser:** Ohne Termin gibt es keine Probealarme, `mission` und `all` feuern bei jedem Alarm,
  `scheduled_test` zu Recht nie. Er löst „Probealarm“ auch im deaktivierten Zustand auf und feuert
  nach dem Einrichten eines Termins ohne Neuladen der Automation.
- **Blueprints:** „Probealarm“ ist ohne Termin nicht auswählbar. Ist es schon ausgewählt und der
  letzte Termin wird gelöscht, gelten alle Eingänge als echt und kommen über „Alarm“.
- **Restrisiko:** Deaktiviert der Nutzer „Probealarm“ **trotz Termin** selbst, meldet im Zeitfenster
  kein Ereignis, auch nicht bei einem echten Einsatz. Die README warnt davor.

## Umsetzung

1. **`entity.py`:** neuer Parameter `enabled: bool = True` für
   `_attr_entity_registry_enabled_default`. `visible` bleibt für „Alarmweg verbunden“.
2. **`binary_sensor.py`, `button.py`, `event.py`, `sensor.py`:** bei den acht Entitäten `visible=`
   durch `enabled=` ersetzen.
3. **`__init__.py`:** `_async_follow_schedules` nach 2. und 3. umbauen, zuerst Umstellung, dann
   Wechsel. Docstring und Kommentar zu `SCHEDULE_ENTITIES` anpassen.
4. **`alarm.py`:** optionaler Parameter `can_simulate_test: Callable[[], bool]`, Standard immer
   `True`. `async_simulate(scheduled_test=True)` prüft ihn **nach** den beiden vorhandenen Fehlern
   und **vor** jeder Zustandsänderung. `__init__.py` übergibt: Termine vorhanden oder Ereignis
   „Probealarm“ in der Registry vorhanden und nicht deaktiviert.
5. **`translations/de.json`, `en.json`:** Texte unten.
6. **README, de und en:**
   - Entitätentabelle und Absatz darunter: „deaktiviert“ statt „versteckt“, automatisch aktiv mit
     dem ersten Termin, eigenes Deaktivieren bleibt, Warnung aus 6.
   - „Wenn du etwas änderst“: zweites Neuladen, 7 Tage bei „Letzter Probealarm“.
   - `simulate_alarm`: Satz „geht auch ohne eingerichteten Termin“ ersetzen.
   - Auslöser: Hinweis zu versteckten Entitäten auf „Alarm“ begrenzen.
   - **Beispiel-Dashboard:** Ohne Termin fehlen die Entitäten, Karten zeigen sonst einen Hinweis.
     Die Karte „Probealarm“ und der Knopf „Probealarm testen“ bekommen deshalb:

     ```yaml
     visibility:
       - condition: state
         entity: binary_sensor.ff_agent_probealarm_aktiv
         state: ["on", "off"]
     ```

     Englisch mit der ID des dortigen Beispiels. Das Verhalten ist nicht geprüft; der Nutzer testet
     es ohne und mit Termin. Klappt es nicht, bleibt die heutige Anleitung: beide Teile löschen.
7. **`CHANGELOG.md`, `[Unreleased]`:** Eintrag „Geplante Probealarme“ ergänzen.
8. **`docs/architektur.md`:** Abschnitt „Entitäten zu nicht Konfiguriertem“ neu fassen:
   Probealarm-Entitäten deaktiviert, „Alarmweg verbunden“ versteckt mit Begründung aus 1. Regeln aus
   2. bis 6. übernehmen, Fallstricke „30 s“ und „Rest-Zustand“. Kein ADR nötig.
9. **`docs/quality-scale.md`:** `entity-disabled-by-default` auf `done` mit Begründung.
10. **`docs/testliste-naechstes-release.md`:** Aktivieren, Deaktivieren, Fehlermeldung, Dashboard.

### Zentrale Texte

| Stelle | de | en |
|---|---|---|
| `exceptions.scheduled_test_not_set_up` | Es ist kein Probealarm-Termin eingerichtet, deshalb ist das Ereignis „Probealarm“ deaktiviert und keine Automation würde starten. Lege unter „Konfigurieren > Regelmäßige Probealarme“ einen Termin an oder aktiviere das Ereignis. | No time for a scheduled test is set up, so the event "Scheduled test" is disabled and no automation would start. Add a time under "Configure > Regular tests" or enable the event. |
| Zusatz in `options.step.add_schedule` | Etwa 30 Sekunden später lädt Home Assistant die Integration noch einmal. Teste erst danach. | About 30 seconds later Home Assistant reloads the integration once more. Wait for that before you test. |

## Testfälle

**`tests/test_scheduled_tests.py`, `tests/test_entities.py`**

1. Neuer Eintrag ohne Termin: genau acht mit `disabled_by: integration`, keiner versteckt, kein
   Zustand. Mit einem Termin: genau zwei.
2. Termin anlegen: Entitäten sind sofort nach dem ersten Neuladen da. Termin wechseln: nur die
   Eingangs-Sensoren ändern sich. Letzten löschen: acht deaktiviert, **kein** Zustand mehr
   vorhanden, auch kein `unavailable`.
3. `disabled_by: user` übersteht Anlegen, Löschen, Reload und Neustart. Ohne Termin von Hand
   Aktiviertes übersteht Reload und Neustart.
4. Umstellung, ohne und mit Termin: Einträge mit `hidden_by` gleich `integration`, `user` oder leer,
   kombiniert mit `disabled_by` leer oder `user`, ergeben genau die Regeln aus 3. Ein zweites Setup
   ändert nichts.
5. Nach dem Anlegen 31 s vorspulen: genau ein weiteres Neuladen. Weitere 31 s: keins. Nach Löschen,
   Umstellung und Neustart: keins.
6. Das zweite Neuladen im laufenden Fenster erhält die Zählung: Der Eingang x+1 ist echt.
7. „Letzter Probealarm“: Löschen und neu Anlegen innerhalb von 7 Tagen stellt den Wert wieder her;
   ohne gespeicherten Wert „unbekannt“.
8. Alle Probealarm-Entitäten vom Nutzer deaktiviert, Termin aktiv: Einordnung, Schwelle, Zähler und
   Zusage arbeiten weiter.
9. „Alarmweg verbunden“: vorhandene Tests zur Sichtbarkeit bleiben unverändert grün.

**`tests/test_services.py`, `tests/test_button.py`, `tests/test_trigger.py`,
`tests/test_blueprints.py`**

10. `kind: scheduled_test` ohne Termin: Fehler `scheduled_test_not_set_up`, kein Zustand geändert, ein
    laufender Test „Einsatz testen“ läuft weiter, Zusage nicht gesperrt. Mit von Hand aktiviertem
    Ereignis oder mit Termin: läuft. Rangfolge der drei Fehler. `kind: mission` läuft immer.
11. Auslöser auf „Alarm“ mit `all`, angehängt ohne Termin: Alarm feuert. Danach Termin anlegen: Der
    erste Probealarm feuert ohne Neuladen der Automation; Aktivieren und zweites Neuladen feuern
    nicht.
12. Blueprint mit beiden Ereignissen, letzter Termin gelöscht: Der nächste Alarm läuft genau einmal
    als Einsatz.
13. Vorhandene Tests, die einen Probealarm simulieren, richten vorher einen Termin **außerhalb** der
    Testzeit ein.

## Definition of Done

- [ ] Regeln aus 1. bis 6. umgesetzt, alle Testfälle vorhanden.
- [ ] Test belegt: Nutzer-Deaktivierung und Nutzer-Verstecken bleiben in jedem Übergang erhalten.
- [ ] Test belegt: Nach dem Anlegen genau ein zusätzliches Neuladen, nie eine Schleife.
- [ ] Test belegt: Ohne Termin scheitert „Probealarm testen“ sichtbar und sperrt keine Zusage.
- [ ] README (mit Dashboard), CHANGELOG, Architektur, Quality Scale und Testliste aktuell, de und en;
      kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] CI grün einschließlich `pytest-min`, Abdeckung mindestens 95 %, `tester` PASS, `reviewer`
      „freigegeben“.

# Risiken

- **Still bei echtem Einsatz im Zeitfenster:** Wer nach dem Einrichten eines Termins nur auf „Alarm“
  hört, verpasst ihn. Gegenmaßnahmen: Hinweis im Termin-Dialog, in den Blueprints und in der README;
  der Auslöser hört mit seinem Standard `all` auf beide Ereignisse.
- **Einsatz in den 30 s bis zum zweiten Neuladen** (PR 2, 4.): selten, Folge wie bei jedem Neuladen.
- **Angaben zu Home Assistant** stammen aus Auszügen des Quellcodes über WebFetch (2026.10.4, die
  Zielverfolgung auch 2026.3.0). Weicht ein Test ab, meldet `entwickler` das, statt drumherum zu
  bauen.
