# ADR 0004: Eigene Zusage über den persönlichen iCal-Kalender erkennen

- **Status:** angenommen (Nutzer, 2026-12-30, samt Speicherung der Alarmzeiten der letzten
  14 Tage; vorgeschlagen vom Architekten am selben Tag). Ändert ADR 0002, Abschnitt 7
  („iCal-Feed: Ein eigener Abruf wird nicht gebaut“) und die zugehörige Alternative.
  Geändert am 2026-12-30 (Nutzer): Die Einrichtung fragt nur die Adresse der „Integrierten
  Authentifizierung“ ab, keine getrennten Zugangsdaten (Abschnitte 1 und 7).
  Geändert am 2026-12-30 (Nutzer): Namen der Sensoren (Abschnitt 3), „zugesagt“ statt „beteiligt“;
  zusätzlicher Abruf nach einer Rückmeldung über Home Assistant (Abschnitt 2).
  Geändert am 2026-12-30 (Nutzer): Zeitstempel statt An/Aus, siehe „Nachtrag: Zeitpunkt der letzten
  Zusage“. Er ersetzt den ersten Punkt von Abschnitt 3; an der Zuordnung in Abschnitt 4 hängt der Sensor
  nicht mehr.
- **Datum:** 2026-12-30
- **TODO:** `261230-ical-zusagestatus`
- **Umsetzungsplan:** `docs/plaene/261230-ical-zusagestatus.md`
- **Grundlage:** `docs/recherche/261230-ical-feed.md` (echter Abruf)

Kennzeichnung: gesichert [G], abgeleitet [A], unbekannt [U].

## Kontext

Die Integration kennt nur Rückmeldungen, die über Home Assistant gesendet werden. Wer in der
FF-Agent-App zusagt, bleibt unsichtbar. Eine lesende Schnittstelle für den Rückmeldestatus ist
nicht bekannt. Der persönliche iCal-Kalender enthält mit dem Filter „nur meine Einsätze anzeigen
(Teilnehmer)“ nur Einsätze, an denen die Person beteiligt ist [G].

Vorgaben des Nutzers: Die Integration ruft den Kalender selbst ab. Zusagen ist möglich, solange der
Einsatz offen ist; deshalb wird kurz nach dem Alarm, eine Zeit nach dem Einsatz und zyklisch
abgefragt. Das Ganze ist optional.

Was der Feed hergibt:

- Ein Einsatz hat das Kürzel `E` vor dem Doppelpunkt in `SUMMARY`; `DTSTART` ist die Einsatzzeit
  in UTC [G].
- Es gibt kein Feld für den Status [G]. **Anwesenheit im gefilterten Feed ist das einzige Signal.**
  Fehlen heißt „nicht beteiligt oder noch nicht eingetragen“, nie „abgesagt“.
- Ohne den Filter stehen auch fremde Einsätze darin [G]. Dem Feed sieht man das nicht an.
- Offen ist, ob die Zusage in der App (**Fall A**) oder erst die nachträglich erfasste Teilnahme
  (**Fall B**) den Einsatz in den Feed bringt [U].

## Entscheidung

### 1. Eigener Abruf mit `DataUpdateCoordinator`

- Je Eintrag ein optionaler Coordinator. Ohne Kalender entsteht keiner, und nichts ändert sich.
- Der Nutzer fügt die Adresse der „Integrierten Authentifizierung“ ein (`?user=..&pw=..`). Die
  Integration zerlegt sie, speichert die Adresse ohne Query und ruft mit Basis-Authentifizierung ab,
  damit keine Zugangsdaten in der abgerufenen Adresse stehen. Weiterleitungen werden nicht verfolgt,
  damit die Zugangsdaten den geprüften Host nie verlassen.
- **Der Kalender darf den Alarm nie stören.** Der erste Abruf läuft nach dem Setup im Hintergrund.
  Kein Fehler des Kalenders lässt das Setup scheitern oder verzögert einen Alarm.
- `iot_class` bleibt `cloud_push`: Der Hauptweg ist Push, der Kalender eine optionale Ergänzung.

### 2. Abrufplan

Maßgeblich ist das Alter des letzten echten Alarms:

| Phase | Abruf | Grund |
|---|---|---|
| nach dem Alarm | einmal nach 2 Minuten (plus 0 bis 30 s Zufall) | erste Zusagen sind da; der Zufall verteilt die Last einer ganzen Einheit |
| bis 15 Minuten | alle 5 Minuten | die meisten Zusagen fallen hier an |
| bis 4 Stunden | alle 15 Minuten | Einsatz ist vermutlich noch offen, späte Zusage oder Absage |
| bis 24 Stunden | stündlich | Abschluss und Nacherfassung (Fall B) |
| sonst | alle 6 Stunden | späte Nacherfassung, geänderte Zugangsdaten |

Zusätzlich folgt ein Abruf 30 Sekunden nach jeder erfolgreichen Rückmeldung über Home Assistant, damit der
Sensor sie zeitnah zeigt.

Das sind rund 40 Abrufe am ersten Tag nach einem Alarm und sonst vier täglich. Home Assistant
erfährt nicht, wann ein Einsatz endet; der Plan rechnet deshalb ab dem Alarm. Eine Antwort mit 429
oder 503 und `Retry-After` hat Vorrang. Die Zeiten sind Konstanten, keine Optionen. Wer öfter
abrufen will, nutzt `homeassistant.update_entity`.

### 3. Entität

- Neu ist genau ein Binary-Sensor `last_mission_accepted`, „Letzte Zusage via App und Home Assistant“. Er
  gilt unabhängig davon, auf welchem Weg zugesagt wurde. Er bezieht sich
  auf den letzten echten Alarm: an = steht im Kalender, aus = steht (noch) nicht darin, unbekannt =
  noch kein erfolgreicher Abruf seit diesem Alarm. Schlägt der Abruf fehl, ist er nicht verfügbar.
- „Letzte Rückmeldung“ bleibt das Ergebnis der Rückmeldung über Home Assistant und heißt zur
  Unterscheidung „Letzte Rückmeldung via Home Assistant“; `unique_id` und bestehende Entity-IDs bleiben.
- Die Namen hat der Nutzer festgelegt. „Zugesagt“ setzt Fall A voraus. In Fall B zeigt der Sensor erst die
  nacherfasste Teilnahme; die README weist darauf hin, dass der Kalendereintrag maßgeblich ist.
- Ohne Kalender ist er angelegt und deaktiviert (Grundsatz in `docs/architektur.md`).
- Kein Event und kein Kalender in Home Assistant: Der Zustandswechsel reicht als Auslöser, und eine
  Kalender-Entität brächte Stichwort und Ort in den Recorder.

### 4. Zuordnung von Termin und Alarm

- Mit eingerichtetem Kalender merkt sich der `EntryStore` die echten Alarme der letzten 14 Tage
  (mindestens den letzten): Empfangszeit und Stand der Zusage. Das übersteht einen Neustart.
- Ein Termin passt, wenn `DTSTART` höchstens 30 Minuten vor und 5 Minuten nach dem Alarmeingang
  liegt. Zugeordnet wird eins zu eins, die bestehende Zuordnung zuerst, dann ein über Home Assistant
  zugesagter Alarm, dann der kleinste Abstand.
- **Termine ohne passenden Alarm werden ignoriert.** Damit zählt die Historie im Feed nie.
- „Zugesagt“ wird erst nach **zwei** aufeinanderfolgenden erfolgreichen Abrufen ohne den Termin
  zurückgenommen. Fehlgeschlagene oder unvollständige Abrufe zählen nicht.

### 5. Zusagezähler: erst nach dem Nachweis von Fall A

Die Zähler „Zugesagte Einsätze“ werden in einem **eigenen PR** angebunden, und nur, wenn der Test
Fall A bestätigt. In Fall B wäre „zugesagt“ falsch; dann bleiben die Zähler, wie sie sind, und
eigene Zähler „Teilnahmen“ sind eine neue Entscheidung. Regeln für Fall A:

| Ereignis | Wirkung auf den Alarm |
|---|---|
| Zusage über Home Assistant | zugesagt |
| Termin erscheint im Feed | zugesagt; war er es schon, ändert sich nichts |
| Termin fehlt, war nie da | nichts; eine Zusage über Home Assistant bleibt |
| Termin war da und fehlt zweimal | nicht mehr zugesagt, auch wenn die Zusage über Home Assistant kam |
| Absage über Home Assistant | nicht zugesagt; der Termin zählt erst wieder, wenn er einmal gefehlt hat |

Jeder Alarm hat genau ein Merkmal „zugesagt“, deshalb zählt nichts doppelt. Gebucht wird in den Tag,
den Monat und das Jahr des Alarms.

### 6. Fehlender Filter

Er lässt sich nicht direkt erkennen. Drei Sicherungen:

1. Die Einrichtung erklärt die Haken und zeigt nach einem Probeabruf Anzahl und Datum des letzten
   Einsatzes: „Hast du allen zugesagt?“ Erst danach wird gespeichert.
2. **Wächter im Betrieb:** Tauchen zwischen zwei Abrufen mindestens drei zusätzliche Einsätze auf, die
   schon vorher älter als 14 Tage waren, wurde vermutlich der Filter entfernt. Die Auswertung
   pausiert, der Sensor wird unbekannt, und ein Repair-Issue nennt den Haken. Es verschwindet, wenn
   die Zahl wieder passt oder der Nutzer den Kalender neu bestätigt.
3. Verschwinden alle Einsätze auf einmal (vorher mindestens zwei), wird nichts zurückgenommen.
   Der Vergleichswert des Wächters bleibt dann stehen, sonst gäbe die Rückkehr der Einsätze einen
   Fehlalarm.

**„nur anstehende/aktive Einsätze anzeigen“ bleibt aus.** Mit diesem Haken verschwände ein Einsatz beim
Abschluss, was wie eine Absage aussähe. Außerdem ginge eine spätere Nacherfassung verloren, und den
Sicherungen 1 und 2 fehlte die Historie.

### 7. Einrichtung, Speicherort, Reauth

- Neuer Punkt „Einsatzkalender“ im Menü der Optionen, neben den Probealarmen. Die Ersteinrichtung
  bleibt unverändert kurz.
- `calendar_url`, `calendar_username` und `calendar_password` liegen in `entry.data`, weil es
  Zugangsdaten sind. Fehlen sie, gibt es keinen Kalender; eine Migration entfällt.
- Einziges Feld ist die Adresse der „Integrierten Authentifizierung“: ein Einfügen statt drei. Eine
  Adresse ohne `user` und `pw` ist ein Eingabefehler. Weil sie das Kennwort enthält, ist das Feld
  verdeckt und nach jedem Fehler leer; die Meldungen bitten um erneutes Einfügen. Die Adresse ohne
  Zugangsdaten vorzuschlagen, führte nur zum nächsten Fehler.
- 401, 403 und 404 starten den Reauth-Dialog von Home Assistant, und der Abruf ruht bis dahin. Er
  fragt dieselbe Adresse ab; beim Neuerzeugen kann sich auch die Kennung ändern [A].
  Alarm und Rückmeldung laufen weiter.
- Andere Fehler (Zeitüberschreitung, 5xx, kein Kalender) lassen den Eintrag geladen.

### 8. Eigener kleiner Parser, keine Abhängigkeit

Gebraucht werden nur die Termingrenzen, `DTSTART` und das Kürzel. Das sind etwa 60 Zeilen: Zeilen
entfalten, Eigenschaftsname, UTC-Zeit. Die Bibliothek `ical` läse alle Texte in Objekte ein, bräuchte
eine Version passend zur Core-Integration Remote Calendar (dort fest auf eine Version gesetzt) und
brächte Funktionen mit, die hier niemand nutzt. Unbekannte Zeitformate werden übergangen und in der
Diagnose gezählt.

### 9. Datenschutz

- Der Parser gibt nur Startzeiten heraus. `SUMMARY` wird ausschließlich bis zum ersten Doppelpunkt
  gelesen, `DESCRIPTION`, `LOCATION` und `UID` gar nicht. Der Rohtext lebt nur während des Parsens.
- Log und Fehlermeldungen nennen nur Statuscode oder Fehlertyp, nie Adresse oder Inhalt.
- Die drei gespeicherten Zugangswerte werden in der Diagnose redigiert. Die Diagnose nennt Zahlen, Abstände in
  Minuten und den Fehlertyp, aber keine Einsatzzeiten aus dem Kalender.
- Neu gespeichert werden Uhrzeiten der letzten Alarme, bisher nur Tage. Das geschieht nur mit
  Kalender; „Kalender entfernen“ löscht sie.
- Abgerufen wird nur lesend. Von Home Assistant wird nie ein Alarm ausgelöst.

### Qualitätsziel

Weiter Bronze mit ausgewählten Regeln aus Silber und Gold. `appropriate-polling`,
`entity-unavailable` und `log-when-unavailable` werden von `exempt` zu `done`,
`reauthentication-flow` ist für den Kalender erfüllt.

### Nachtrag: Zeitpunkt der letzten Zusage (2026-12-30)

Der Nutzer will sehen, wann er zuletzt zugesagt hat, unabhängig davon, ob Home Assistant den Alarm
empfangen hat. Statt des Binary-Sensors `last_mission_accepted` (nur in 1.2.0) gibt es den Sensor
`last_acceptance` (`timestamp`). Das Setup entfernt den alten Registry-Eintrag.

- **Wert:** der spätere Zeitpunkt aus (a) `DTSTART` des jüngsten Einsatzes im Kalender und (b) dem Senden
  der letzten Zusage über Home Assistant. (a) ist der Einsatzbeginn; wann zugesagt wurde, steht nicht im
  Feed.
- **Zukunft:** Ob der Feed künftige Einsätze enthalten kann, ist offen [U]. Einträge, die mehr als 5 Minuten
  nach dem Beginn des Abrufs liegen, zählen nicht; die 5 Minuten decken Uhrabweichungen ab.
- **Zusage über Home Assistant:** nur mit bestätigtem Erfolg (kein Fehler, kein „kein passender Einsatz“,
  keine Simulation). Während eines geplanten Probealarms ohne aktiven Einsatz zählt sie nicht, wie bei den
  Zählern. Ohne aktiven Alarm zählt sie: FF Agent hat sie angenommen, also war ein Einsatz offen.
- **Rücknahme:** Alles seit dem letzten Alarm gehört zu diesem Alarm; eine Absage löscht die Zusage dazu,
  auch nach einem Neustart. Die vorletzte Zusage bleibt gespeichert und gilt dann wieder. Verschwindet der
  zugeordnete Einsatz nach Abschnitt 4 aus dem Kalender (zwei Abrufe), entfällt die Zusage ebenfalls
  (Abschnitt 5, „Termin war da und fehlt zweimal“). Steht der Einsatz nach einer Absage weiter im
  Kalender, gilt der Kalender.
- **Kalender nicht nutzbar** (Abruf fehlgeschlagen oder Verdacht auf fehlenden Filter): Es zählt nur noch
  eine Zusage über Home Assistant, die später ist als der letzte vertrauenswürdige Kalenderstand. Sie ist
  sicher, unabhängig vom Kalender. Sonst ist der Sensor nicht verfügbar bzw. unbekannt.
- **Speicher:** `last_mission` und höchstens zwei `acceptances` unter `calendar`. So stimmt der Wert schon
  vor dem ersten Abruf nach einem Neustart.
- **Ohne Kalender** bleibt der Sensor deaktiviert, und es wird nichts gespeichert: Er verspricht auch
  Zusagen aus der App, und Zeitpunkte ohne Anlass zu speichern, widerspräche Abschnitt 9.
- **Die Zuordnung zu Alarmen bleibt** für die Diagnose (K1 bis K4), die Rücknahme und die Zusagezähler
  (Abschnitt 5).
- **Grenzen:** Ein zweiter Alarm zum selben Einsatz gilt als neuer; eine Absage danach löscht die Zusage zum
  ersten nicht. Hat Home Assistant einen Alarm verpasst, kann eine Absage dazu die Zusage zum Alarm davor
  löschen; dann bleibt dessen Kalendereintrag.

## Alternativen

| Alternative | Warum verworfen |
|---|---|
| Core-Integration Remote Calendar als Quelle | Vorgabe des Nutzers; Abruf nur alle 24 Stunden; Stichwort und Ort im Recorder |
| Sensor mit „zugesagt / abgesagt / offen“ | Eine Absage ist im Feed nicht erkennbar, der Wert wäre geraten |
| Feed sofort in den Zusagezähler übernehmen | Bedeutung von „Teilnehmer“ ungeklärt; falsche Zahlen landen dauerhaft in der Statistik |
| Historie im Feed nachzählen | Ergäbe mehr Zusagen als Alarme und einen Sprung in der Statistik |
| Zugangsdaten in der Ersteinrichtung abfragen | Verlängert den Ablauf für alle wegen einer optionalen Funktion |
| Getrennte Felder für Benutzername und Kennwort | Dreimal kopieren statt einmal, und zwei Wege zum selben Ergebnis müssten erklärt werden |
| Festes Intervall | Kurz: viele nutzlose Abrufe. Lang: Zusagen erscheinen zu spät |
| Intervall als Option | Ohne bekannte Grenzen von FF Agent lädt sie zu Überlast ein |
| `iot_class: cloud_polling` | Beschriebe die Nebenfunktion statt des Alarmwegs |

## Konsequenzen

- Zusagen aus der App werden in Fall A nach etwa 2 bis 15 Minuten sichtbar, dazu kommt die
  Verzögerung im Feed [U]. In Fall B erscheint die Teilnahme erst nach der Erfassung.
- FF Agent bekommt erstmals regelmäßige Abrufe von der Integration.
- Einsätze, die Home Assistant nicht als echten Alarm gesehen hat (Ausfall, Zeitfenster eines
  Probealarms), bekommen in der Zuordnung keine Zusage. Der Sensor zeigt sie trotzdem (Nachtrag).
- Löst derselbe Einsatz einen zweiten Alarm aus (Nachalarmierung), kann der Termin beim ersten Alarm
  bleiben. Der Sensor ist davon nicht betroffen.
- Der Haken in FF Agent gilt je Person für alle ihre Kalender-Abos.

## Annahmen

| Nr. | Annahme | Wenn falsch |
|---|---|---|
| K1 | „Teilnehmer“ entsteht durch die Zusage (Fall A) [U] | Zähler nicht anbinden (5.), Name und Texte des Sensors prüfen |
| K2 | Der Feed ist nach wenigen Minuten aktuell [U] | Abrufplan anpassen |
| K3 | Nach einer Absage verschwindet der Termin [U] | Rücknahme nur über Home Assistant; dokumentieren |
| K4 | `DTSTART` liegt höchstens 30 Minuten vor und 5 Minuten nach dem Alarmeingang [A] | Fenster anpassen; die Diagnose zeigt den Abstand |
| K5 | Einsätze bleiben nach dem Abschluss und mindestens 14 Tage im Feed [A, ältere waren vorhanden] | Rücknahme zeitlich begrenzen |
| K6 | Abrufe in diesem Takt werden nicht gesperrt [U] | Intervalle verlängern |
| K7 | Ungültige Zugangsdaten ergeben 401 oder 403, eine alte Kennung 404 [U] | Zuordnung in 7. anpassen |
| K8 | Ob Testalarme im Feed stehen, ist offen [U] | Stehen sie mit dem Kürzel `E` darin, zeigt der Sensor auch sie |
| K9 | `DTEND` ist bei offenen Einsätzen nicht aussagekräftig [U] | Wird nicht genutzt; könnte sonst den Abrufplan verkürzen |
| K10 | Die Adresse der „Integrierten Authentifizierung“ hat immer die Form `?user=..&pw=..`. Ob FF Agent die Werte prozentkodiert, ist offen [U]; beides wird gelesen: Kennwort ist alles nach dem ersten `&pw=`, auch `&`, `#` und `+`, einmal prozentdekodiert | Andere Form: Eingabefehler. Falsch gelesen und mit 401 abgelehnt werden nur ein als `+` kodiertes Leerzeichen, ein unkodiertes `%` vor zwei Hex-Zeichen und ein unkodiertes `&pw=` im Benutzernamen; dann Zugangsdaten neu erzeugen |
