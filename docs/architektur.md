# Architektur

Gesamtbild der Integration. Gepflegt vom `architekt`. Einzelentscheidungen stehen als ADR
in `docs/adr/`.

Stand 2026-10-17. Der Integrationsweg ist in ADR 0002 entschieden und durch ADR 0003
(Alarmquelle Webhook oder ntfy) ergänzt (beide angenommen).
Die Umsetzung folgt `docs/plaene/261017-mvp-alarm-zusage.md`. Der Code im Repo ist noch
das Gerüst; die Struktur unten beschreibt das **Zielbild des MVP**.

## Integrationsweg (ADR 0002)

- **Alarm-Eingang, zwei Quellen (ADR 0003):** Je Eintrag ist genau eine aktiv
  (`data.alarm_source`), beide speisen denselben `AlarmManager`.
  - `webhook`: Ein persönlicher Webhook in FF Agent (Typ „Generischer Webhook“, Methode GET
    oder POST, empfohlen POST) ruft einen HA-Webhook auf, über Home Assistant Cloud
    (Cloudhook) oder eine externe URL. Dabei wird nichts über den Inhalt vorausgesetzt. HA
    antwortet sofort, denn FF Agent bricht nach 5 s ab.
  - `ntfy`: FF Agent ruft `GET https://<server>/<thema>/trigger` auf, die Core-Integration
    ntfy hat das Thema abonniert, und ihre Event-Entität meldet die Nachricht. Die
    Integration hört auf diese Entität (`ntfy_source.py`), ohne eigenen ntfy-Client. HA muss
    dafür nicht von außen erreichbar sein. Im ntfy-Modus ist **kein** HA-Webhook
    registriert und kein Cloudhook vorhanden.
- **Zusatz-Token (optional, Standard aus):** Header `X-FF-Agent-Token`, Prüfung mit
  `hmac.compare_digest`. Bei Fehlschlag gibt es 401 und ein Repair-Issue. Es ist keine
  Pflicht, solange nicht belegt ist, dass Nabu Casa den Header durchreicht (A12).
- **Zusage und Absage:** HA ruft die persönliche Rückmelde-URL auf
  (`https://<host>/app2/missionreplies/<REPLY_ID>/<accept|reject>`).
- **Einsatzkalender (optional, ADR 0004):** Ein `DataUpdateCoordinator` ruft den persönlichen iCal-Feed
  ab und erkennt daran die eigene Zusage. Siehe „Einsatzkalender“.
- **Einsatzdetails:** Im MVP gibt es keine Quelle; der Erweiterungspunkt ist vorgesehen.
- `iot_class: cloud_push` und `integration_type: service`.
- `dependencies: ["webhook"]`, `after_dependencies: ["cloud"]`.
- **Ein Config-Eintrag entspricht einer Person.** Mehrere Einträge sind erlaubt. Die
  `unique_id` ist ein SHA-256-Hash der UUID, gekürzt auf 16 Zeichen.
- **Von HA aus werden in FF Agent niemals Alarme ausgelöst.** Die WebAPI wird nicht genutzt.
  Der selbst ausgelöste Test (siehe unten) existiert nur in Home Assistant.

## Struktur (Zielbild MVP)

```text
custom_components/ff_agent/
  __init__.py        Setup/Unload/Remove, Webhook-Registrierung, Actions (async_setup)
  manifest.json      cloud_push, service, webhook/cloud
  const.py           Konstanten, Optionen, Grenzwerte
  models.py          WebhookCall, AlarmEvent, ReplyResult, FFAgentData (runtime_data)
  reply_url.py       Rückmelde-URL prüfen, UUID und Host extrahieren
  webhook_url.py     Webhook-URL: Cloudhook > extern > intern > Pfad; Erreichbarkeit prüfen
  ntfy_source.py     ntfy-Abo suchen (Subentry/Registry), Listener mit Filterregel
  alarm_path.py      AlarmPathMonitor: Zustand des Alarmwegs, nur über Ereignisse, ohne Netzwerkaufruf
  webhook.py         Handler; erfasst nur die Form des Aufrufs, keine Werte
  alarm.py           AlarmManager: Dedup (30 s), echt oder geplanter Probealarm, beide Zustände, Timer, Reset, Tests, Dispatcher-Signale
  schedule.py        Termine der geplanten Probealarme: Optionen lesen, Zeitfenster berechnen
  entry_store.py     Zähler je Termin, zuletzt eingerichtete Termine, gewähltes Verkehrsmittel, Zahl der Alarme und der Zusagen, mit Kalender die letzten Alarme, in .storage
  calendar_feed.py   Einsatzkalender: Adresse zerlegen, abrufen, nur Startzeiten lesen
  coordinator.py     CalendarCoordinator: Abrufplan nach Alarm und Rückmeldung, Fehler, Diagnose
  acceptance.py      Einsätze den Alarmen zuordnen, Zusage setzen und zurücknehmen, Wächter für den Filter
  features.py        Hinweise auf Funktionen, die mit einem Update kamen und eingerichtet werden müssen
  reply.py           ReplyClient: GET, Timeout 10 s, Lock, Doppelklick-Schutz
  transport.py       TransportSelection: gewähltes Verkehrsmittel, sonst Standard der Optionen
  services.py        Actions ff_agent.accept / reject / reset_alarm / reset_scheduled_test / simulate_alarm
  services.yaml      Felder und Selektoren der Actions
  trigger.py         Automations-Auslöser ff_agent.alarm_received
  triggers.yaml      Ziel des Auslösers (keine Felder)
  entity.py          Basisentität mit Gerät (DeviceEntryType.SERVICE)
  binary_sensor.py   alarm, scheduled_test, alarm_path_connected
  event.py           alarm, scheduled_test
  sensor.py          last_alarm, last_reply, last_acceptance, last_scheduled_test, scheduled_test_calls_1 bis _3, alarms_*, accepted_*
  select.py          transport
  button.py          accept, reject, reset_alarm, simulate_alarm, reset_scheduled_test, simulate_scheduled_test
  diagnostics.py     redigierte Diagnose
  config_flow.py     user, Menüs je Alarmweg, reconfigure, Options Flow (Menü: Einstellungen je Quelle, Probealarm-Termine)
  icons.json
  translations/      de.json, en.json, handgeschrieben (kein strings.json bei Custom)
  brand/             icon.png (256 px), icon@2x.png (512 px), ab HA 2026.3
tests/               pytest + pytest-homeassistant-custom-component
blueprints/          Automations-Vorlagen (automation/ff_agent/, je de und en)
hacs.json            HACS-Metadaten
```

Zweiter Eingang (ntfy-Modus), statt des Webhooks:

```text
 FF Agent --GET /<thema>/trigger--> ntfy.sh --WebSocket--> Integration ntfy (Core)
                                                              | event.<ntfy-Entität>
                                                              v  state_changed
                                         ntfy_source.py: Filterregel 1-6 (ADR 0003, 3.)
                                                              | async_handle_alarm(ts)
                                                              v
                                                     alarm.py: AlarmManager (wie oben)
```

## Datenfluss

```text
        FF Agent (Cloud)                               Home Assistant
 +------------------------------+        +-------------------------------------------+
 | Persönlicher Webhook (<=3)   |  HTTPS | Nabu-Casa-Cloudhook / externe URL         |
 | Generisch, POST, bei Alarm   |------->|   /api/webhook/<webhook_id>               |
 | (+ Test-/stille Alarme opt.) |  5 s   |        |                                  |
 | opt. Header X-FF-Agent-Token |        |        v                                  |
 +------------------------------+        | webhook.py: [Token prüfen -> 401+Repair]  |
                                         |   Form erfassen, 200 antworten            |
                                         |        |  WebhookCall (ohne Werte)        |
                                         |        v                                  |
                                         | alarm.py: AlarmManager                    |
                                         |   Dedup 30 s, Rücksetz-Timer              |
                                         |        |  Dispatcher-Signale              |
                                         |        v                                  |
                                         | event.alarm  binary_sensor.alarm          |
                                         | sensor.last_alarm      --> Automationen   |
                                         |                                           |
 +------------------------------+  HTTPS | button.accept/reject, ff_agent.accept/... |
 | /app2/missionreplies/<id>/   |<-------|   reply.py: GET, Lock, Timeout            |
 |   accept?transport=..&lat..  |        |        |  ReplyResult                     |
 |   reject                     |        |        v                                  |
 +------------------------------+        | sensor.last_reply, Fehler als Exception   |
                                         +-------------------------------------------+
```

## Entitäten (je Eintrag bzw. Person, ein Gerät)

| Entität | Key | Verhalten | Recorder |
|---|---|---|---|
| Binary-Sensor „Einsatz aktiv“ (bis 1.0.0 „Alarm aktiv“, Key unverändert) | `alarm` | an beim echten Alarm; aus nach der Rücksetzzeit (Option, Standard 30 min); nach einem Neustart **oder Reload** aus (der AlarmManager startet leer, auch das Dedup-Fenster) | Zustand |
| Event „Alarm“ | `alarm` | Event-Typ `alarm` je neuem echten Alarm und bei „Einsatz testen“; Attribut `simulated` (selbst ausgelöst); primärer Trigger; siehe „Zwei Ereignisse“ | Zeitstempel, `event_type`, `simulated` |
| Event „Probealarm“ (D) | `scheduled_test` | Event-Typ `scheduled_test` je geplantem Probealarm, auch bei einem echten Einsatz im Zeitfenster bis zur Zahl, und bei „Probealarm testen“; Attribut `simulated` | Zeitstempel, `event_type`, `simulated` |
| Sensor „Letzter Alarm“ | `last_alarm` | nur echte Alarme; `TIMESTAMP`, wird nach einem Neustart wiederhergestellt | Zeitstempel |
| Sensor „Alarme gesamt“ | `alarms_total` | Zahl der echten Alarme; `TOTAL_INCREASING`; Wert aus dem Store; siehe „Alarme zählen“ | Zahl |
| Sensoren „Alarme heute / diesen Monat / dieses Jahr“ | `alarms_day`, `alarms_month`, `alarms_year` | dieselbe Zählung im laufenden Zeitraum; `TOTAL` mit `last_reset`; ab Mitternacht 0 | Zahl, `last_reset` |
| Sensor „Zugesagte Einsätze gesamt“ | `accepted_total` | Zahl der zugesagten unter den gezählten Alarmen; `TOTAL`, weil der Wert sinken kann; siehe „Zugesagte Einsätze zählen“ | Zahl |
| Sensoren „Zugesagte Einsätze heute / diesen Monat / dieses Jahr“ | `accepted_day`, `accepted_month`, `accepted_year` | dieselbe Zählung im laufenden Zeitraum; `TOTAL` mit `last_reset` | Zahl, `last_reset` |
| Sensor „Letzte Rückmeldung via Home Assistant“ | `last_reply` | `ENUM`: `accepted`, `rejected`, `failed`, `no_mission` | Zustand |
| Sensor „Letzte Zusage via App und Home Assistant“ (K) | `last_acceptance` | `TIMESTAMP`; Beginn des jüngsten Einsatzes im Einsatzkalender oder letzte Zusage über Home Assistant, der spätere Wert; ohne Attribute; Wert aus dem Store; ersetzt den Binary-Sensor `last_mission_accepted` aus 1.2.0; siehe „Einsatzkalender“ | Zeitstempel |
| Select „Verkehrsmittel“ | `transport` | `car`, `feet` oder `bicycle`: was eine Zusage ohne eigene Angabe sendet; Ausgangswert ist `default_transport`; bleibt bis zur nächsten Änderung; sendet selbst nichts; siehe „Gewähltes Verkehrsmittel“ | Zustand |
| Button „Zusagen“ | `accept` | Rückmeldung mit gewähltem Verkehrsmittel und optional Standort | Zeitstempel |
| Button „Absagen“ | `reject` | Rückmeldung | Zeitstempel |
| Button „Alarm zurücksetzen“ | `reset_alarm` | schaltet „Einsatz aktiv“ sofort aus, stoppt den Timer; `last_alarm` bleibt, das Dedup-Fenster läuft weiter; ohne aktiven Alarm passiert nichts; kein Aufruf an FF Agent | Zeitstempel |
| Button „Einsatz testen“ | `simulate_alarm` | simuliert einen Einsatz, nur in Home Assistant; `EntityCategory.DIAGNOSTIC`; Fehler, solange ein Alarm von FF Agent aktiv ist; kein Aufruf an FF Agent | Zeitstempel |
| Binary-Sensor „Probealarm aktiv“ (D) | `scheduled_test` | an beim geplanten Probealarm; aus am Ende des Zeitfensters; nach Neustart oder Reload aus | Zustand |
| Sensor „Letzter Probealarm“ (D) | `last_scheduled_test` | `TIMESTAMP`, wird wiederhergestellt; Tests von Hand ändern ihn nicht | Zeitstempel |
| Sensoren „Eingänge beim letzten Probealarm (Termin 1..3)“ (D) | `scheduled_test_calls_<n>` | alle Eingänge im letzten Zeitfenster des Termins, auch Wiederholungen und echte; `DIAGNOSTIC`; Wert aus dem Store | Zahl |
| Button „Geplanten Probealarm zurücksetzen“ (D) | `reset_scheduled_test` | schaltet „Probealarm aktiv“ aus; Zähler und „Einsatz aktiv“ bleiben | Zeitstempel |
| Button „Probealarm testen“ (D) | `simulate_scheduled_test` | simuliert einen geplanten Probealarm für 5 Minuten; `DIAGNOSTIC`; sonst wie „Einsatz testen“ | Zeitstempel |
| Binary-Sensor „Alarmweg verbunden“ (W) | `alarm_path_connected` | Seite von Home Assistant empfangsbereit; `CONNECTIVITY`, `DIAGNOSTIC`; bei eigener Adresse nie an, sondern unbekannt; Attribute `alarm_path` und `reason`; siehe „Zustand des Alarmwegs“ | Zustand, `alarm_path`, `reason` |

(D): deaktiviert, solange der zugehörige Termin fehlt; (K): deaktiviert ohne Einsatzkalender; (W): versteckt, solange kein Alarmweg
eingerichtet ist. Siehe „Entitäten zu nicht Konfiguriertem“. Insgesamt sind es
27 Entitäten.

Dazu kommen die Actions `ff_agent.accept` (Felder `config_entry_id`, `transport`,
`latitude`, `longitude`), `ff_agent.reject`, `ff_agent.reset_alarm` und
`ff_agent.reset_scheduled_test` (je `config_entry_id`) sowie `ff_agent.simulate_alarm`
(`config_entry_id`, `kind`: `mission` als Standard oder `scheduled_test`). Ein eigenes
Bus-Event gibt es nicht. Eine Absage setzt „Einsatz aktiv“ nicht zurück.

## Einsatzkalender

ADR 0004, Aufgabe `261230-ical-zusagestatus`. Nur mit eingerichtetem Kalender gibt es einen Coordinator.

- **Alarm geht vor:** Der erste Abruf läuft nach dem Setup im Hintergrund. Kein Fehler des Kalenders
  berührt Setup, Alarm oder Rückmeldung.
- **Abrufplan** nach dem Alter des letzten echten Alarms: 5 Minuten (bis 15 Minuten), 15 Minuten (bis
  4 Stunden), 1 Stunde (bis 24 Stunden), sonst 6 Stunden. Zusätzlich einmal 120 bis 150 s nach dem Alarm
  und 30 s nach einer erfolgreichen Rückmeldung über Home Assistant. Die zusätzlichen Abrufe entfallen
  bei abgelehntem Zugriff, laufendem `Retry-After` und abgeschaltetem Polling.
- **Reihenfolge:** Der `AcceptanceTracker` ist der erste Listener des Coordinators, vor den Entitäten. Sie
  zeigen deshalb immer das Ergebnis desselben Abrufs. Ein eigenes Signal ist nicht nötig.
- **Letzte Zusage:** der spätere Wert aus dem jüngsten Einsatz im Kalender (höchstens 5 Minuten in der
  Zukunft) und der letzten bestätigten Zusage über Home Assistant. Alarme spielen für den Kalenderwert
  keine Rolle. Eine Absage löscht die Zusage zum selben Alarm; dazu gehört alles seit dem letzten Alarm.
  Schlägt der Abruf fehl oder schlägt der Wächter an, gilt nur eine Zusage über Home Assistant, die später
  ist als der letzte vertrauenswürdige Kalenderstand. Regeln: ADR 0004, Nachtrag.
- **Speicher:** unter `calendar` die echten Alarme der letzten 14 Tage (mindestens der letzte, höchstens 50)
  mit Empfangszeit, Stand der Zusage und Startzeit des zugeordneten Einsatzes, dazu die Zahlen des
  Wächters, der Beginn des jüngsten Einsatzes und die letzten beiden Zusagen über Home Assistant. Ohne Kalender fehlt der Schlüssel; „Kalender entfernen“ löscht ihn.
- **Zuordnung zu Alarmen** (für Diagnose, Rücknahme und spätere Zusagezähler): Start des Einsatzes höchstens 30 Minuten vor und 5 Minuten nach dem Alarm, eins zu eins;
  bestehende Zuordnung zuerst, dann über Home Assistant zugesagte Alarme, dann der kleinste Abstand. Es
  zählen nur Alarme, die vor dem Beginn des Abrufs ankamen.
- **Rücknahme** der Zuordnung und der Zusage über Home Assistant dazu nach zwei erfolgreichen Abrufen ohne
  den Einsatz. Der Kalenderwert folgt jedem Abruf sofort. Sind alle Einsätze auf einmal weg (vorher
  mindestens zwei), wird nichts zurückgenommen, und der Vergleichswert des Wächters bleibt stehen.
- **Wächter:** Stehen vor der gemerkten Grenze (14 Tage vor dem letzten Abruf) mindestens drei Einsätze
  mehr als damals, fehlt vermutlich der Filter in FF Agent. Der Kalenderwert gilt nicht mehr, und das Issue
  `calendar_filter_<entry_id>` erscheint. Es endet, wenn die Zahl wieder passt oder der Nutzer den
  Kalender neu bestätigt.
- **Zähler:** „Zugesagte Einsätze“ zählt weiter nur Zusagen über Home Assistant (ADR 0004, 5.).

## Alarme zählen

Aufgabe `261226-alarmzaehler`. Der `AlarmManager` zählt im `EntryStore` genau dort, wo er einen
echten Alarm meldet, also nach Dedup und nach der Prüfung der Termine. Simulationen laufen an der
Stelle vorbei. Gezählt wird auch bei deaktivierten Sensoren.

- **Speicher:** unter `alarms` die Gesamtzahl (`total`) und je Zeitraum (`periods`) der erste Tag und
  die Zahl des letzten Zeitraums mit einem Alarm. Gespeichert wird hier nur ein Datum, nie eine Uhrzeit
  (Uhrzeiten nur mit Kalender, siehe „Einsatzkalender“);
  das Datum des Tageszählers ist der Tag des letzten Alarms. Ältere Dateien ohne `alarms` ergeben
  0; eine ältere Version der Integration verwirft `alarms` beim Speichern.
- **Kein Zurücksetzen im Speicher:** Beim Lesen gilt die Zahl nur, wenn der gespeicherte erste Tag
  zum laufenden Zeitraum gehört, sonst 0. Deshalb stimmt der Wert auch, wenn Home Assistant um
  Mitternacht aus war. Ein Timer auf die nächste lokale Mitternacht schreibt nur den Zustand neu;
  er rechnet mit dem Kalendertag, nicht mit 24 Stunden (Zeitumstellung), und folgt einer geänderten
  Zeitzone.
- **Zeitpunkt:** Es zählt die Ankunft in Home Assistant, nicht der Zeitstempel der ntfy-Meldung.
  Ein Alarm wenige Sekunden um Mitternacht kann so in den neuen Tag fallen.
- **`state_class`:** „gesamt“ ist `TOTAL_INCREASING`, denn der Wert steigt nur. Die Zeiträume sind
  `TOTAL` mit `last_reset` (Beginn des Zeitraums): So kennt die Statistik den Neubeginn, statt ihn
  aus einem fallenden Wert zu schließen. Bei `TOTAL_INCREASING` ist `last_reset` nicht erlaubt.
  `MEASUREMENT` ergäbe nur Mittelwerte statt Summen.
- **Reihenfolge:** `SIGNAL_ALARM_COUNT` geht vor `SIGNAL_ALARM` hinaus, damit eine Automation auf das
  Event schon den neuen Stand liest.
- **Absturz:** Gespeichert wird mit 1 s Verzögerung und beim Beenden. Nur ein Absturz in dieser
  Sekunde verliert den Alarm in der Zählung; dafür wartet der Alarm nie auf die Platte.
- **Neuladen:** Das Dedup-Fenster ist flüchtig. Eine Wiederholung direkt nach einem Neustart ist wie
  bisher ein neuer Alarm und zählt noch einmal.
- **Sichtbar** immer, wie „Letzter Alarm“ und die Event-Entität, auch ohne Alarmweg: Den Webhook hat
  jeder Eintrag, und ein Versteckt-Zustand wäre bei diesen Entitäten uneinheitlich.

## Zugesagte Einsätze zählen

Aufgabe `261227-zusagezaehler`. Jeder gezählte Alarm ergibt im Speicher ein `CountedAlarm` (erste
Tage seiner Zeiträume, zugesagt ja/nein). Der `AlarmManager` hält das neueste, solange „Einsatz
aktiv“ durch einen echten Alarm an ist. Es gibt keinen Alarm mit Zusage, den der Alarmzähler nicht
kennt.

- **Nur über Home Assistant:** Button, Action und Handy-Knopf laufen alle durch den `ReplyClient`.
  Rückmeldungen in der FF-Agent-App, per SMS oder Anruf sind nicht sichtbar. Es zählt nur, solange
  „Einsatz aktiv“ an ist (Rücksetzzeit, Standard 30 Minuten).
- **Zuordnung beim Senden:** Der `ReplyClient` merkt sich den Alarm unmittelbar vor der Anfrage, nach
  dem Warten auf eine laufende. Kommt die Antwort erst nach dem Ende, nach einem neuen Alarm oder
  nach dem Entladen, zählt sie trotzdem für den richtigen. Trifft ein weiterer Alarm ein, gilt die
  Rückmeldung für den neuesten. Eine Wiederholung im Dedup-Fenster ist kein neuer Alarm. Ein
  geplanter Probealarm während eines aktiven Einsatzes ändert die Zuordnung nicht.
- **Letzte erfolgreiche Rückmeldung entscheidet**, höchstens 1 je Alarm. Eine Anfrage ohne 2xx oder
  mit der Antwort „kein passender Einsatz aktiv“ (`no_mission`) ändert nichts. Bei Timeout oder Abbruch ist offen, was FF Agent gespeichert hat; der Zähler rät nicht,
  sondern behält den letzten bestätigten Stand. Der Wiederholschutz ist nach einem Fehlschlag aus,
  die nächste Rückmeldung wird also gesendet und klärt den Stand. Eine übersprungene Wiederholung
  wurde nicht gesendet und zählt nicht.
- **Zeiträume des Alarms:** Zusage und Rücknahme wirken auf Tag, Monat und Jahr des Alarms. Steht im
  Speicher schon ein anderer Zeitraum, bleibt dieser bei der Rücknahme unberührt.
- **`state_class`:** `TOTAL` auch für „gesamt“, ohne `last_reset`. Der Wert kann sinken; bei
  `TOTAL_INCREASING` hielte die Statistik das für einen Neubeginn und zählte den ganzen Rest noch
  einmal dazu.
- **Speicher:** unter `accepted`, aufgebaut wie `alarms`; ältere Dateien ergeben 0. Welcher Alarm
  zugesagt ist, steht nicht in der Datei: Nach Neustart oder Neuladen ist „Einsatz aktiv“ aus, eine
  Rücknahme also nicht mehr möglich. Nach dem Löschen des Eintrags schreibt eine späte Antwort keine
  Datei mehr.
- **Reihenfolge und Fehler:** `SIGNAL_ACCEPTED_COUNT` geht vor `SIGNAL_REPLY` hinaus. Ein Zählfehler
  wird nur mit dem Typnamen geloggt; die Rückmeldung gilt weiter als gesendet.

## Gewähltes Verkehrsmittel

Plan: `docs/plaene/261227-verkehrsmittel.md`. `TransportSelection` (`transport.py`) liefert den Wert
für jede Zusage ohne eigene Angabe: Button, Blueprint-Knopf und `ff_agent.accept` ohne `transport`.
Das gilt auch bei deaktivierter Entität, deshalb liegt der Wert im `EntryStore` und nicht in
`RestoreEntity`.

- **Kein Rückfall.** Eine Auswahl gilt ohne Frist, über Reload und Neustart hinweg (Entscheidung
  des Nutzers, 2026-12-27).
- **Gespeichert** wird unter `transport` der gewählte Wert mit dem Standard zum Zeitpunkt der
  Auswahl. Weicht der heutige Standard davon ab, ist die Auswahl ungültig und wird beim Laden
  gelöscht. Die Wahl des Standardwerts löscht sie ebenfalls.
- **Wiederholschutz:** Als gleiche Rückmeldung gilt nur gleiche Aktion mit gleichem
  Verkehrsmittel. Ein anderer Standort allein bleibt eine Wiederholung. Übersprungen wird nur,
  wenn die letzte Anfrage erfolgreich war: Nach einem Fehlschlag oder Abbruch ist offen, was FF
  Agent gespeichert hat, deshalb wird die nächste Rückmeldung immer gesendet.
- **Ein neuer Alarm vor dem Klick hebt den Wiederholschutz auf**, auch ein geplanter Probealarm, nicht aber eine
  Wiederholung im Dedup-Fenster oder ein simulierter Alarm. `AlarmManager.alarm_number` steigt mit
  jedem neuen Alarm; der `ReplyClient` merkt sich zum Erfolg die Nummer beim Senden und
  vergleicht sie mit der Nummer beim Klick, gelesen vor dem Lock. Trifft ein Alarm ein, während eine
  Rückmeldung läuft, wird ein Klick danach also gesendet. Ein Doppelklick, der beim Eintreffen des
  Alarms schon wartet, wird übersprungen: Er galt nicht dem neuen Alarm.
- **Diagnose** nennt nur `transport_selected` (ja/nein), das Log nichts.

## Zustand des Alarmwegs

Plan: `docs/plaene/261227-verbindungssensor.md`. `AlarmPathMonitor` (`alarm_path.py`) läuft je
geladenem Eintrag, auch bei deaktivierter Entität, und kennt nur den Weg, der beim Laden galt.
Ein Wechsel des Wegs lädt den Eintrag neu.

- **Nur die Seite von Home Assistant.** Ob FF Agent richtig eingerichtet ist, prüft der Sensor
  nicht. Es gibt keinen Netzwerkaufruf und kein Polling. Ein eingegangener Alarm ändert nichts.
- **Cloud:** an, wenn verbunden; `cloud_disconnected`, `cloudhook_missing` (hat Vorrang, denn nur
  dort muss der Nutzer handeln).
- **Eigene Adresse:** nie an. Mit externer Adresse unbekannt (`not_verifiable`), sonst aus
  (`no_external_address`).
- **ntfy:** spiegelt die Verfügbarkeit der ntfy-Entität, `unknown` zählt als an;
  `ntfy_disconnected`, `ntfy_entity_missing`.
- **Cloud-Adresse verloren:** Im Eintrag bleibt `cloudhook` wahr, `cloudhook_url` wird `None`.
  Diese Kombination übersteht einen Neustart; „Neu konfigurieren“ legt dann eine neue Adresse an.
  Geschrieben wird nur, wenn Webhook-ID, `cloudhook` und eine gespeicherte URL noch zum Stand des
  Monitors passen, weil „Neu konfigurieren“ die alte Adresse löscht, während er noch läuft. Ein
  Verlust bei nicht geladenem Eintrag bleibt unerkannt.
- **Kein Repair-Issue** bei einem Ausfall. Das bestehende `ntfy_entity_missing` bleibt.

## Geplante Probealarme

Plan: `docs/plaene/261227-probealarm-zeitfenster.md`. Je Person sind bis zu drei Termine
möglich. FF Agent liefert keine Einsatzdaten, deshalb entscheiden nur Uhrzeit und Anzahl.
**Technische Grenze:** Ein echter Einsatz im Zeitfenster gilt als Probealarm, bis die
eingestellte Zahl überschritten ist, ohne eingestellte Zahl im ganzen Zeitfenster.

- **Nie sperren:** Kein Eingang von FF Agent wird wegen eines Termins verworfen. Zusage und
  Absage werden auch während eines geplanten Probealarms wirklich gesendet.
- **Einordnung:** Jeder angenommene Eingang im Zeitfenster zählt, auch eine Wiederholung.
  Bis zur Zahl `test_calls` ist er ein geplanter Probealarm, ab dem nächsten ein echter
  Alarm. Ohne `test_calls` sind alle Eingänge im Zeitfenster Probealarme. Abgelehnte
  Aufrufe (Token) und wiederhergestellte ntfy-Werte zählen nicht.
- **Fehler bei der Einordnung:** Der Eingang gilt dann als echter Alarm; geloggt wird nur der
  Fehlertyp.
- **Grenze bei ntfy:** Zwei Meldungen mit demselben Zeitstempel zählen als eine, weil
  `ntfy_source.py` gleiche Zeitstempel ignoriert. Die Zahl kann dann zu niedrig sein, und ein
  echter Einsatz würde einen Eingang später erkannt.
- **Dedup je Art:** Ein echter Alarm ist nie die Wiederholung eines Probealarms. Folgt auf
  einen Probealarm ein echter Alarm, wird er immer gemeldet. Ein Probealarm in einem
  Zeitfenster, das später endet, ist neu.
- **Zwei Zustände:** Ein Probealarm schaltet nur „Probealarm aktiv“, der Eingang über der
  Zahl zusätzlich „Einsatz aktiv“. Jeder Zustand hat seinen eigenen Timer und Reset; ein
  Probealarm verlängert keinen laufenden Einsatz.
- **Überlappende Termine:** Der Eingang zählt in jedem. Ist einer über seiner Zahl, ist der
  Alarm echt; sonst gilt das späteste Ende.
- **Zeitfenster:** Der Start gehört dazu, das Ende nicht. Gerechnet wird in der Zeitzone von
  Home Assistant, die Dauer in echter Zeit. Bei der Zeitumstellung gilt für eine doppelte
  Uhrzeit der erste Durchlauf, eine fehlende rückt um eine Stunde nach hinten. Bei einem
  Fenster über Mitternacht zählt der Tag des Starts.
- **Speicher:** `.storage/ff_agent.<entry_id>` hält je Termin den Start des Zeitfensters und
  die Zahl der Eingänge, dazu die zuletzt eingerichteten Termine. Geschrieben wird mit 1 s
  Verzögerung. Eine unlesbare Datei verhindert den Alarm nicht, die Zählung beginnt neu.
  Ohne Termine, ohne gewähltes Verkehrsmittel und vor dem ersten echten Alarm entsteht keine Datei; mit dem Eintrag wird sie gelöscht.
- **Änderungen im laufenden Zeitfenster** laden den Eintrag neu, beide Zustände gehen aus.
  Andere Dauer oder Zahl: Die Zählung läuft weiter. Anderer Start: Sie beginnt neu. Termin
  gelöscht: Eingänge gelten sofort als echt, der Zähler ist weg.

## Zwei Ereignisse: „Alarm“ und „Probealarm“

Plan `docs/plaene/261228-testfeedback.md`, PR 1 (Entscheidung des Nutzers, 2026-12-28). Jeder
gemeldete Alarm löst genau eine der beiden Event-Entitäten aus. Die Art steht im Event-Typ, das
Attribut `scheduled_test` gibt es nicht mehr. Beide Entitäten hören auf `SIGNAL_ALARM` und
`SIGNAL_SIMULATED_ALARM` und übergehen die andere Art; der `AlarmManager` weiß davon nichts.

| Vorfall | Event | Binary-Sensor | Zähler, „Letzter …“ | Rückmeldung |
|---|---|---|---|---|
| Alarm außerhalb eines Zeitfensters | `alarm` | `alarm` | Alarmzähler, `last_alarm` | wird gesendet |
| Eingang im Zeitfenster bis zur Zahl, oder ohne Zahl | `scheduled_test` | `scheduled_test` | `last_scheduled_test`, `scheduled_test_calls_<n>` | wird gesendet |
| Eingang über der Zahl | `alarm` | `alarm` | Alarmzähler, `last_alarm`, `scheduled_test_calls_<n>` | wird gesendet |
| „Einsatz testen“, `kind: mission` | `alarm`, `simulated` | `alarm` | unverändert | gesperrt |
| „Probealarm testen“, `kind: scheduled_test` | `scheduled_test`, `simulated` | `scheduled_test` | unverändert | gesperrt |

**Folge:** Ein echter Einsatz im Zeitfenster meldet sich nur über „Probealarm“. Wer nur auf „Alarm“
hört, verpasst ihn, bis die Zahl überschritten ist. Darauf weisen Dialoge, Blueprints und README hin.

## Entitäten zu nicht Konfiguriertem

**Verbindlicher Grundsatz, auch für künftige Entitäten** (Entscheidung des Nutzers, 2026-12-28,
Plan `docs/plaene/261228-testfeedback.md`, PR 2): Gehört eine Entität zu etwas, das der Nutzer nicht
eingerichtet hat, wird sie angelegt, aber **deaktiviert** (`disabled_by: integration`).

**Ausnahme „Alarmweg verbunden“:** Er wird **versteckt** statt deaktiviert. Ein Alarmweg kann im
laufenden Betrieb dazukommen, etwa mit einer externen Adresse. Einblenden geht ohne Neuladen,
Aktivieren bräuchte immer eins. Sobald es einen Alarmweg gibt, blendet `AlarmPathMonitor` ihn ein und
versteckt ihn **nie wieder**: Fällt die externe Adresse weg, ist das ein Ausfall und muss sichtbar
bleiben.

**Probealarm-Entitäten:** Fünf hängen daran, ob es überhaupt einen Termin gibt (`SCHEDULE_ENTITIES`),
die drei Eingangs-Sensoren am eigenen Termin. Beim ersten Anlegen entscheidet
`entity_registry_enabled_default`; das wirkt nicht auf vorhandene Einträge. Danach ändert
`_async_follow_schedules` (`__init__.py`) die Registry, vor dem Laden der Plattformen und nur bei
einem Wechsel der Termine seit dem letzten Laden:

| Wechsel | `disabled_by` vorher | Aktion |
|---|---|---|
| Termin eingerichtet | `integration` | aktivieren |
| Termin gelöscht | leer | deaktivieren (`integration`) |
| beides | `user` oder anderer Wert | nichts |
| kein Wechsel | beliebig | nichts |

- **Die Wahl des Nutzers bleibt:** Von ihm Deaktiviertes und Verstecktes ändert die Integration nie.
  Ohne Termin von Hand Aktiviertes bleibt über Reload und Neustart aktiv. Home Assistant speichert
  aber nicht, wer aktiviert hat: Das Löschen eines später angelegten Termins deaktiviert auch das.
- **Umstellung:** Unveröffentlichte Stände haben diese Entitäten versteckt. Bei `hidden_by:
  integration` wird die Markierung geleert und ohne Termin stattdessen deaktiviert.
- **Fallstrick Rest-Zustand:** Beim Entladen schreibt Home Assistant `unavailable`. Wird die Entität
  erst danach deaktiviert, bliebe das bis zum Neustart stehen, deshalb `hass.states.async_remove`.
- **Fallstrick 30 Sekunden:** Home Assistant bemerkt das Aktivieren (`EntityRegistryDisabledHandler`)
  und lädt den Eintrag 30 s später noch einmal, zusätzlich zum Neuladen durch das Speichern. Das
  passiert nach jedem neuen Termin, nicht beim Ändern, Löschen, Umstellen oder Neustart. Der zweite
  Durchlauf sieht keinen Wechsel, also keine Schleife. Ein Alarm in diesen 30 s wird wie bei jedem
  Neuladen zurückgesetzt, die Zähler der Eingänge bleiben. Das ist hingenommen und steht im
  Termin-Dialog und in der README.
- **„Letzter Probealarm“:** Home Assistant hält den Wert einer entfernten Entität 7 Tage. Kommt in
  dieser Zeit ein neuer Termin, erscheint er wieder, sonst `unknown`.
- **Keine Logik hängt an einer Entität:** Einordnung, Zahl, Zähler und Rückmeldung laufen weiter,
  auch wenn der Nutzer alle Probealarm-Entitäten deaktiviert. Deaktiviert er aber das Event
  „Probealarm“ trotz Termin, meldet im Zeitfenster kein Event, auch nicht bei einem echten Einsatz
  bis zur Zahl. Davor warnt die README.

## Hinweise auf neue Funktionen

**Regel (Nutzer, 2026-12-30):** Bringt ein Update eine Funktion mit, die ohne Einrichtung nichts tut, wird der
Nutzer aktiv darauf hingewiesen. Dafür braucht jede solche Funktion einen Eintrag in `FEATURES` (`features.py`)
und die Texte `issues.new_feature_<key>` in beiden Sprachen, mit dem Klickpfad. Heißt der Key wie der
Menüpunkt der Optionen, prüft `tests/test_features.py` auch den Klickpfad. Freiwillige Prüfungen (zum Beispiel die
der Rückmelde-URL) und geänderte Texte bekommen keinen Hinweis.

- **Form:** Repair-Issue `new_feature_<key>_<entry_id>`, Warnung, je Eintrag. Nicht „fixable“: Ein Repair-Flow
  kann in Home Assistant 2026.3 nicht in die Optionen eines Eintrags weiterleiten. Stattdessen öffnet der Knopf
  des Hinweises (`learn_more_url` mit `homeassistant://`) die Seite der Integration.
- **Nur nach einem Update:** Neue Einträge speichern in `data` unter `known_features` alle Funktionen ihrer
  Version. Fehlt eine Funktion dort, ist der Eintrag älter als sie. Eine Migration ist nicht nötig. Einträge,
  die mit 1.1.0 neu angelegt wurden, sind davon nicht zu unterscheiden und bekommen beide Hinweise.
- **Ende:** Ist die Funktion eingerichtet, kommt sie in `known_features`, und der Hinweis verschwindet. Er
  kehrt nicht zurück, wenn der Nutzer die Einrichtung später löscht.
- **Ignorieren:** Home Assistant merkt sich das im Issue, auch über Neustarts. Deshalb wird ein offener Hinweis
  beim Setup nie gelöscht, nur erneut angelegt. Beim Entfernen des Eintrags werden alle gelöscht.
- **Alarm geht vor:** Ein Fehler in den Hinweisen bricht weder Setup noch Entfernen ab. Geloggt wird nur der
  Fehlertyp. Ein ungültiges `known_features` zählt als leer.

## Selbst ausgelöste Tests

Zum Testen von Automationen (Pläne `docs/plaene/261226-probealarm.md` und
`261227-probealarm-zeitfenster.md`). Es gibt zwei Arten: „Einsatz testen“ und „Probealarm
testen“. Sie heißen nie „Testalarm“: Die Testalarme von FF Agent kommen über den echten Weg
an und zählen wie jeder andere Eingang.

- Der `AlarmManager` merkt sich `simulated` zum aktiven Zustand. Der Test nutzt ein
  eigenes Dispatcher-Signal (`SIGNAL_SIMULATED_ALARM`), auf das nur die Event-Entitäten hören.
  `SIGNAL_ALARM`, „Letzter Alarm“, „Letzter Probealarm“, die Zähler und das Dedup-Fenster
  bleiben Eingängen von FF Agent vorbehalten.
- „Einsatz testen“ nutzt die normale Rücksetzzeit, „Probealarm testen“ dauert 5 Minuten. Der
  passende Reset, Reload und Neustart beenden den Test. Gespeichert wird nichts; nur die Event-Entitäten stellen ihr letztes
  Event samt Attribut wieder her. Sie beschreiben also das letzte Event.

| Lage | Verhalten |
|---|---|
| Test, nichts aktiv | Event der passenden Entität mit `simulated: true`, passender Zustand an, Zusage und Absage gesperrt |
| Test während eines Tests | Neues Event, die Zeit beginnt neu; die andere Art endet vorher |
| „Probealarm testen“ ohne Termin und mit deaktiviertem Event „Probealarm“ | `ServiceValidationError` (`scheduled_test_not_set_up`), nichts ändert sich: Keine Automation würde starten, Zusagen wären aber gesperrt. Mit Termin oder von Hand aktiviertem Event läuft der Test. Die Fehler der nächsten Zeile haben Vorrang |
| Test während eines Alarms von FF Agent | `ServiceValidationError` (`real_alarm_active` bzw. `scheduled_test_active`), nichts ändert sich |
| Eingang von FF Agent während eines Tests | Gewinnt immer: keine Dedup-Prüfung, Sperre weg; der Zustand des Tests geht aus, der des Eingangs an |

Die Sperre sitzt in `async_send_reply`, dem gemeinsamen Weg von Buttons und Actions
(`simulated_alarm_active`). Sie greift, bevor ein Request entsteht; „Letzte Rückmeldung via Home Assistant“ und
die Zähler bleiben unverändert. Der `ReplyClient` prüft sie erneut, sobald eine wartende
Rückmeldung an der Reihe ist; eine bereits laufende Anfrage wird nicht zurückgeholt.

## Auslöser

`ff_agent.alarm_received` (`trigger.py`, Plan `docs/plaene/261227-ausloeser.md`) hört auf die
Event-Entitäten „Alarm“ und „Probealarm“ des Ziels. Andere Entitäten eines Geräts, Bereichs oder Labels und
fremde Event-Entitäten filtert er über die Registry heraus.

- **Er feuert nur**, wenn alter und neuer Zustand vorhanden sind, der alte nicht `unavailable`
  und der neue weder `unavailable` noch `unknown` ist, der Zeitstempel sich geändert hat,
  `event_type` gleich `alarm` oder `scheduled_test` ist. `unknown` als alter Zustand ist
  erlaubt: Das ist der erste Alarm.
- **Das Ziel entscheidet, keine Option.** Der Auslöser hört wörtlich auf die gewählten Entitäten und
  ergänzt nie die Schwester-Entität. Nur „Alarm“ gewählt heißt: kein Start beim geplanten
  Probealarm, auch nicht bei einem echten Einsatz im Zeitfenster. Die frühere, nie veröffentlichte
  Option `alarm_type` ist entfallen und macht die Konfiguration ungültig, damit niemand glaubt, sie
  wirke noch. Selbst ausgelöste Tests feuern immer, passend zu ihrer Art; wer sie auslassen will,
  prüft `trigger.simulated`.
- **Gerät, Bereich, Label:** Home Assistant lässt versteckte und deaktivierte Entitäten dabei aus. Ohne
  Termin gehört „Probealarm“ also nicht dazu. Mit dem ersten Termin feuert der Auslöser auch dafür,
  ohne dass die Automation neu geladen wird; das Aktivieren selbst feuert nicht.
- **Daten:** `entity_id`, `simulated`, `scheduled_test` (aus dem Event-Typ), `from_state`,
  `to_state`. Fehlt `simulated`, gilt `false`. Die Daten landen im Automations-Trace; der Auslöser protokolliert
  nichts.
- **Keine eigene Dedup:** Eine Wiederholung erzeugt kein Event, also feuert auch nichts.
- **Grenze:** Die Event-Entität meldet sich vor den Binary-Sensoren. Eine Bedingung auf „Einsatz
  aktiv“ kann den alten Stand sehen.

## Blueprints

Drei Automations-Vorlagen liegen unter `blueprints/automation/ff_agent/`, je eine Datei auf
Deutsch (`_de`) und Englisch (`_en`): `alarm_light`, `alarm_announcement`,
`alarm_notification` (Plan `docs/plaene/261226-blueprints.md`). HACS installiert sie nicht;
Nutzer importieren sie über Home Assistant.

- **Dateinamen und Eingabe-Schlüssel sind fest.** Ein Umbenennen bricht den erneuten Import
  und bestehende Automationen. Neue Eingaben brauchen einen Standardwert.
- **Beide Sprachfassungen haben dieselbe Logik.** Sie unterscheiden sich nur in Namen,
  Beschreibungen, Textstandards und `stop`-Gründen; Texte stehen nie in Vorlagen (Templates).
  `tests/test_blueprints.py` prüft das. Änderungen also immer in beiden Dateien.
- **Eine alte Meldung sendet nie.** Die Aktions-IDs gelten je Lauf (`context.id`), und nur
  der wartende Lauf reagiert. Nach Ablauf, neuem Alarm, Neustart oder Neuladen sind die
  Knöpfe wirkungslos. Ein dauerhafter Trigger auf die Knöpfe ist deshalb verworfen.
- **Ohne Bestätigung ist unklar, ob eine Antwort angekommen ist.** `mode: restart` bricht
  auch einen laufenden Request ab, wenn währenddessen ein neuer Alarm kommt.
- **`ttl` der Meldung zählt in Millisekunden** und verfällt mit der Antwortzeit. Das
  Push-Gateway verwirft `ttl: 0` (`if (req.body.data.ttl)`), dann gälte der FCM-Standard von
  vier Wochen. `timeout` zählt in Sekunden.
- **Ein selbst ausgelöster Test sendet nie**, auch nicht nach seinem Ende: Der Lauf merkt sich
  `is_simulated` und ruft `ff_agent.accept`/`reject` dann nicht auf. Beim geplanten
  Probealarm von FF Agent wird dagegen wirklich gesendet.
- **Die Auswahl der Ereignisse entscheidet** über geplante Probealarme, auch simulierte. Die Vorlagen
  erkennen die Art am `event_type`; alles außer `scheduled_test` zählt als Einsatz. Der Schalter
  `run_on_simulated` gilt nur für „Einsatz testen“. Ein gespeicherter Wert des entfallenen
  `run_on_scheduled_test` stört nicht.
- **Der Config-Eintrag wird aus der auslösenden Entität abgeleitet** (`config_entry_id`), damit eine
  Antwort immer zur alarmierten Person gehört. Beim Start von Hand gilt die erste gewählte. Die
  Eingabe `alarm_entity` der Handy-Meldung ist eine Liste; ein alter Einzelwert geht weiter.
- **Import vom Branch `main`:** Änderungen sind sofort öffentlich. Neue Funktionen der
  Integration dürfen die Vorlagen nur mit Rückfall für das letzte Release nutzen.
- **Kein `ff_agent.`-Auslöser in den Vorlagen.** `min_version` prüft nur Home Assistant, nicht
  die Integration, und einen Rückfall im YAML gibt es nicht: Mit 1.0.0 wäre die Automation
  ungültig und bliebe beim Alarm still. Ein Test verbietet es. Falls später doch nötig: neue
  Dateien unter neuem Namen, frühestens nach dem Release.
- **Tests:** Das Paket `mobile_app` importiert viele nicht installierte Bibliotheken. Die
  Tests setzen ein leeres Paket an seine Stelle und laden nur die echte Geräte-Aktion.

## Config-Eintrag

- **Version 1.2** (`VERSION = 1`, `MINOR_VERSION = 2`). `async_migrate_entry` ergänzt bei
  1.1-Einträgen `alarm_source = "webhook"` und die drei ntfy-Schlüssel mit `None`;
  vorhandene Werte gewinnen. Einträge mit `version > 1` werden abgelehnt.
- **`data`** (alles Geheimnisse außer `reply_host`, `cloudhook`, `alarm_source` und
  `ntfy_server`): `reply_id`, `reply_host`, `alarm_source` (`webhook`/`ntfy`),
  `webhook_id`, `cloudhook`, `cloudhook_url`, `header_token`, `ntfy_entity_uuid`
  (Registry-UUID), `ntfy_topic`, `ntfy_server`, dazu `known_features` (kein Geheimnis, siehe
  „Hinweise auf neue Funktionen“). Webhook-ID und Token bleiben im
  ntfy-Modus ruhend erhalten, damit ein Wechsel zurück ohne Sonderfall geht.
- **`options`:** `require_token` (Standard aus), `reset_minutes`, `default_transport`
  (`car`, `feet` oder `bicycle`; an FF Agent gehen `CAR`, `FEET`, `BICYCLE`) und
  `location_source` (`none`, `home`, `manual` oder `entity`; Standard `none`),
  dazu `test_schedules`: Termine unter den Schlüsseln `"1"` bis `"3"` mit `frequency`
  (`weekly`, `first` bis `fourth`, `last`), `weekday`, `time`, `duration` (1 bis 60 Minuten)
  und optional `test_calls` (1 bis 50). Ohne Termine fehlt der Schlüssel. Ungültige Termine
  werden beim Laden übersprungen.
  Der Options-Flow behält seit 261018-standort-quelle alle übrigen Optionen bei und ersetzt
  nur die Standortschlüssel. Unbekannte oder veraltete Nicht-Standortschlüssel bleiben
  dadurch dauerhaft erhalten.
  Zur Quelle gehören nur ihre eigenen Werte: bei `manual` `location_latitude` und
  `location_longitude`, bei `entity` `location_entity` (`person` oder `device_tracker`);
  bei `home` wird nichts gespeichert, die Zuhause-Position von Home Assistant liest
  `reply.py` erst beim Senden. Der Einrichtungsschritt `reply_settings` fragt
  Verkehrsmittel und Quelle ab, bei `manual`/`entity` folgt ein Schritt
  (`location_manual`/`location_entity`); die Werte landen beim Anlegen in `options`.
  Optionen ohne `location_source` (aus der Zeit davor) leitet `configured_location_source()` ab:
  mit `location_entity` gilt `entity`, sonst `none`. Eine Migration gibt es dafür nicht
  (Entscheidung im PR zu `261018-standort-quelle`).
- **Flows:**
  - `user` mit Name und Rückmelde-URL. Danach das Menü `reply_check`: freiwillige Prüfung der URL,
    nur auf Wahl des Nutzers, weil sie bei offenem Einsatz eine echte Absage ist (ADR 0002,
    Abschnitt 3; `async_check_reply_url()` in `reply.py`). Danach der Schritt `reply_settings` (Standard-Verkehrsmittel,
    Standortquelle; ohne Zonen, die Werte hängt `reply.py` bei jeder Zusage
    an; an der gespeicherten Rückmelde-UUID ändert sich nichts) und die Frage „Nutzt du Home Assistant Cloud?“ (Menü
    `alarm_source` bzw. `alarm_source_cloud`) und je Pfad ein Einrichtungsdialog
    (`cloud_setup`/`cloud_setup_retry`/`cloud_not_connected` bzw. `ntfy`, `ntfy_select`).
    Plan: `docs/plaene/261017-alarmquelle-ntfy.md`.
  - `reconfigure`: Rückmelde-URL ändern (eine neue mit demselben Menü `reply_check`), Alarmweg wechseln, neue geheime Adresse
    (Webhook-ID und Token bzw. ntfy-Thema) erzeugen
  - Options Flow mit dem Menü `init`: `settings` und `test_schedules` (Übersicht, darin
    `add_schedule`, `edit_schedule`, `delete_schedule`; bei mehreren Terminen vorher
    `choose_schedule`). `settings` mit Anzeige der Webhook-URL, des Token-Headers und des Tokens; im
    ntfy-Modus Schritt `ntfy` mit Entität und FF-Agent-Adresse, ohne Token-Schalter
  - Repair-Issue `ntfy_entity_missing`, wenn die ntfy-Entität fehlt, fremd oder
    deaktiviert ist; das Setup schlägt dann nicht fehl. Selbstheilung: Ein neues Abo
    desselben Themas erzeugt eine neue Subentry und Entität. Beim Setup und bei jedem
    Registry-Ereignis `create`, solange die Entität fehlt, sucht die Integration über das
    gespeicherte Thema, übernimmt die neue Registry-UUID und lädt neu (nicht, wenn ein
    anderer Eintrag die Entität nutzt)
  - Reconfigure im ntfy-Modus ohne „Neue geheime Adresse“ und mit gültiger Entität
    speichert nur die Rückmelde-URL, ohne ntfy-Dialog. Ein unlesbares Thema ergibt keine
    URL im Abschluss (`ntfy_topic_unknown`); eine unerreichbare Webhook-Adresse im
    Reconfigure den Abschluss `reconfigure_successful_local`
  - Abschlussdialog, Options-Text und README nennen die empfohlenen Feldwerte für FF Agent
    (ADR 0002, Abschnitt 5a)
  - Reauth erst nach Klärung von Annahme A7

## Datenschutz

- **Geheimnisse:** Rückmelde-UUID, Webhook-ID bzw. Cloudhook-URL, das Header-Token, das
  ntfy-Thema (samt der daraus gebildeten URL), die Registry-UUID und die `entity_id` der
  ntfy-Entität. Die `entity_id` enthält das Thema, wenn das Abo keinen Anzeigenamen hat.
  Von eingehenden Headern wird nur der Name erfasst, nie der Wert. Die Geheimnisse stehen nie in
  Logs, Entitätsattributen oder `unique_id`s. In Diagnostics werden sie redigiert, ebenso
  Titel, `location_entity` sowie `location_latitude`/`location_longitude`.
- **Webhook-Inhalt:** Gespeichert wird nur seine Form (Schlüssel, Typen, Längen), keine
  Werte.
- **Recorder:** Er speichert nur Zeitpunkte und Zustände. Spätere Detail-Entitäten nutzen
  `_unrecorded_attributes`. Einsatzinhalte gehören nicht in Event-Attribute, weil
  `RestoreEntity` sie in `core.restore_state` ablegt.
- **Exceptions von aiohttp** enthalten die URL. Deshalb werden nur Typname und Statuscode
  geloggt, und es gilt `raise ... from None`.

## Erweiterungspunkt Einsatzdetails

- **Payload:** Falls der Webhook Inhalte liefert (Annahme A2), bekommt der `AlarmManager`
  einen Parser. `AlarmEvent` erhält dann das Feld `details`. Aussichtsreichster Weg:
  Platzhalter in den frei definierbaren Query-Parametern oder Headern des Generischen
  Webhooks (A13). Damit ließen sich auch Testalarme unterscheiden.
- **Abrufquelle:** Eine Hersteller-API oder Ähnliches wird als `DetailsSource`
  angeschlossen. Sie wird durch den Alarm angestoßen; `iot_class` bleibt `cloud_push`.
- **iCal-Feed:** Er wird nur für die eigene Zusage gelesen (ADR 0004). Stichwort und Ort daraus werden
  bewusst nicht verwendet. Als Kalender in Home Assistant nennt die Doku „Remote Calendar“.

## HA-Fallstricke (geprüft 2026-10-17, HA 2026.3.0 und dev)

- **Automationen auf die Event-Entität brauchen Filter.** Bei Reload oder Neustart wechselt
  die Event-Entität zu `unavailable` und stellt danach den alten Zeitstempel wieder her.
  Ein `state`-Trigger ohne Filter löst dann aus, als gäbe es einen Alarm. Richtig ist
  `not_from: unavailable` und `not_to: [unavailable, unknown]`. **`unknown` darf nicht in
  `not_from` stehen:** Vor dem ersten Alarm steht die Entität auf `unknown`, der Filter
  verlöre sonst genau diesen Alarm. Tests in `tests/test_entities.py` belegen das.
- **Ein `state`-Trigger feuert auch ohne neuen Zustand.** Wird die Entität deaktiviert oder
  umbenannt, ist `to_state` leer, und `not_to` lässt das durch. Beim Aktivieren fehlt
  `from_state`. Die Blueprints und die README-Beispiele verlangen deshalb in einer Bedingung
  beide Zustände. Variablen werden vor den Bedingungen gerendert und dürfen ohne neuen
  Zustand nicht auf `to_state.attributes` zugreifen.
- **Auslöser-Schnittstelle: zwei Stände.** `trigger.py` muss mit beiden laufen, deshalb testet
  die CI `tests/test_trigger.py` zusätzlich gegen HA 2026.3.1 (Job `pytest-min`, Versionen
  direkt im Workflow). Die Klasse erbt nur von `Trigger`, nicht von den Entity-Basisklassen,
  und importiert nur aus `homeassistant.helpers.trigger` und `homeassistant.helpers.target`.

  | Punkt | 2026.3 | 2026.10 und neuer |
  |---|---|---|
  | `async_attach_runner` | `(run_action)` | `(run_action, did_not_trigger)`; ohne den zweiten Parameter wird der Auslöser nie angehängt |
  | `async_track_target_selector_state_change_event` | `def`, liefert den Abmelde-Callback | `async def`, muss erwartet werden (`inspect.isawaitable`) |
  | `helpers/trigger` | Modul | Paket |

- **Geräteseite sortiert nach Anzeigename.** Die Entitäten eines Geräts erscheinen
  alphabetisch nach `entry.name ?? original_name` (Systemsprache, `Intl.Collator`). Die
  Reihenfolge im Code, die Registrierung und die Entity-ID wirken nicht; ohne Umbenennung
  gibt es keine Stellschraube.
- **`configuration_url` muss explizit `None` sein, um einen gespeicherten Link zu löschen.**
  Lässt man das Feld in `DeviceInfo` weg, behält `async_get_or_create` den Wert bestehender
  Geräte (`UNDEFINED` wird nicht übernommen); ein ausdrückliches `None` löscht ihn.
- **Reload löscht den laufenden Alarm.** Der `AlarmManager` startet bei jedem Setup leer.
  Jede Options-Änderung und jedes Reconfigure mit Änderung lädt den Eintrag neu (`OptionsFlowWithReload`), damit
  springen „Einsatz aktiv“ und „Probealarm aktiv“ auf aus und das Dedup-Fenster ist offen.
  Das ist bewusst so (flüchtiger Zustand) und gehört in die Nutzerdoku. Die Zähler der
  Probealarm-Termine bleiben erhalten.
- **Fremde Event-Entität als Alarmquelle (ntfy, ADR 0003, 3.).** Die ntfy-Entität springt
  bei Neustart, Reload und jedem Verbindungsabbruch auf `unavailable` und stellt dann den
  alten Zeitstempel wieder her. `not_from: [unavailable, unknown]` reicht nicht: Er
  verliert den ersten Alarm nach dem Anlegen des Abos (`unknown` -> Zeitstempel) und
  Alarme in den bis zu 10 s nach einem Neuaufbau (die Entität geht dann direkt von
  `unavailable` auf den **neuen** Wert). Die Regel in `ntfy_source.py`: ignorieren, wenn
  kein Zeitstempel; `old_state` fehlt oder hat `restored: true` -> nur merken; gleich dem
  zuletzt gesehenen -> ignorieren; älter als 60 s -> merken, ignorieren; sonst Alarm.
- **Platzhalter-State `restored: true`:** Für Entitäten, die noch nicht geladen sind (beim
  Start) und beim Entladen einer Integration schreibt HA einen State `unavailable` mit
  Attribut `restored: true` (`RegistryEntry.write_unavailable_state`). Der Wert danach ist
  der Restore, kein Alarm.
- **Registry-Ereignisse der ntfy-Entität:** `update` liefert in `changes` die alten Werte,
  bei Umbenennung zusätzlich `old_entity_id`. Die ntfy-Entität ändert ihre `capabilities`
  (`event_types`) mit jeder Meldung; nur `entity_id` und `disabled_by` lösen einen Reload
  aus.
- **hassfest verbietet URLs in Übersetzungen**, auch bei Custom-Integrationen. Links
  (My-Home-Assistant) kommen deshalb als `description_placeholders`.
- **`async_show_menu` hat keine Vorauswahl.** Die Reihenfolge der Optionen ist die
  Anzeigereihenfolge; die Empfehlung steht im Optionstext („Ja (empfohlen)“). Menüoptionen
  sind Step-IDs; eine Step-ID kann mehrere Varianten haben (`alarm_source` und
  `alarm_source_cloud`), ohne eigene Handler.
- **HA 2026.10 lehnt selbst** Einträge mit höherer Hauptversion ab, bevor
  `async_migrate_entry` aufgerufen wird; eine höhere Minor-Version wird geladen.
- **Dedup und Uhrzeit:** Eine negative Zeitdifferenz (Uhr springt zurück, z. B. durch
  NTP) gilt als neuer Alarm. Der Rücksetz-Timer läuft über die monotone Loop-Uhr.

- **Validierung: voluptuous und probatio.** Seit HA 2026.9 ist `probatio` die Validierungsbibliothek, `voluptuous` wird nicht mehr installiert. `homeassistant/__init__.py` setzt beim Start per `probatio.compat.install_as_voluptuous()` einen Alias in `sys.modules`. Deshalb funktioniert `import voluptuous as vol` für Custom-Integrationen weiter, offiziell unterstützt und ohne Abkündigung (contributors.home-assistant.io/blog/2026/09/30/probatio-validation-engine/). Vor 2026.9 ist es das echte voluptuous. Wir nutzen einheitlich `import voluptuous as vol`. Optionsschlüssel von Selektoren (Übersetzung) müssen `[a-z0-9-_]` sein, deshalb heißen die Verkehrsmittel intern `car`, `feet` und `bicycle`.
- **Python-Version:** Laut `requires_python` auf PyPI verlangt HA 2026.1/2026.2
  Python ≥ 3.13.2 und HA ab 2026.3.0 Python ≥ 3.14.2. Unsere Mindestversion
  (`hacs.json`: 2026.3.0) passt deshalb zu ruff `target-version = "py314"`. Syntax ab
  3.14, etwa `except A, B:` ohne Klammern, ist erlaubt. Wird die HA-Mindestversion je
  unter 2026.3 gesenkt, muss das ruff-Ziel mit.

- Cloudhook-Aufrufe kommen als `MockRequest`. Es gibt **kein `request.read()`**; stattdessen
  `request.text()` verwenden.
- `webhook.async_register`:
  - Standardmethoden sind nur POST und PUT; GET muss ausdrücklich erlaubt werden.
  - Ist HEAD nicht freigegeben, antwortet HA trotzdem mit 200.
  - Eine nicht erlaubte Methode protokolliert HA als WARNING, und zwar mit der Webhook-ID.
- Cloudhook: `cloud/client.py` (`async_webhook_message`) reicht Header, Methode, Query und
  Body der Cloud-Nachricht ungefiltert in den `MockRequest` (`remote=None`). Ob der
  Nabu-Casa-Server eigene Header vorher durchlässt, ist nicht einsehbar (A12).
- `webhook.async_generate_url` ignoriert die Cloud (`allow_cloud=False`). Den Cloudhook
  erzeugt `cloud.async_get_or_create_cloudhook`. `get_url` wirft `NoURLAvailableError`.
- **Falle beim Trennen der Cloud:** Das Signal von `cloud.async_listen_connection_change` kommt,
  bevor die Bibliothek ihren Zustand ändert. `cloud.async_is_connected` liefert dann noch `True`;
  es zählt der übergebene Wert. `async_listen_cloudhook_change` meldet nur Änderungen, nie den
  Anfangsstand. Aufrufe an unbekannte Cloud-Adressen beantwortet HA mit 200 und verwirft sie.
- `cloud` nur lazy importieren und vorher `"cloud" in hass.config.components` prüfen.
- `service.async_get_config_entry` verlangt in 2026.3 eine `entry_id`; einen Fallback auf
  einen einzelnen Eintrag gibt es dort noch nicht.
- `EventEntity._trigger_event` schreibt den State nicht selbst. Danach muss
  `async_write_ha_state()` folgen.

## HACS-Rahmen (Stand 2026-10-16)

Details: `docs/recherche/261016-hacs-anforderungen.md`.

- HACS funktioniert nur mit **öffentlichen** Repos.
- HACS ermittelt die Version aus dem Tag des neuesten **GitHub-Releases**. Der Tag muss zu
  `manifest.version` passen.
- Die CI prüft mit `validate.yml` (hassfest, HACS-Action ohne `ignore`) und `tests.yml`
  (ruff, pytest).

## FF-Agent-Schnittstellen (Kenntnisstand 2026-10-17)

Details und Quellen: `docs/recherche/261016-ffagent-schnittstellen.md` und
`docs/recherche/261016-ffagent-webhook-zusage.md`.

- **WebAPI v1.6 (2019) ist nur eingehend** (extern → FF Agent) und braucht Admin-Rechte,
  HMAC und ein Client-Zertifikat. Für diese Integration ist sie tabu.
- **Persönliche Webhooks** (Dialog „Webhook hinzufügen“, Screenshots 2026-10-17, gesichert):
  - In der Web-UI unter „Automatisierung“ kann jede Person bis zu 3 davon anlegen.
  - Type „Alarm“ (einzige Auswahl). Die Checkboxen „auch für Testalarme“, „auch für
    Infoalarme“ und „auch für stille Einsätze“ sind einzeln wählbar. Ein Zeitplan ist
    optional.
  - Webhooktypen: Generischer Webhook, IFTTT Maker, Homee, Shelly. Für HA zählt
    „Generischer Webhook“.
  - Generischer Webhook: Methode GET oder POST, URL mit `https://`, Query-Parameter frei,
    optionale Basis-Authentifizierung, freie Header. Timeout je 5 s für Verbindung und
    Verarbeitung.
  - Offen: Body bei POST, Platzhalter mit Einsatzdaten, Retry. Ohne eigene Einträge
    spricht alles (auch die Homey-App) für einen Aufruf ohne Nutzdaten.
- **Persönliche Rückmelde-URLs:** `.../app2/missionreplies/<UUID>/accept?transport=CAR&lat=&lng=`
  und `.../reject`. Die UUID wirkt als Geheimnis. `transport` ist optional: `CAR`
  (Standard), `FEET` oder `BICYCLE`. Die URLs gelten je Person für den jeweils aktiven
  Einsatz, und nur, wenn die Person dafür alarmiert wurde. Fundort in der Web-UI:
  *Personen → eigener Name → Bereich „Übung/Einsatz“ → „Weblinks für Einsatzmeldung“*
  (nicht unter „Automatisierung“).
- **Einsatzdetails:** Es gibt keine dokumentierte Nutzer-API. Der persönliche iCal-Feed enthält mit dem
  Filter „nur meine Einsätze anzeigen (Teilnehmer)“ nur eigene Einsätze, ohne Status
  (`docs/recherche/261230-ical-feed.md`).
- **Offene Annahmen:** A2 bis A13 in ADR 0002, außer A8 und A9 (zusammen mit A1 geklärt). Die Ergebnisse des
  ersten echten Tests werden hier nachgetragen.
