# Plan 261230: Eigene Zusage über den persönlichen Kalender

> **Nachtrag 2026-12-30 (Umsetzung PR 2, Namen vom Nutzer):** Der Sensor heißt
> „Letzter Einsatz zugesagt (App und Home Assistant)“, Key `last_mission_accepted`, das Modul `acceptance.py`.
> „Letzte Rückmeldung“ heißt „Letzte Rückmeldung (Home Assistant)“. Ein eigenes Signal entfällt, weil die
> Auswertung als erster Listener des Coordinators läuft. Neu ist ein Abruf 30 Sekunden nach einer
> erfolgreichen Rückmeldung über Home Assistant.
>
> **Nachtrag 2026-12-30:** Statt des Binary-Sensors gibt es den Zeitstempel-Sensor `last_acceptance`
> („Letzte Zusage via App und Home Assistant“). Regeln: ADR 0004, Nachtrag.

- **TODO:** `261230-ical-zusagestatus`
- **Entscheidung:** ADR 0004 (angenommen). Regeln und Begründungen stehen dort, hier die Umsetzung.
- **Quality Scale:** Bronze plus ausgewählte Regeln; Änderungen siehe ADR 0004.

## Ziel

Die Integration ruft den persönlichen iCal-Kalender selbst ab und zeigt, ob die Person am letzten
Einsatz zugesagt hat, auch nach einer Zusage in der FF-Agent-App.

## Nicht-Ziele

- Kalender-Entität, Übungen, Schichten, News, Einsatzdetails
- Absagen erkennen oder Einsätze aus der Vergangenheit nachzählen
- Einstellbare Intervalle, Änderungen an Alarmweg, Rückmeldung oder Blueprints
- Release oder Versionssprung

## Zuschnitt

| PR | Inhalt | Voraussetzung |
|---|---|---|
| 1 | Abruf, Parser, Einrichtung, Reauth, Diagnose; Abruf alle 6 Stunden | ADR angenommen |
| 2 | Alarme merken, Abrufplan, Sensor, Filter-Wächter | PR 1 |
| 3 | Zusagezähler anbinden | PR 2 **und** Test bestätigt K1 und K3 |

Kein Release zwischen PR 1 und PR 2. Pfade ohne Angabe liegen unter `custom_components/ff_agent/`.

# PR 1: Abruf und Einrichtung

### 1. `const.py`

- `CONF_CALENDAR_URL`, `CONF_CALENDAR_USERNAME`, `CONF_CALENDAR_PASSWORD` = `calendar_url`,
  `calendar_username`, `calendar_password`; alle drei in `TO_REDACT`.
- `CALENDAR_TIMEOUT_SECONDS = 20`, `CALENDAR_MAX_BYTES = 5 * 1024 * 1024`,
  `CALENDAR_IDLE_INTERVAL = timedelta(hours=6)`, `CALENDAR_MISSION_PREFIX = "E"`.
- `MENU_OPTIONS` um `calendar` ergänzen (letzter Punkt).

### 2. `calendar_feed.py` (neu, nicht `calendar.py`: das wäre der Name einer HA-Plattform)

- `parse_calendar_input(url) -> CalendarAccess` (`frozen`, `repr=False` für alle Felder) für die
  Adresse der „Integrierten Authentifizierung“. Regeln:
  - `https`, Host `ff-agent.com` oder Subdomain, kein abweichender Port, kein Userinfo, Pfad genau
    `/app2/ical/<Kennung>`. Die Host-Prüfung aus `reply_url.py` als gemeinsame Funktion
    herausziehen, nicht kopieren.
  - Query `user` und `pw` sind Pflicht, in dieser Reihenfolge. Kennwort ist alles nach dem ersten `&pw=`,
    auch `&` und `#`. Nur Prozentkodierung, einmal dekodiert; `+` bleibt `+`. Gespeichert wird die
    Adresse ohne Query; ein Fragment vor dem `?` ist ungültig.
  - Fehler: `InvalidCalendarUrl`, `MissingCalendarCredentials`, ohne die Eingabe im Text.
- `parse_feed(text) -> CalendarFeed` mit `missions: tuple[datetime, ...]` (UTC, sortiert, Duplikate
  bleiben), `events_total: int`, `skipped: int`:
  - `BEGIN:VCALENDAR` am Anfang (BOM und Leerraum erlaubt) und `END:VCALENDAR` als letzte Zeile
    verlangen, sonst `CalendarFormatError`. So gilt eine abgeschnittene Antwort nie als Absage.
  - Fortsetzungszeilen (CRLF oder LF, dann Leerzeichen oder Tab) entfalten. Eigenschaftsnamen ohne
    Groß-/Kleinschreibung, Parameter hinter `;` erlaubt.
  - Einsatz: Text in `SUMMARY` bis zum ersten Doppelpunkt ist ohne Leerraum genau `E`. Den Rest nicht
    in Variablen halten, die über die Funktion hinaus leben.
  - `DTSTART` nur als `JJJJMMTTTHHMMSSZ`. Fehlt es oder hat es ein anderes Format: `skipped`.
  - Verschachtelte Komponenten (`VALARM`) dürfen keine Felder des Termins überschreiben.
- `CalendarClient(hass, access).async_fetch() -> CalendarFeed`:
  - `async_get_clientsession`, `aiohttp.BasicAuth(..., encoding="utf-8")`, `allow_redirects=False`,
    Timeout, Lesen in Blöcken bis `CALENDAR_MAX_BYTES`, UTF-8 mit `errors="replace"`.
  - Ausnahmen ohne Adresse und Inhalt, `raise ... from None`: `CalendarAuthError(status)` bei 401,
    403, 404; `CalendarHttpError(status, retry_after)` bei allem anderen außer 200;
    `CalendarConnectionError(error_type)`; `CalendarFormatError`.
  - `Retry-After` nur als Sekunden auswerten, auf 1 Minute bis 24 Stunden begrenzen.

### 3. `coordinator.py` (neu)

- `CalendarCoordinator(DataUpdateCoordinator[CalendarFeed])`, `config_entry=entry`, neutraler Name
  „FF Agent calendar“ (nie der Titel), `update_interval=CALENDAR_IDLE_INTERVAL`.
- `_async_update_data`: `CalendarAuthError` wird `ConfigEntryAuthFailed`, alle anderen Fehler
  `UpdateFailed` (mit `retry_after`, falls vorhanden; Parameter in 2026.3.0 geprüft). Jede Ausnahme
  des Clients hier abfangen, weil der Coordinator den Text einer `aiohttp`-Ausnahme loggt.
- Für die Diagnose merken: Zeitpunkt des letzten Erfolgs, `last_error` (Typ oder Status),
  `auth_failed`.
- **Fallstrick:** Der Coordinator plant nur weiter, solange er Listener hat. Deshalb in
  `async_setup_entry` einen festen Listener anmelden (`entry.async_on_unload`), in PR 1 ohne
  Funktion. Sonst endet der Abruf, wenn der Nutzer den Sensor deaktiviert.

### 4. `__init__.py`, `models.py`

- `FFAgentData.calendar: CalendarCoordinator | None = None`.
- Sind alle drei Schlüssel vorhanden, Coordinator **vor** den Plattformen anlegen und **nach**
  `async_forward_entry_setups` über `entry.async_create_background_task` mit `async_refresh()`
  starten. **Nie** `async_config_entry_first_refresh`: Ein Fehler dort würde den Alarmweg abschalten.

### 5. `config_flow.py`

Ein `CalendarStepsMixin` für Prüfung und Probeabruf, genutzt vom Options-Flow und vom Reauth-Flow.

Options-Flow:

| Schritt | Art | Inhalt |
|---|---|---|
| `calendar` | Menü, wenn eingerichtet; sonst direkt `calendar_setup` | `calendar_setup`, `calendar_remove` |
| `calendar_setup` | Formular | Anleitung, ein Feld: Adresse der „Integrierten Authentifizierung“ (Pflicht, Typ PASSWORD) |
| `calendar_confirm` | Menü | `{count}` Einsätze, letzter am `{last}`; `calendar_save` „Ja, speichern“, `calendar_setup` „Nein, zurück“ |
| `calendar_confirm_empty` | Menü | 0 Einsätze: Hinweis auf „nur anstehende/aktive Einsätze anzeigen“; gleiche Optionen |
| `calendar_remove` | Bestätigung | löscht die drei Schlüssel |

- Fehler: `invalid_calendar_url`, `calendar_credentials_missing`, `calendar_auth_failed`,
  `calendar_unreachable`, `calendar_invalid`, `calendar_in_use` (gleiche Adresse in einem anderen
  Eintrag). Nach einem Fehler ist das Feld leer, und die Meldung bittet um erneutes Einfügen.
- Gespeicherte Werte nie anzeigen oder vorbelegen. `{last}` in der Zeitzone von Home Assistant.
- Speichern: `async_update_entry(entry, data=...)`, `async_schedule_reload`, danach
  `async_create_entry(data=dict(options))`. Die Optionen sind unverändert, deshalb lädt
  `OptionsFlowWithReload` nicht selbst neu; ein Test belegt genau **ein** Neuladen.
- `async_step_reauth` und `async_step_reauth_confirm`: dasselbe Feld und dieselben Fehler, ohne
  Bestätigungsmenü, Abschluss `async_update_reload_and_abort(..., data_updates=...)` mit
  `reauth_successful`.
- Wechsel des Alarmwegs und „Neu konfigurieren“ behalten die drei Schlüssel (`{**entry.data, ...}`);
  mit Test absichern.

### 6. `diagnostics.py`

Block `calendar`, `null` ohne Kalender: `last_success`, `last_error`, `auth_failed`,
`update_interval_minutes`, `events_total`, `missions`, `skipped`. Keine Zeiten aus dem Feed.

### 7. Texte (de, en)

Anleitung in `calendar_setup`, sinngemäß:

> Mit deinem persönlichen Kalender erkennt Home Assistant, welchen Einsätzen du zugesagt hast,
> auch wenn du in der FF-Agent-App zusagst.
>
> 1. FF-Agent-Web-UI öffnen, in deinem Profil zu „Kalenderabonnements“ → „Persönlicher Kalender“ gehen, „Zugriff aktiviert“ einschalten.
> 2. **„nur meine Einsätze anzeigen (Teilnehmer)“ einschalten.** Ohne diesen Haken gelten auch
>    Einsätze anderer als deine.
> 3. **„nur anstehende/aktive Einsätze anzeigen“ ausgeschaltet lassen.** Sonst sieht ein abgeschlossener
>    Einsatz wie eine Absage aus.
> 4. Die URL der „Integrierten Authentifizierung“ kopieren und hier einfügen.
>
> Die Haken gelten für alle Geräte, die diesen Kalender abonniert haben. Fehlen Einsätze ganz, brauchst
> du in FF Agent eventuell die Berechtigung „Einsatzhistorie ansehen“. Die Adresse enthält dein
> Kennwort, gib sie nicht weiter.

Dazu der übliche Satz zum Neuladen. Der genaue Menüpfad stammt aus einer Doku von 2019; der
Projektleiter gleicht ihn mit dem Screenshot des Nutzers ab. Keine URLs, kein Firmenname.

### 8. Tests PR 1

`tests/test_calendar_feed.py`, `test_calendar_coordinator.py`, `test_calendar_flow.py`; Ergänzungen in
`test_diagnostics.py`, `test_privacy.py`, `test_metadata.py`, `test_reconfigure.py`. Alle Kalender in
Tests sind erfunden.

1. Parser: CRLF und LF, gefaltetes `SUMMARY` und `DTSTART`, Kürzel `E`, `Ü`, `S`, `N`, `EX`, kein
   Doppelpunkt, Parameter, `VALARM`, `TZID`, reines Datum, leerer Kalender, HTML, abgeschnitten, BOM.
2. Adresse: gültig, Sonderzeichen in `user`/`pw` (Prozentkodierung), fremder Host, `http`, Port, Userinfo,
   anderer Pfad, fehlende Zugangsdaten.
3. Abruf: Basic-Header richtig, Query leer, 302 wird nicht verfolgt, zu große Antwort, 401/403/404
   gegen 429/500/Timeout, `Retry-After`.
4. Setup bei langsamem, fehlerhaftem und abgelehntem Kalender: Eintrag ist `LOADED`, ein Alarm und
   eine Zusage funktionieren. Bei 401 startet genau ein Reauth, danach kein weiterer Abruf.
5. Ohne Kalender: kein Request, keine Änderung an Store und Entitäten.
6. Flow: Erfolg, jeder Fehler mit anschließender Korrektur, leerer Kalender, „Nein“, Ersetzen,
   Entfernen, Reauth.
7. Datenschutz: Markerwerte für Kennung, Benutzer, Kennwort, Stichwort und Ort kommen in Log (DEBUG),
   Diagnose, Store und Zuständen in keinem Fehlerfall vor.

# PR 2: Alarme merken, Abrufplan, Sensor

### 1. `models.py`, `entry_store.py`

- `CountedAlarm` bekommt `received_at: datetime | None = None`, `listed: bool | None = None`,
  `misses: int = 0` und `mission_start: datetime | None = None`.
- `EntryStore.async_count_alarm(received_at)`; der `AlarmManager` übergibt die Empfangszeit.
- `EntryStore.async_set_calendar(enabled) -> bool`: gibt den vorherigen Stand zurück und merkt den neuen
  (Dateischlüssel `calendar`). Beim Ausschalten gemerkte Alarme, Wächterstand und Schlüssel löschen.
  Ohne Kalender bleibt die Datei unverändert.
- `recent: list[CountedAlarm]` nur mit Kalender: dieselben Objekte, die der `AlarmManager` hält. Beim
  Hinzufügen und Laden alles älter als 14 Tage entfernen, den neuesten immer behalten, höchstens 50.
  `accepted` und `periods` mitspeichern, damit PR 3 nach einem Neustart zurücknehmen kann.
- Ungültige Einträge beim Laden einzeln verwerfen, wie bei den vorhandenen Feldern.

### 2. `acceptance.py` (neu)

- `match_missions(alarms, missions)`: reine Funktion nach ADR 0004, 4. Paare im Fenster (−30/+5
  Minuten) sortieren nach: gleiche `mission_start`, `accepted`, Betrag des Abstands; jeden Alarm und
  jeden Termin höchstens einmal vergeben.
- `AcceptanceTracker` ist der feste Listener aus PR 1. Bei jedem **erfolgreichen** Abruf:
  1. Wächter (3.) prüfen; schlägt er an, nichts ändern.
  2. Termin gefunden: `listed = True`, `misses = 0`, `mission_start` setzen.
  3. Nicht gefunden: `None` wird `False`. Bei `True` `misses` erhöhen, ab 2 `listed = False` und
     `mission_start = None`. Sind alle Einsätze verschwunden und waren es beim vorigen Erfolg
     mindestens zwei, `misses` nicht erhöhen. Die vorige Anzahl mitspeichern; sie bleibt stehen,
     solange der Feed leer ist.
  4. Nur Alarme bewerten, die vor dem **Beginn** des Abrufs eingingen. Der Coordinator hält dafür den
     Startzeitpunkt in `CalendarFeed.requested_at` fest.
  5. Speichern; die Entitäten folgen als spätere Listener.
- Der Listener wird auch bei Fehlern gerufen: zuerst `last_update_success` prüfen.
- Ausnahmen in der Auswertung nur mit Typnamen loggen.

### 3. Filter-Wächter

- Gespeichert: `cutoff` (Abrufzeit minus 14 Tage) und `count` (Einsätze davor).
- Beim nächsten Erfolg die Einsätze vor dem **gespeicherten** `cutoff` neu zählen. Sind es mindestens 3
  mehr: Issue `calendar_filter_{entry_id}` (`WARNING`, nicht reparierbar, Platzhalter `title`), Stand
  nicht fortschreiben, Sensor unbekannt. Sonst Issue löschen und Stand fortschreiben.
- `calendar_save` setzt den Stand zurück. Beim Entfernen des Kalenders und des Eintrags Issue löschen.

### 4. Abrufplan in `coordinator.py`

- `interval_after(age: timedelta | None) -> timedelta`: unter 15 min 5 min, unter 4 h 15 min, unter
  24 h 60 min, sonst 6 h. Negatives Alter zählt als 0. Nach jedem Abruf `update_interval` setzen.
- Auf `SIGNAL_ALARM_COUNT` einen Einmal-Abruf nach 120 s plus 0 bis 30 s Zufall planen
  (`async_call_later`, `cancel_on_shutdown=True`); ein neuer Alarm ersetzt den wartenden, Entladen
  bricht ab. Er entfällt bei `auth_failed` und bei `entry.pref_disable_polling`.
- Ein Neustart setzt über den gemerkten Alarm in der richtigen Phase fort.

### 5. Entität

- `binary_sensor.py`: `LastMissionAcceptedBinarySensor`, Key `last_mission_accepted`, ohne Attribute und ohne
  `device_class`. `is_on` = `listed` des neuesten gemerkten Alarms; `None` ohne Alarm und bei
  angeschlagenem Wächter. `available` = letzter Abruf erfolgreich oder noch keiner beendet. Ohne
  Coordinator (von Hand aktiviert): unbekannt. `async_update` ruft `async_request_refresh`.
- Er folgt dem Coordinator **und** `SIGNAL_ALARM_COUNT`, damit er beim
  neuen Alarm sofort auf „unbekannt“ geht. Der Tracker muss vor der Entität als Listener angemeldet
  sein.
- `enabled` folgt dem Kalender. `_async_follow_schedules` so aufteilen, dass die Funktion für eine
  Entität auch vom Kalender genutzt wird (Vergleich mit `async_set_calendar`). Die Wahl des Nutzers
  bleibt wie dort beschrieben. Damit gibt es 27 Entitäten, und nach dem Einrichten das bekannte
  zweite Neuladen nach 30 Sekunden (Hinweis in den Dialog).
- Namen: „Letzter Einsatz zugesagt (App und Home Assistant)“ / „Last mission accepted (app and Home Assistant)“. Icon `mdi:account-question`,
  an `mdi:account-check`, aus `mdi:account-off-outline`.

### 6. Diagnose

Ergänzen: `filter_suspected` und je gemerktem Alarm `age_hours`, `listed`, `mission_offset_seconds`
sowie `listed_after_minutes` (Alarm bis zum ersten Abruf mit Termin; Feld im `CountedAlarm`
mitspeichern). Das beantwortet K2 und K4 ohne Einsatzdaten.

### 7. Doku

- README de und en: neuer Abschnitt „Einsatzkalender“ (Einrichtung nur über die URL der „Integrierten
  Authentifizierung“, „Zugriff aktiviert“, beide Haken, Bedeutung von
  an/aus/unbekannt, Abrufzeiten, „aus“ heißt nicht „abgesagt“, `homeassistant.update_entity`,
  Datenschutz); den Abschnitt zu Remote Calendar anpassen, Entitätentabelle, Fehlerbehebung.
- `CHANGELOG.md` `[Unreleased]`, `docs/architektur.md` (Integrationsweg, Struktur, Entitäten,
  Datenschutz, iCal-Absätze), `docs/quality-scale.md`, Verweis in ADR 0002 auf ADR 0004,
  `docs/testliste-naechstes-release.md`.

### 8. Tests PR 2

1. Zuordnung: Grenzen des Fensters, zwei Alarme und ein Termin, ein Alarm und zwei Termine, zwei
   Einsätze im Abstand von 20 Minuten, Nachalarmierung, stabile Zuordnung über mehrere Abrufe.
2. Verlauf: unbekannt, aus, an; einmal fehlen bleibt an, zweimal ergibt aus; Fehler dazwischen zählt
   nicht; Alarm während eines laufenden Abrufs bleibt unbekannt.
3. Historie ohne Alarm: keine Änderung. Probealarm im Zeitfenster und Simulation: kein Eintrag, kein
   Abruf.
4. Wächter: +2 still, +3 Issue und Pause, Rückkehr löscht, neues Speichern löscht, Neustart behält.
   Leerer Feed nach mehreren Einsätzen nimmt nichts zurück.
5. Abrufplan mit `freezer`: Zeitpunkte über 25 Stunden, neuer Alarm in jeder Phase, Neustart in jeder
   Phase, deaktivierter Sensor, deaktiviertes Polling, Entladen mit wartendem Abruf.
6. Neustart und Neuladen erhalten den Sensorwert. Defekter Store-Eintrag stört den Alarm nicht.
7. Registry: Einrichten aktiviert, Entfernen deaktiviert ohne Rest-Zustand, Nutzerwahl bleibt.

# PR 3: Zusagezähler (nur nach bestätigtem K1 und K3)

1. `entry_store.py`, **vorhandenen Fehler im neuen Einsatzfall vermeiden:** `PeriodCounter.add`
   überschreibt heute einen neueren Zeitraum, wenn für einen älteren gezählt wird. Künftig gilt: Ist
   der gespeicherte Beginn neuer, bleibt dieser Zeitraum unberührt; `total` zählt trotzdem.
2. `CountedAlarm.hold: bool = False`, mitgespeichert.
3. `async_set_accepted` (Rückmeldung über Home Assistant): Zusage setzt `hold = False` und
   `misses = 0`, Absage setzt mit Kalender `hold = True`. Beides auch, wenn sich `accepted` nicht
   ändert (heutige frühe Rückkehr beachten).
4. Neu `async_set_listed` nach der Tabelle in ADR 0004, 5.:
   - gefunden und `hold`: nur `listed` ändern
   - gefunden, ohne `hold`, Wechsel auf `listed = True` oder erster Abruf nach Aufhebung: zugesagt
   - ein erfolgreicher Abruf ohne Termin: `hold = False`
   - Rücknahme nach zweimaligem Fehlen: nicht mehr zugesagt
5. Bei Änderung `SIGNAL_ACCEPTED_COUNT` vor den Entitäten des Kalenders. „Letzte Rückmeldung (Home Assistant)“ und der
   Wiederholschutz bleiben unberührt.
6. README, CHANGELOG, Architektur („Nur über Home Assistant“ gilt nicht mehr mit Kalender).
7. Tests: jede Zeile der ADR-Tabelle, beide Reihenfolgen von Zusage und Feed, Absage in Home Assistant
   bei noch gelistetem Termin, erneute Zusage, Rücknahme nach Neustart und nach Monatswechsel, spätes
   Erscheinen bei schon neuerem Tag, nie mehr Zusagen als Alarme, unverändertes Verhalten ohne
   Kalender.

# Prüfung am echten System (Nutzer)

Mit `scripts/ical_probe.ps1` schon vor PR 1 möglich, ab PR 2 über die Diagnose:

1. Beim nächsten echten Einsatz in der App zusagen: Erscheint er im Kalender, und nach wie vielen
   Minuten (K1, K2)?
2. Eine Absage: Verschwindet er, bleibt er, erscheint er nie (K3)?
3. Falls ohnehin ein Testalarm ansteht: Steht er im Kalender (K8)?

Nichts davon löst Home Assistant aus.

# Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| „Teilnehmer“ meint die erfasste Teilnahme (Fall B) | README erklärt, dass der Kalendereintrag maßgeblich ist; Zähler erst in PR 3 |
| Filter fehlt oder wird entfernt | Bestätigung, Wächter, README |
| FF Agent begrenzt oder sperrt Abrufe | sparsamer Plan, Zufall, `Retry-After`, Stopp bei 401/403/404 |
| Format des Feeds ändert sich | `skipped` in der Diagnose, keine Rücknahme bei leerem Feed |
| Kalenderfehler stört den Alarm | Hintergrundabruf, Test 4 in PR 1 |
| Zugangsdaten oder Einsatztexte im Log | eigene Ausnahmen, Markertests |

# Definition of Done

**Je PR**

- [ ] CI grün (ruff, hassfest, HACS, pytest, `pytest-min`), Abdeckung mindestens 95 %, `tester` PASS,
      `reviewer` „freigegeben“.
- [ ] Texte de und en vollständig, ohne Firmennamen, URLs und Link zur FF-Agent-Website.
- [ ] Keine echten Zugangs- oder Einsatzdaten in Code, Tests und Doku.

**PR 1**

- [ ] Einrichten, Ersetzen, Entfernen und Reauth funktionieren; beide Haken sind im Dialog erklärt.
- [ ] Ein Test belegt: Kein Fehler des Kalenders verhindert Setup, Alarm oder Rückmeldung.
- [ ] Ein Test belegt: Bestehende Einträge senden keinen Request und bleiben unverändert.
- [ ] Zugangsdaten sind redigiert; Markertests finden weder sie noch Einsatztexte.

**PR 2**

- [ ] Sensor, Abrufplan und Wächter arbeiten nach ADR 0004, auch nach einem Neustart.
- [ ] Historie im Feed und Alarme anderer Art verändern nichts.
- [ ] README, CHANGELOG, Architektur und Quality Scale sind aktuell.

**PR 3**

- [ ] Ergebnis zu K1 und K3 steht in `docs/recherche/261230-ical-feed.md`.
- [ ] Jeder Alarm zählt höchstens einmal, eine Absage nimmt zurück, beides in den Zeiträumen des
      Alarms.
