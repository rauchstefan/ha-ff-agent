# Persönlicher iCal-Feed: erster echter Abruf

TODO-ID: `261230-ical-zusagestatus` · 2026-12-30 · Abruf durch den Nutzer mit
`scripts/ical_probe.ps1` (anonymisierte Ausgabe, keine Zugangs- oder Einsatzdaten).

## Gesichert

- `https://api.ff-agent.com/app2/ical/<Kennung>`: Basis-Authentifizierung und integrierte
  Authentifizierung (`?user=..&pw=..`) liefern beide HTTP 200, `text/calendar`, mit
  identischem Inhalt. Die Integration soll die Basis-Authentifizierung nutzen, damit keine
  Zugangsdaten in der URL stehen.
- 187 Termine. Die Art steht als Kürzel vor dem Doppelpunkt in `SUMMARY`:
  `E` (8), `Ü` (156), `S` (22), `N` (1). Vermutete Bedeutung: Einsatz, Übung, Schicht, News.
- Einsatz-Termine haben nur `UID`, `DTSTAMP`, `DTSTART`, `DTEND`, `SUMMARY`, `PRIORITY`.
  **Kein** `STATUS`, `ATTENDEE` oder `PARTSTAT`: Eine Zusage kann sich nur darin zeigen,
  ob der Einsatz im Feed steht.
- `DTSTAMP` ist der Abrufzeitpunkt, taugt also nicht zur Änderungserkennung.
- `SUMMARY` eines Einsatzes enthält offenbar Stichwort und Ort. Nicht speichern, nicht
  loggen, nicht als Attribut führen (ADR 0002, Abschnitt 8).

- Abgleich mit der Angabe des Nutzers zu seinem letzten Einsatz: `DTSTART` des jüngsten
  `E`-Termins stimmt damit überein. `DTSTART` ist also die Einsatzzeit, in UTC.

## Offen

- Beim Abruf war „nur meine Einsätze anzeigen (Teilnehmer)“ aktiv (Angabe des Nutzers).
- **Filter belegt:** Vergleichslauf ohne Haken: 84 statt 8 Einsätze; Übungen, Schichten und
  News unverändert. Der jüngste Einsatz ohne Haken fehlt in der gefilterten Liste.
- Unklar bleibt, was „Teilnehmer“ speist: die Zusage in der App oder die nachträglich
  erfasste Teilnahme.
- Erscheint ein Einsatz nach Zusage in der App, und nach wie vielen Minuten?
- Bleibt er nach Absage oder ohne Rückmeldung draußen?
- Stehen Testalarme im Feed?
- Wie genau deckt sich `DTSTART` mit dem Alarmeingang in HA?
