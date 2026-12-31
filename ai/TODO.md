# KI-ToDo-Liste

Gemeinsame Aufgabenliste aller Sessions. Gepflegt vom Projektleiter. Regeln im Detail:
`CLAUDE.md`, Abschnitt „Session-Protokoll“.

## Regeln in Kürze

- **Eintragen:** Neuer Eintrag unter „Offen“, nach Priorität einsortiert, sofort
  committen und pushen.
- **Übernehmen:** Status `in Arbeit (<session>, <datum>)` setzen, committen und pushen,
  **bevor** die Arbeit beginnt. Konflikt auf genau diesem Status beim Rebase = andere
  Session war schneller.
- **Verwaiste Ansprüche:** länger als 24 h `in Arbeit` ohne Fortschritt im Journal oder
  in Commits → darf übernommen werden, mit Vermerk.
- **Abschließen:** nach „Erledigt“ verschieben (oben einfügen), Status
  `erledigt (<datum>, <commit/PR>)`.
- **ID:** `JJMMTT-<kurzes-thema>`, Datum = Tag des Eintrags.
- **Session-Bezeichnung:** `lokal-<datum>-<thema>` bzw. Branch-Name der Cloud-Session.

## Vorlage

```markdown
### JJMMTT-thema – Titel
- **Status:** offen | in Arbeit (<session>, <datum>) | erledigt (<datum>, <commit/PR>)
- **Priorität:** hoch | mittel | niedrig
- **Rolle(n):** researcher, architekt, ...
- **Beschreibung:** was und warum
- **Definition of Done:** prüfbare Kriterien
- **Verweise:** Issue, Plan, Recherche
```

## Offen

Funktionspaket vom 2026-12-26 (Nutzer: alle sieben Punkte, **ein eigener PR je Feature**).
Reihenfolge wie unten. Die Features teilen sich `const.py`, Übersetzungen, README und
CHANGELOG, deshalb nacheinander umsetzen. Jeder PR durchläuft tester und reviewer. Ein
Release ist nicht Teil des Pakets (eigene Freigabe).

### 261230-ical-zusagestatus – Zusagestatus über den persönlichen Kalender
- **Status:** in Arbeit; PR 1 #44, #46, #47, #48, #49, PR 2 #50 gemergt (2026-12-30). Offen: PR 3 (Zusagezähler), erst nach bestätigtem K1/K3 an einem echten Alarm (docs/testliste-naechstes-release.md).
- **Priorität:** mittel
- **Rolle(n):** architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** Wunsch des Nutzers: Die Integration ruft den persönlichen iCal-Kalender selbst ab und erkennt so auch Zusagen aus der App. In FF Agent muss „nur meine Einsätze anzeigen (Teilnehmer)“ angehakt sein. Vor dem Design `scripts/ical_probe.ps1` gegen den echten Feed laufen lassen (beide Anmeldearten, anonymisierte Ausgabe).
- **Offen zu klären:** Zählt eine Zusage als Teilnahme? Wie schnell erscheint der Einsatz? Welche Felder hat er? Was passiert bei Absage? Berechtigung „Einsatzhistorie ansehen“ nötig (Hinweis in der Oberfläche). Es gibt nur einen persönlichen Kalender je Person, der Haken wirkt auch auf bestehende Abos.
- **Definition of Done:** Testergebnis in docs/recherche/ (ohne Zugangsdaten und Einsatzdaten), ADR und Plan, danach Umsetzung.

### 261230-doku-einrichtung – Ausführlichere Einrichtungsdoku mit Screenshots
- **Status:** offen (Nutzer 2026-12-30)
- **Priorität:** mittel
- **Rolle(n):** architekt, doku, entwickler (Dialoge), reviewer
- **Beschreibung:** Die Dokumentation zur Einrichtung soll deutlich detaillierter werden: geführte Schritt-für-Schritt-Einrichtung mit Screenshots aus Home Assistant und den passenden Gegenstücken aus der FF-Agent-Web-UI (wo was steht, was zu kopieren ist), ggf. auch Bilder in den Einrichtungsdialogen wie beim Kalender.
- **Randbedingungen:** Repo ist öffentlich: Screenshots ohne Zugangsdaten, UUIDs, Namen und Einsatzdaten; kein Hersteller- oder Firmenname. Die Bilder liefert bzw. bestätigt der Nutzer.
- **Definition of Done:** Jeder Einrichtungsschritt (Alarmweg, Rückmelde-URL, Kalender, Probealarme) ist in README de/en bebildert und nachvollziehbar beschrieben.

### 261230-zusage-randfaelle – Randfälle „Letzte Zusage“ (Review zu #55)
- **Status:** offen
- **Priorität:** niedrig
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** (1) Eine einzelne leere, gültige Kalenderantwort setzt `last_mission` auf leer; besser behalten. (2) Bei erneuter HA-Zusage den Fehlzähler `misses` des Alarms auf 0 setzen, sonst kann der nächste Abruf die frische Zusage löschen.
- **Definition of Done:** Beide Fälle mit Tests behoben.

### 261230-multiuser – Mehrere Personen in einem Home Assistant
- **Status:** offen (Nutzer 2026-12-30: erstmal nur notieren, keine Umsetzung)
- **Priorität:** mittel
- **Rolle(n):** architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** Unter dem Dienst „FF Agent“ sollen mehrere FF-Agent-Instanzen (je Person eine) eingerichtet werden können. Stand: Mehrere Config-Einträge sind laut README und Code bereits vorgesehen (kein `single_config_entry`, unique_id je Rückmelde-UUID, Kalender und ntfy-Thema je Eintrag eindeutig), mit zwei Personen in einer echten Instanz aber nicht erprobt. Zuerst prüfen, was fehlt (Einrichtung der zweiten Person, Benennung und Entity-IDs, Blueprints, Dashboard-Beispiele, Actions bei mehreren Einträgen).
- **Definition of Done:** Zweite Instanz in einer echten HA-Instanz eingerichtet und erprobt; gefundene Lücken geschlossen und dokumentiert.

### 261231-push-mitlesen – Alarm aus der Push-Benachrichtigung der FF-Agent-App mitlesen
- **Status:** offen (Idee des Nutzers 2026-12-31: erstmal nur notieren, keine Umsetzung)
- **Priorität:** mittel
- **Rolle(n):** researcher, architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** Auf demselben Handy laufen die FF-Agent-App und die Home Assistant Companion App. Die Companion App kann für das Mitlesen von Benachrichtigungen freigeschaltet werden und liefert dann den Text der FF-Agent-Push an Home Assistant. Er enthält ggf. mehr als „Alarm ja/nein“, etwa Stichwort und Adresse. Die Integration soll das als zusätzlichen Informationsweg nutzen:
  - wählbar **nur** Benachrichtigung (ohne Webhook) oder **redundant** zu Webhook bzw. ntfy; bei Redundanz darf ein Alarm nur einmal ausgelöst und gezählt werden.
  - Da die Daten sensibel sind (u. a. Adresse), nur nach **ausdrücklicher Zustimmung** des Nutzers: Er bestätigt, dass er die Daten haben darf, und übernimmt die Verantwortung für jede weitere Verarbeitung (Anzeige, Ausgabe, Weitergabe). Die Haftung soll dabei auf ihn übergehen, nicht bei der Integration liegen.
  - Alternative: eine **abgespeckte Variante**, die nur nicht-sensible Daten übernimmt. Welche das sind, wird noch mit dem Nutzer festgelegt.
- **Vorab zu klären:**
  - Was steht tatsächlich in der Push (Titel, Text, Felder; Unterschiede bei Alarm, Probealarm, Entwarnung)? Beispiele nur anonymisiert ins Repo (öffentlich).
  - Ob Companion-App und Plattform das hergeben (Annahme, ungeprüft: nur Android, iOS nicht), mit welcher Verzögerung und Zuverlässigkeit (Akkusparen, Nicht-stören, gekürzte oder gesperrt ausgeblendete Texte).
  - Ob ein Zustimmungsdialog die Haftung überhaupt wirksam übertragen kann (rechtlich nicht sicher) und ob die Nutzungsbedingungen von FF Agent bzw. die Vorgaben der eigenen Organisation das Mitlesen erlauben.
  - Speicherung: Die Daten dürfen nicht ungewollt in Recorder-Historie, Logs oder Diagnostics landen.
- **Definition of Done:** Recherche und ADR liegen vor und sind vom Nutzer bestätigt (Datenumfang, Zustimmungstext, Zusammenspiel mit Webhook/ntfy); danach Umsetzung mit Tests und Doku.

### 261226-habluetooth-pin – habluetooth-Pin pflegen
- **Status:** offen
- **Priorität:** niedrig
- **Rolle(n):** entwickler
- **Beschreibung:** Bei jedem Bump von pytest-homeassistant-custom-component den Pin `habluetooth==7.1.2` in requirements_test.txt prüfen oder entfernen. Die ignore-Regel in .github/dependabot.yml ist gesetzt (#28); sie zusammen mit dem Pin entfernen.
- **Definition of Done:** Pin mit dem nächsten Plugin-Bump geprüft.

### 261226-tests-habluetooth – Testlauf auf main rot
- **Status:** erledigt (2026-12-26, rauchstefan/ha-ff-agent#27)
- **Priorität:** hoch
- **Rolle(n):** entwickler, reviewer
- **Beschreibung:** Alle 782 Tests brechen im Setup ab (`habluetooth.util` hat kein `recover_adapter`), seit dem Lauf zu PR #26.
- **Definition of Done:** Workflow Tests auf main grün, Abdeckung mindestens 95 %, keine Tests übersprungen.

### 261226-sichtbarkeit – Projekt bei Google besser auffindbar machen
- **Status:** offen (About, Topics, README am 2026-12-26 umgesetzt; Meldung an Google und Forenbeiträge liegen beim Nutzer)
- **Priorität:** mittel
- **Rolle(n):** doku, projektleiter
- **Beschreibung:** Die AI Overview nennt ein gleichnamiges Projekt (angelegt 2026-10-21, vier Tage nach unserem öffentlichen Repo) als Hauptquelle. About, Topics, README-Einleitung schärfen; Forenbeiträge und ggf. GitHub Pages macht bzw. entscheidet der Nutzer.
- **Definition of Done:** Texte umgesetzt; Beiträge veröffentlicht; Suchbegriffe nach 4 bis 6 Wochen erneut geprüft.
- **Verweise:** docs/recherche/261226-google-sichtbarkeit.md; Beitrag https://community.simon42.com/t/98737 (2026-12-26)

### 261018-test-zusage-absage – Zusage und Absage gegen echtes FF Agent prüfen
- **Status:** teilweise erledigt (2026-12-26: Nutzer hat Alarmsensor, Zusage und Absage
  live erfolgreich getestet; README und CHANGELOG angepasst). Offen: Rückmeldung ohne
  aktiven Einsatz und die Annahmen A6, A7, A12, A13
- **Priorität:** niedrig
- **Rolle(n):** Nutzer, Projektleiter, doku
- **Beschreibung:** Test- und Echtalarm sind laut Nutzer am 2026-10-18 angekommen
  (v0.3.0). Zusage und Absage über Button bzw. Action sind noch nicht gegen ein echtes
  FF Agent geprüft (Annahme A7 im README: Verhalten bei inaktivem Einsatz,
  Statuscodes). Zu prüfen sind:
  - Zusage mit Verkehrsmittel und ggf. Standort
  - Absage
  - Rückmeldung ohne aktiven Einsatz
  - Sensor „Letzte Rückmeldung“
  - Ankunft in FF Agent
  - Übernimmt FF Agent bei einer zweiten Zusage das neue Verkehrsmittel? (Annahme hinter dem Select aus 261017-zusage-standort-transport)
  - Annahmen aus ADR 0002, die dabei geklärt werden: A6 (Redirects, siehe
    261017-reply-redirects), A7, A12 (Zusatz-Token, siehe 261017-token-default), A13
    (Einsatzdetails). Anleitung: docs/plaene/261017-echter-test-anleitung.md.
- **Definition of Done:** Ergebnis des Nutzers dokumentiert; Hinweise „noch nicht
  getestet“ in README (Kopf, Einschränkungen) und CHANGELOG angepasst; Abweichungen als
  Bug-TODO.
- **Verweise:** Chat vom 2026-10-18; README „Bekannte Einschränkungen“

### 261017-reply-redirects – Redirect-Verhalten der Rückmelde-URL härten
- **Status:** offen (nach erstem echten Test, A6)
- **Priorität:** mittel
- **Rolle(n):** entwickler, reviewer
- **Beschreibung:** `reply.py` folgt Redirects heute zu jedem Host und auch zu http
  (`allow_redirects=True`). Nach dem echten Test entscheiden:
  - Leitet FF Agent nicht um, `allow_redirects=False` setzen; ein 3xx gilt dann als
    Fehler.
  - Leitet es um, Redirects selbst folgen (höchstens 3) und nur `https` auf
    `*.ff-agent.com` zulassen.
  - Erledigt mit 261230-rueckmelde-ohne-einsatz: aiohttp wiederholt ein GET nach einem
    Verbindungsabbruch nicht mehr von selbst (Middleware `_async_no_second_attempt` der eigenen
    Session in `reply.py`, auch für `async_send`). Offen bleibt nur das Redirect-Verhalten.
- **Definition of Done:** Verhalten entschieden, umgesetzt und getestet.

### 261017-einsatzdetails – Quelle für Einsatzdetails
- **Status:** offen, geht in 261231-push-mitlesen auf (Nutzer 2026-12-31: Es gibt keine
  weitere API; Einsatzdetails zum Alarm nur über das Mitlesen der Push)
- **Priorität:** mittel
- **Beschreibung:** Nicht mehr auf Hersteller-API warten. Der persönliche iCal-Kalender
  (ADR 0004) ist kein Ersatz für den laufenden Alarm: Er enthält nur Einsätze mit eigener
  Teilnahme, und wann sie dort erscheinen, ist offen. Siehe ADR 0002, Abschnitt 7.

### 261018-hacs-icon – Logo im HACS-Update-Dialog fehlt
- **Status:** offen (wartet auf HA 2026.11; danach beim Nutzer prüfen)
- **Priorität:** niedrig
- **Rolle(n):** projektleiter, Nutzer
- **Beschreibung:** Die HACS-Update-Entität lädt ihr Bild fest von
  `https://brands.home-assistant.io/_/ff_agent/icon.png`, nicht aus dem lokalen
  `brand/`-Ordner.
  - Ein PR an home-assistant/brands ist **nicht möglich**: Laut PR-Vorlage werden keine
    neuen Custom-Integrationen mehr angenommen (Stand 2026-10-18). Der Nutzer wollte den PR;
    er wurde deshalb nicht gestellt.
  - Lösung von außen: HACS zieht als Integration „Marketplace“ in Home Assistant
    (hacs/integration#5590). Laut den HACS-Betreuern ist das Bild dort behoben, ab
    HA 2026.11 (hacs/integration#5402, #5179, #5524). Unser `brand/`-Ordner reicht dafür.
- **Definition of Done:** Nach dem Update auf HA 2026.11 zeigt der Update-Dialog das
  Symbol. Sonst ein Issue bei home-assistant/core mit Label `integration: marketplace`.
- **Verweise:** docs/recherche/261018-hacs-update-dialog.md

### 261018-ntfy-feinschliff – Kleine Verbesserungen am ntfy-Weg (aus Review zu #6)
- **Status:** offen
- **Priorität:** niedrig
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:**
  1. Der Watcher für neue ntfy-Abos meldet sich nach der ersten erfolgreichen Übernahme
     selbst ab. Sonst gibt es mehrere Reloads hintereinander, aber keine Schleife.
  2. Ein zweites Abo mit gleichem Thema nicht übernehmen, solange die gespeicherte
     Entität nur deaktiviert ist.
  3. Reconfigure im ntfy-Modus: Option „andere Entität wählen“ ohne neue geheime Adresse,
     oder zumindest den Options-Text präzisieren.
  4. Folge-TODOs aus ADR 0003:
     - Diagnose-Sensor „Alarmweg verbunden“ (jetzt 261226-verbindungssensor)
     - echter ntfy-Test der Annahmen N1–N3, N6, N7, N9, N10
     - nach dem 2. Dezember 2026 prüfen, ob `redirect/cloud/` nach der Umbenennung in
       „Home Assistant Link“ noch stimmt

### 261018-configflow-aufteilen – config_flow.py aufteilen
- **Status:** offen
- **Priorität:** niedrig
- **Rolle(n):** entwickler, reviewer
- **Beschreibung:** Hinweis des reviewers zu #6: `config_flow.py` hat rund 820 Zeilen.
  - Vorschlag: `options_flow.py` (FFAgentOptionsFlow) abtrennen und ein ntfy-Mixin
    (`_ntfy_*`, `async_step_ntfy*`, `_async_finish_ntfy`) bilden.
  - Den gemeinsamen Reconfigure-Abschluss von `_async_finish_webhook` und
    `_async_finish_ntfy` in eine Hilfsfunktion legen.
  - Reines Refactoring, Tests bleiben unverändert grün.
- **Zusätzlich (optional):** CI-Matrix auch gegen die Mindestversion HA 2026.3.0
  (heute nur 2026.10.1).

### 261017-quality-todos – Offene Quality-Scale-Regeln
- **Status:** offen
- **Priorität:** niedrig
- **Rolle(n):** architekt, entwickler
- **Beschreibung:**
  - `entity-category`: „Letzte Rückmeldung“ als `diagnostic`?
  - `strict-typing`: mypy-Gate
  - `reauthentication-flow`: nach A7
  - Siehe docs/quality-scale.md.

### 261017-token-default – Zusatz-Token standardmäßig an?
- **Status:** offen (nach erstem echten Test)
- **Priorität:** niedrig
- **Beschreibung:** Nach dem Test von A12 entscheiden, ob neue Einträge die Token-Prüfung
  standardmäßig eingeschaltet bekommen.

### 261017-ha-zugriff – Lesezugriff auf die HA-Instanz des Nutzers (MCP/SSH)
- **Status:** zurückgestellt (Nutzer, 2026-10-17)
- **Priorität:** niedrig
- **Rolle(n):** Nutzer, Projektleiter
- **Beschreibung:** Der Nutzer hat HA (lokal im Heimnetz, SSH auf Port 22) und den
  HA-MCP-Server. Beides ist in Claude Code noch nicht angebunden. Bei Bedarf:
  - MCP: langlebiges Token in HA anlegen, mit
    `claude mcp add --transport http --scope user homeassistant http://<HA>:8123/api/mcp`
    plus Authorization-Header vom Nutzer selbst eintragen lassen (Token nie ins Repo oder
    in den OneDrive-Projektordner). Nur FF-Agent-Entitäten für Assist freigeben.
  - SSH: nur mit Schlüssel, der auf dem PC hinterlegt ist; Benutzername vom Nutzer.
  - Zugriff nur lesend (Dateien, Log, Diagnose); jede Änderung braucht die Freigabe im
    Einzelfall.
- **Definition of Done:** Zugriff eingerichtet und dokumentiert, oder bewusst verworfen.

### 261230-sitemap-pruefen – Sitemap in der Search Console nachsehen
- **Status:** offen (fällig ab 2027-01-06)
- **Priorität:** niedrig
- **Rolle(n):** projektleiter, Nutzer (nur er hat Zugriff auf die Search Console)
- **Beschreibung:** Am 2026-12-30 stand `sitemap.xml` auf „Konnte nicht abgerufen werden“; die Seite selbst ist indexiert. Nutzer unter „Sitemaps“ nachsehen lassen.
- **Definition of Done:** Status ist „Erfolgreich“, oder bewusst als unerheblich geschlossen.
- **Verweise:** `site/sitemap.xml`, rauchstefan/ha-ff-agent#45, [Search Console](https://search.google.com/search-console?resource_id=https%3A%2F%2Frauchstefan.github.io%2Fha-ff-agent%2F)

## Erledigt

### 261230-pages – Projektseite über GitHub Pages
- **Status:** erledigt (2026-12-30, rauchstefan/ha-ff-agent#45)
- **Ergebnis:** https://rauchstefan.github.io/ha-ff-agent/ aus `site/`, Deploy über `.github/workflows/pages.yml`. In der Google Search Console angemeldet; laut Nutzer ist die Seite im Google-Index.

### 261228-release-1-1-0 – Release 1.1.0
- **Status:** erledigt (2026-12-28, rauchstefan/ha-ff-agent#42, Tag v1.1.0)
- **Ergebnis:** Veröffentlicht nach Freigabe des Nutzers. Offen beim Nutzer: öffentliche Beiträge aktualisieren.

### 261228-probealarm-deaktivieren – Probealarm-Entitäten ohne Termin deaktivieren
- **Status:** erledigt (2026-12-28, rauchstefan/ha-ff-agent#40)
- **Ergebnis:** Acht Probealarm-Entitäten sind ohne Termin deaktiviert und folgen den Terminen; eigene Wahl des Nutzers bleibt. Offen: Sichtbarkeitsbedingung im Beispiel-Dashboard vom Nutzer prüfen lassen.

### 261228-ereignis-probealarm – Eigenes Ereignis „Probealarm“
- **Status:** erledigt (2026-12-28, rauchstefan/ha-ff-agent#39)
- **Ergebnis:** Ereignis „Probealarm“ neben „Alarm“; der Auslöser hört auf die gewählten Ereignisse, die Option „Art“ ist entfallen; Blueprints wählen die Ereignisse aus. Plan: docs/plaene/261228-testfeedback.md.

### 261226-wiederholschutz-neuer-alarm – Wiederholschutz bei neuem Alarm zurücksetzen
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#38)
- **Priorität:** hoch
- **Rolle(n):** entwickler, tester, reviewer
- **Ergebnis:** Neuer Alarm hebt den 10-s-Schutz auf; Doppelklick von vor dem Alarm bleibt Wiederholung.

### 261226-dashboard – 7/7: Beispiel-Dashboard
- **Status:** erledigt (2026-12-27); YAML nicht in echter HA-Instanz geladen (Nutzer)
- **Priorität:** niedrig
- **Rolle(n):** doku, reviewer
- **Ergebnis:** README de/en, Abschnitt „Beispiel-Dashboard“ (nur Bordmittel).

### 261227-zusagezaehler – Zähler für zugesagte Einsätze
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#37); nicht in echter HA-Instanz geprüft (Nutzer)
- **Priorität:** mittel
- **Rolle(n):** entwickler, tester, reviewer
- **Ergebnis:** Sensoren gesamt, Tag, Monat, Jahr; nur Zusagen über Home Assistant während „Einsatz aktiv“. Zusagestatus ist nicht offiziell abfragbar; Nutzer will keinen inoffiziellen Weg.

### 261226-alarmzaehler – 6/7: Alarmzähler
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#36); Langzeitstatistik nicht in echter HA-Instanz geprüft (Nutzer)
- **Priorität:** mittel
- **Rolle(n):** entwickler, tester, reviewer
- **Ergebnis:** Sensoren gesamt, Tag, Monat, Jahr (Nutzer: alle vier); nur echte Einsätze. Design in `docs/architektur.md`, „Alarme zählen“.

### 261017-zusage-standort-transport – 5/7: Verkehrsmittel beim Zusagen wählen
- **Status:** erledigt (2026-12-27; Standort rauchstefan/ha-ff-agent#11, Auswahl rauchstefan/ha-ff-agent#35, 2ecf229); nicht in echter HA-Instanz geprüft (Nutzer)
- **Priorität:** mittel
- **Rolle(n):** architekt, entwickler, tester, reviewer
- **Ergebnis:** Select „Verkehrsmittel“ für Button, Handy-Knopf und Action ohne Angabe. Kein zeitlicher Rückfall (Entscheidung des Nutzers). Plan `docs/plaene/261227-verkehrsmittel.md`.

### 261226-verbindungssensor – 4/7: Sensor „Alarmweg verbunden“
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#34, e0ec11b); Cloud und ntfy nicht in echter HA-Instanz geprüft (Nutzer)
- **Priorität:** mittel
- **Rolle(n):** architekt, entwickler, tester, reviewer
- **Ergebnis:** Diagnose-Sensor je Eintrag, Plan `docs/plaene/261227-verbindungssensor.md`. Bei eigener Adresse immer „Unbekannt“ (dokumentiert). Kein Repair-Hinweis.
- **Offen (Review, optional):** Diagnose zeigt bei verlorener Cloud-Adresse ein missverständliches `url_kind`.

### 261226-ausloeser – 3/7: Eigener Auslöser „Alarm eingegangen“
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#33, 3980a52); Editor-Darstellung in echter HA-Instanz ungeprüft (Nutzer)
- **Priorität:** hoch
- **Rolle(n):** researcher, architekt, entwickler, tester, reviewer
- **Ergebnis:** `ff_agent.alarm_received` mit Filter `alarm_type`; Blueprints bleiben beim `state`-Auslöser. Recherche `docs/recherche/261227-ausloeser.md`, Plan `docs/plaene/261227-ausloeser.md`.

### 261227-probealarm-zeitfenster – Geplante Probealarme erkennen
- **Status:** erledigt (2026-12-27, rauchstefan/ha-ff-agent#32, 2e07e1a); nicht in echter HA-Instanz geprüft
- **Priorität:** hoch
- **Rolle(n):** architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** Wunsch des Nutzers vom 2026-12-27:
  - Zeitplan für regelmäßige Probealarme, z. B. wöchentlich Mittwoch 19:00 oder erster bzw. letzter Samstag im Monat 11:00, mit Zeitfenster (z. B. 5 Minuten: 19:00:00 bis 19:05:00). Alarmeingänge im Fenster gelten als Probealarm.
  - Option (Standard aus): Ab dem N-ten Eingang im selben Fenster (N einstellbar) gilt er als echter Alarm. Beispiel des Nutzers: 4 Gruppen ergeben 4 Eingänge, N = 5.
  - Hinweise: Ein echter Einsatz im Fenster wird als Probealarm gewertet; die Zahl der Eingänge hängt von FF-Agent-Konfiguration und Leitstelle ab und muss selbst getestet werden.
  - Sensor: Anzahl der Alarmeingänge beim letzten Probealarm.
  - Technik: Gezählt werden rohe Eingänge vor dem 30-Sekunden-Schutz gegen Wiederholungen; der N-te darf an diesem Schutz nicht scheitern.
  - **Entscheidungen (Nutzer, 2026-12-27):** Erkennung allein nach Zeitplan und Eingangszahl; Eingänge im Fenster werden als Probealarm gekennzeichnet, der erste über der Schwelle als echter Alarm. Falsch gekennzeichnete echte Einsätze sind eine auszuweisende technische Grenze. Bis zu 3 Termine je Person. Eigener PR vor dem Auslöser (261226-ausloeser). Annahme des Projektleiters: nur kennzeichnen, Zusage/Absage nicht sperren.
- **Definition of Done:** Zeitplan und Schwelle einstellbar, Grenzen des Fensters und Zählung getestet, Hinweise in Dialog und README (de/en).

### 261226-blueprints – 2/7: Blueprints zum Importieren
- **Status:** erledigt (2026-12-26, rauchstefan/ha-ff-agent#31, a9745e2); Import und Knöpfe auf echtem Handy noch ungeprüft (Nutzer)
- **Priorität:** hoch
- **Rolle(n):** entwickler, tester, reviewer, doku
- **Beschreibung:** Vorlagen für Licht, Durchsage und Handy-Meldung mit „Zusagen“ und
  „Absagen“, mit Import-Button in der README. Neustart-Falle der Event-Entität abfangen.
- **Definition of Done:** Drei Blueprints, in der CI validiert, README mit Import-Buttons
  (deutsch und englisch).

### 261226-probealarm – 1/7: Probealarm nur in Home Assistant
- **Status:** erledigt (2026-12-26, rauchstefan/ha-ff-agent#30, d095b01)
- **Priorität:** hoch
- **Rolle(n):** architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** Button und Action lösen lokal einen Alarm aus, um Automationen zu
  testen. Kein Aufruf an FF Agent. Während eines Probealarms sind Zusage und Absage
  gesperrt. Im Design klären: Kennzeichnung für Automationen; echter Alarm während eines
  Probealarms (er muss gewinnen und darf nicht am Dedup-Fenster scheitern); Wirkung auf
  „Letzter Alarm“.
- **Definition of Done:** Probealarm löst Event und „Alarm aktiv“ aus; Zusage/Absage
  senden dabei nichts (Test); echter Alarm hebt den Probemodus auf (Test).

### 261025-readme-hacs-install – README-Installation auf HACS-Suche umstellen
- **Status:** erledigt (2026-10-25, Commit d52c10a auf main)
- **Priorität:** mittel
- **Rolle(n):** doku
- **Beschreibung:** Rückmeldung von Maintainer @frenck beim Merge von hacs/default#12188
  (2026-10-25): Die Integration ist jetzt im HACS-Standard-Store, Nutzer finden sie direkt
  über die HACS-Suche. Der Installationsabschnitt im README (Deutsch und Englisch) führt
  jetzt mit der HACS-Suche, die Custom-Repository-Schritte stehen als Alternative danach,
  Manuell bleibt dritte Option. Badge und Link zeigen auf hacs.xyz statt auf die Doku zu
  Custom Repositories.
- **Definition of Done:** Beide Sprachfassungen des Installationsabschnitts führen mit
  der HACS-Suche; Custom-Repository-Anleitung bleibt als Alternative erhalten; Links/Badges
  korrekt; Test `tests/test_metadata.py` (Hersteller-/Markencheck) betroffen nicht, kein
  Herstellername eingeführt.
- **Verweise:** https://github.com/hacs/default/pull/12188 (Kommentar von @frenck)

### 261018-release-1-0 – Version 1.0.0 und Aufnahme in den HACS-Standard-Store
- **Status:** erledigt (2026-10-25, hacs/default#12188 von @frenck gemerged).
- **Priorität:** hoch
- **Rolle(n):** tester, reviewer, doku, projektleiter
- **Beschreibung:** Release v1.0.0 (rauchstefan/ha-ff-agent#15, Tag auf 1b22692) und
  Aufnahme in den HACS-Standard-Store. PR hacs/default#12188 wurde am 2026-10-25 gemerged;
  laut hacs-bot erscheint die Integration binnen 8 Stunden im HACS-Store. Der Nutzer hat
  entschieden, nicht auf 261018-test-zusage-absage zu warten. Folgearbeit aus dem
  Review-Kommentar von @frenck: siehe 261025-readme-hacs-install.
- **Verweise:** https://github.com/hacs/default/pull/12188,
  docs/recherche/261018-hacs-update-dialog.md

### 261018-recherche-namen – Namen Dritter in öffentlichen Recherche-Dateien
- **Status:** erledigt (2026-10-18, Branch fix/261018-recherche-namen; Entscheidung des Nutzers: neutralisieren)
- **Priorität:** mittel
- **Rolle(n):** Projektleiter, entwickler
- **Beschreibung:** Firmenname des Herstellers, Personennamen und Geschäftsadresse aus
  `docs/recherche/261016-ffagent-schnittstellen.md`, `docs/plaene/261017-alarmquelle-ntfy.md`
  und dieser Datei entfernt. `tests/test_metadata.py` hält die verbotenen Wörter nicht mehr
  im Klartext. Die Git-Historie enthält die Angaben weiter; sie zu entfernen hieße, die
  Historie umzuschreiben. Entscheidung des Nutzers am 2026-10-18: Die Historie bleibt so.

### 261017-hacs-default – Aufnahme in den HACS-Default-Store
- **Status:** erledigt (2026-10-18, aufgegangen in 261018-release-1-0; PR hacs/default#12188)
- **Priorität:** niedrig
- **Rolle(n):** Nutzer, Projektleiter
- **Beschreibung:** PR an `hacs/default` gemäß docs/recherche/261016-hacs-anforderungen.md
  (Checkliste 5.2). Dazu braucht es ein vollständiges Release, kein Pre-Release, und die
  Klärung der Markenrechte am Namen „FF Agent“ mit dem Hersteller.

### 261017-echter-test – Erster echter Test mit FF Agent und HA-Instanz
- **Status:** erledigt (2026-10-18, Alarmempfang real getestet; der offene Rest – Zusage, Absage, Annahmen A6/A7/A12/A13 – läuft in 261018-test-zusage-absage weiter)
- **Priorität:** hoch
- **Rolle(n):** Nutzer, Projektleiter, tester
- **Beschreibung:**
  - Integration in die echte HA-Instanz installieren (Repo privat, daher manuell kopieren).
  - Persönlichen Webhook in FF Agent nach README anlegen und einen Testalarm auslösen.
  - Während des Testalarms Absagen und Zusagen.
  - Diagnose auswerten: Annahmen A1–A9, A12, A13 aus ADR 0002, dazu das Redirect-Verhalten
    (261017-reply-redirects).
  - Ergebnisse in docs/architektur.md bzw. ADR 0002 eintragen.
- **Definition of Done:** alle Annahmen bestätigt oder widerlegt und dokumentiert,
  Folge-TODOs angelegt.
- **Verweise:** README (Einrichtung, Fehlerbehebung), ADR 0002 (Annahmen)

### 261018-release-0-2-0 – Release v0.2.0 als Vorabversion
- **Status:** erledigt (2026-10-18, Pre-Release v0.2.0 auf dabe583: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.2.0; Go des Nutzers im Chat)
- **Priorität:** hoch
- **Rolle(n):** entwickler, tester, reviewer, Projektleiter
- **Beschreibung:** Auftrag des Nutzers: „Bereite ein Release v0.2.0 als Vorabversion
  vor.“ Inhalt:
  - Versionssprung im Manifest auf 0.2.0
  - CHANGELOG `[0.2.0]`
  - README-Hinweise auf 0.2.0
  - neutraler Hersteller (261017-geraeteinfo-hersteller)

  Tag und GitHub-Release erst nach ausdrücklichem Go des Nutzers.
- **Definition of Done:** Release-PR gemergt (Gate bestanden), Go des Nutzers,
  Pre-Release v0.2.0 auf grünem Commit.

### 261017-geraeteinfo-hersteller – Kein Herstellername in der Geräte-Info
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#7, dabe583; neutraler Eintrag „ha-ff-agent (inoffiziell)“, Test und Regel in CLAUDE.md)
- **Priorität:** hoch (Rechtliches, sichtbar in der HA-UI)
- **Rolle(n):** entwickler, tester, reviewer, doku
- **Beschreibung:** Vorgabe des Nutzers vom 2026-10-17: „Erwähne nicht [Firmenname]
  hier, ich besitze nicht die Rechte daran. Es ist eine inoffizielle Integration.“
  - Heute zeigt die Geräte-Info in HA unter dem Gerätenamen den Hersteller
    [Firmenname]: `const.py` `MANUFACTURER`, genutzt in `entity.py`
    (`DeviceInfo`); Test `tests/test_entities.py` Zeile 163.
  - Vorschlag:
    - `manufacturer` ganz weglassen oder einen neutralen Eintrag wählen, etwa
      „ha-ff-agent (inoffiziell)“; der Nutzer entscheidet.
    - `model` „FF Agent“ und `configuration_url` prüfen. Nur der Produktname als
      Beschreibung, kein Hinweis auf eine offizielle Herkunft.
  - Auch Plan (docs/plaene/261017-mvp-alarm-zusage.md, Schritt Gerät) und die Doku
    anpassen. Recherche-Fakten in docs/recherche/ bleiben unverändert.
  - Grundsatz für alle Texte, die Nutzer sehen (UI, README, Release-Notes): keine Namen
    des Herstellers bzw. Betreibers; Hinweis „inoffizielles Community-Projekt“.
- **Definition of Done:** Die Geräte-Info zeigt keinen Herstellernamen mehr, die Tests
  sind angepasst, und eine Regel im CLAUDE.md-Abschnitt „Fallstricke“ bzw. im Plan legt
  den Grundsatz fest.

### 261017-ux-erreichbarkeit – Alarmquelle wählbar (Webhook/Nabu Casa oder ntfy), verständlicher Hinweis
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#6, dddc3f9)
  - Geprüfter Stand f3fa723: CI grün, 642 Tests, Abdeckung 100 %, tester PASS,
    reviewer freigegeben inklusive Nachprüfung.
  - Auftrag des Nutzers: „bitte 1 und 2 umsetzen, und dem Nutzer die Wahl geben“.
    Gemeint sind (1) Nabu Casa mit Einrichtungslink und verständlichem Text, (2) ntfy.sh
    als kostenlose Alternative.
  - Der Nutzer hält den Alarmeingang nicht für kritisch.
  - Folgepunkte: 261018-ntfy-feinschliff.
- **Priorität:** hoch
- **Rolle(n):** architekt, entwickler, doku
- **Beschreibung:** Finding des Nutzers vom 2026-10-17: Der Abschlussdialog bei interner
  URL bzw. nur Pfad (`internal`/`path_only`) und der Options-Text sind zu technisch.
  - Ziel: Ein normaler Nutzer versteht, was zu tun ist.
  - Für Nabu Casa einen direkten Link zur Einrichtungsseite (z. B. My-Home-Assistant-Link,
    zu prüfen).
  - Alternativen laut Recherche 261017-erreichbarkeit-recherche kurz nennen.
  - README entsprechend.
- **Definition of Done:** neue Texte de/en, README, Tests.

### 261017-fundort-transport – Fundort der Rückmelde-URL korrigieren, Verkehrsmittel erweitern
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#4, 5696f51; tester PASS,
  reviewer freigegeben)
- **Priorität:** hoch (Finding des Nutzers aus dem echten Test)
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:**
  - Fundort der Rückmelde-URL in Config Flow (de/en), README, Testanleitung und Plan
    korrigieren.
  - Verkehrsmittel `feet` und `bicycle` ergänzen (FF Agent: `FEET`, `BICYCLE`).
  - Annahmen A8 und A9 in ADR 0002 und architektur.md als geklärt eintragen.
- **Verweise:** docs/recherche/261016-ffagent-webhook-zusage.md, Abschnitt 3.7

### 261017-dependabot-hassfest – Dependabot-PR für den hassfest-Pin prüfen
- **Status:** erledigt (2026-10-17, per Ersatz-PR rauchstefan/ha-ff-agent#3; #1 geschlossen. Hinweis: Das gh-Token dieses Rechners hat keinen `workflow`-Scope, deshalb lassen sich Dependabot-PRs auf Workflow-Dateien nicht per gh mergen. Ausweg: Ersatz-PR oder Merge im Browser)
- **Priorität:** niedrig
- **Rolle(n):** reviewer
- **Beschreibung:** Dependabot hat PR rauchstefan/ha-ff-agent#1 geöffnet: Bump des Pins von
  `home-assistant/actions/hassfest`. Prüfen, ob die CI grün ist, dann mergen.
  Grundsätzlich: Dependabot-PRs nur bei grüner CI mergen. Ändert sich mit einem Update von
  pytest-homeassistant-custom-component die Python-Version, `PYTHON_VERSION` in tests.yml
  anpassen.

### 261017-erreichbarkeit-recherche – Wege, HA für FF Agent erreichbar zu machen
- **Status:** erledigt (2026-10-17, docs/recherche/261017-erreichbarkeit.md; My-Link und ntfy-Integration vom Projektleiter geprüft)
- **Priorität:** hoch (Hürde für normale Nutzer)
- **Rolle(n):** researcher, danach architekt
- **Beschreibung:** Nabu Casa (Link zur Einrichtung), Alternativen wie Tunnel-Add-ons
  und kostenlose Webhook-Relays, sowie Wege ohne eingehende Verbindung, bewertet nach
  Aufwand für normale Nutzer, Kosten, Zuverlässigkeit, Latenz und Datenschutz.
- **Definition of Done:** docs/recherche/261017-erreichbarkeit.md mit Empfehlung.

### 261017-python-target – Python-Mindestversion vs. ruff-Ziel prüfen
- **Status:** erledigt (2026-10-17, ohne Codeänderung: HA 2026.3.0 verlangt Python ≥ 3.14.2, passt zu ruff py314; siehe docs/architektur.md)
- **Priorität:** mittel
- **Rolle(n):** entwickler
- **Beschreibung:**
  - Problem: In `pyproject.toml` ist ruff auf `py314` eingestellt und formatiert z. B.
    `except A, B:` (Syntax ab Python 3.14). `hacs.json` erlaubt aber HA ab 2026.3.0.
  - Zu prüfen: welche Python-Version HA 2026.3 voraussetzt.
  - Ist sie kleiner als 3.14, entweder ruff `target-version` darauf senken oder die
    HA-Mindestversion anheben.
  - Bis dahin weichen PRs mit einer Tupel-Variable aus (Hinweis aus PR 2).
- **Definition of Done:** ruff-Ziel und HA-Mindestversion passen zusammen.

### 261017-reply-test-k5 – Test „Erfolg, Fehler, gleiche Aktion“ ergänzen
- **Status:** erledigt (2026-10-17, in PR rauchstefan/ha-ff-agent-archiv#6)
- **Priorität:** niedrig
- **Rolle(n):** tester
- **Beschreibung:** Zu testender Ablauf: Zusagen klappt, Absagen schlägt fehl, eine erneute
  Zusage innerhalb von 10 s wird übersprungen. Das Verhalten ist korrekt, aber nicht
  festgeschrieben. Kann mit PR 5 erledigt werden.

### MVP Alarm + Zusage (Plan: docs/plaene/261017-mvp-alarm-zusage.md, ADR 0002) – fertig 2026-10-17

Gemeinsame Angaben für alle sechs Schritte:
- **Rolle(n):** entwickler → tester → reviewer, je ein PR auf `feat/<id>`
- **Reihenfolge:** strikt nacheinander
- **Definition of Done:** wie im Plan beim jeweiligen PR

### 261017-mvp-1-config-flow – Manifest, Rückmelde-URL-Parser, Webhook-URL, Config Flow
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#2, 0fb459a)
- **Priorität:** hoch

### 261017-mvp-2-webhook – Webhook-Empfang, Zusatz-Token, Diagnostics
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#3, bb533a8)
- **Priorität:** hoch
- **Beschreibung:** Danach ist der erste echte Test möglich (Annahmen A1–A5, A12), nur mit
  Nutzerfreigabe.

### 261017-mvp-3-alarm-entitaeten – Alarm-Logik, Binary-Sensor, Event, Sensor, Gerät
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#4, 22a7c4c)
- **Priorität:** hoch

### 261017-mvp-4-rueckmeldung – Rückmelde-Client, Buttons, Actions
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#5, bba8b34)
- **Priorität:** hoch
- **Beschreibung:** Den echten Test (A6–A9) nur während eines Testalarms und nur mit
  Nutzerfreigabe.

### 261017-mvp-5-options-reconfigure – Options Flow und Reconfigure
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#6)
- **Priorität:** mittel
- **Zusätzlich (aus PR 1/2):**
  - Texte `internal` und `path_only` vom Rat „Eintrag neu anlegen“ auf Reconfigure umstellen
  - Repair-Issue `webhook_token_rejected` im Setup löschen, wenn `require_token` aus ist
  - Options-Schema `reset_minutes` mit `vol.All(vol.Coerce(int), vol.Range(1, 1440))`
  - Entscheiden und dokumentieren, ob ein Reload den laufenden Alarm behalten soll (heute: nein)

### 261017-mvp-6-doku-qualitaet – README/Einrichtungsanleitung, Quality Scale, Abdeckung
- **Status:** erledigt (2026-10-17, PR rauchstefan/ha-ff-agent-archiv#7, fa6a52d)
- **Priorität:** mittel
- **Zusätzlich (aus PR 2):** In der Nutzerdoku warnen, dass HA Core die Webhook-ID in Debug-Logs von `homeassistant.components.webhook` und `.http` schreibt; solche Logs nicht teilen.
- **Zusätzlich (aus PR 3):** Beispiel-Automation nur mit `not_from`/`not_to: [unavailable, unknown]` (siehe docs/architektur.md, HA-Fallstricke). Hinweis, dass Options-Änderungen einen laufenden Alarm zurücksetzen.
- **Zusätzlich (aus PR 4/5):**
  - Companion-App-Beispiel (Benachrichtigung mit Knopf „Zusagen“) aus dem PR-4-Bericht übernehmen
  - Options- und Reconfigure-Ablauf als Textbausteine statt Screenshots
  - Hinweis: Debug-Logs von `websocket_api` können Geheimnisse aus Dialogen enthalten; nicht teilen
  - Hinweis: Eine Antwort 200 von FF Agent heißt nur „gesendet“, nicht sicher „verbucht“ (A7)

### 261016-hacs-oeffentlich-pruefen – HACS-Job nach Veröffentlichung prüfen
- **Status:** erledigt (2026-10-17: HACS-Validierung 9/9 Checks ohne ignore, Cron täglich per PR rauchstefan/ha-ff-agent#2)
- **Priorität:** mittel
- **Rolle(n):** tester, entwickler
- **Beschreibung:** Solange das Repo privat ist, überspringt validate.yml den HACS-Job.
  Nach der Veröffentlichung prüfen, ob er ohne `ignore` grün läuft (Brands-Check,
  Beschreibung, Topics). Dann den Cron in validate.yml wieder auf täglich stellen.
  `hacs/action` ist auf eine SHA von `main` gepinnt, weil das letzte Release von 2022
  ist. Dependabot aktualisiert solche Branch-Pins nicht, also gelegentlich von Hand
  nachziehen. Dasselbe gilt für hassfest@master.
- **Definition of Done:** HACS-Job grün, Cron täglich.
- **Verweise:** PR rauchstefan/ha-ff-agent-archiv#1

### 261016-repo-oeffentlich – Entscheidung: Repo öffentlich machen
- **Status:** erledigt (2026-10-17: neues öffentliches Repo mit bereinigter Historie, altes als privates Archiv ha-ff-agent-archiv; Beschreibung, Topics, Issues gesetzt)
- **Priorität:** hoch
- **Rolle(n):** Nutzer, Projektleiter
- **Beschreibung:** HACS funktioniert nur mit öffentlichen GitHub-Repos, auch als Custom
  Repository. Die Sichtbarkeit zu ändern braucht die Freigabe des Nutzers. Danach
  Beschreibung, Topics und Issues setzen. Außerdem klären, ob Name und Logo von FF Agent
  verwendet werden dürfen.
- **Definition of Done:** Entscheidung dokumentiert. Bei Zustimmung ist das Repo öffentlich
  und hat Beschreibung und Topics.
- **Verweise:** docs/recherche/261016-hacs-anforderungen.md, Abschnitt 3.6

### 261018-readme-badges – README: Badges, HACS-Button, Hinweisboxen, Community-Abschnitte
- **Status:** erledigt (2026-10-18, PR von Branch claude/readme-update-ha-anker-solix-2ea3b2)
- **Priorität:** mittel
- **Rolle(n):** projektleiter, doku
- **Beschreibung:** README nach Vorbild `thomluther/ha-anker-solix` aufwerten: Badge-Leiste
  (Release, Contributors, Issues, Discussions, HACS Custom, Lizenz, Python, CI),
  My-Home-Assistant-Button „In HACS öffnen“, GitHub-Hinweisboxen, Haftungsausschluss,
  Abschnitte Probleme melden / Mitmachen (+ CONTRIBUTING.md) / Unterstützen
  (Stern, Buy me a coffee) / Weiterführende Links, Badge-Links als Referenzen am Ende.
  GitHub Discussions am 2026-10-18 mit Freigabe des Nutzers eingeschaltet.
- **Definition of Done:** README zweisprachig konsistent, kein Herstellername, Links
  korrekt, CI grün, PR gemergt.
- **Verweise:** https://github.com/thomluther/ha-anker-solix

### 261018-standort-quelle – Standortquelle wählbar (HA-Zuhause, Koordinaten, Entität)
- **Status:** erledigt (2026-10-18, rauchstefan/ha-ff-agent#11)
- **Priorität:** hoch
- **Rolle(n):** entwickler, tester, reviewer, doku
- **Beschreibung:** Das Feld „Standort-Entität“ im Einrichtungsdialog wirkt seltsam. Der Nutzer
  will als Standort bei der Zusage wählen können: kein Standort, die Zuhause-Position von
  Home Assistant, manuell eingetragene Koordinaten (Breiten-/Längengrad) oder – als letzte
  Option – wie bisher eine Person/einen Geräte-Tracker.
- **Definition of Done:** Auswahl im Config- und Options-Flow; Zusage sendet den Standort
  der gewählten Quelle; bestehende Einträge mit Entität laufen unverändert weiter; Tests
  grün bei 100 % Abdeckung; README und CHANGELOG angepasst.
- **Verweise:** Chat vom 2026-10-18

### 261018-leere-dialogtexte – Hinweis auf Browser-Cache nach Update (leere Menütexte in v0.2.0)
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** niedrig
- **Rolle(n):** doku
- **Beschreibung:** Rückmeldung des Nutzers nach Installation von v0.2.0 über HACS
  (Nutzerpunkte 2–4): Die Menüs der Einrichtung und der Neukonfiguration zeigten nur
  den Titel „FF Agent“ und Pfeile ohne Texte. Die Neukonfiguration zeigte noch Texte aus
  v0.1.0 („Webhook-Zugang neu erzeugen“), die Auswahl-Optionen dagegen schon neue.
  - Ursache: **Browser-Cache.** Home Assistant war neu gestartet, ohne Wirkung. Erst ein
    harter Reload (Strg+F5) brachte die neuen Texte (Gegenprobe des Nutzers am
    2026-10-18, Menü „Nutzt du Home Assistant Cloud?“ vollständig).
  - Der Tag v0.2.0 enthält die richtigen Übersetzungen; am Code ist nichts zu ändern.
  - Offen bleibt nur ein Hinweis für Nutzer: Nach einem Update Home Assistant neu
    starten und den Browser hart neu laden (Strg+F5, in der App ggf. Cache leeren),
    falls Dialoge leer oder veraltet aussehen.
- **Definition of Done:** README (Abschnitt Installation/Update oder Fehlersuche) und
  CHANGELOG des nächsten Release nennen Neustart plus harten Browser-Reload nach einem
  Update. Kein Herstellername.
- **Verweise:** Nutzerpunkte 2–4 im Chat vom 2026-10-18

### 261018-reconfig-alarmquelle-text – Feld „Alarmquelle“ in der Neukonfiguration als Frage mit Hinweis
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** mittel
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** Nutzerpunkt 1. In der Neukonfiguration steht über der Auswahl der
  Alarmquelle „alarm_source“; das lag am Browser-Cache (261018-leere-dialogtexte). Der
  aktuelle Text „Weg für den Alarm“ ist ebenfalls nur ein generisches Label. Gewünscht
  ist statt eines generischen Labels eine **Frage**, wie die Integration die Alarme
  erhält, etwa „Wie bekommt Home Assistant den Alarm?“. Bei der Option Home Assistant
  Cloud soll direkt stehen, was sie voraussetzt: ein Abo (Home Assistant Cloud) **oder**
  eine aus dem Internet erreichbare Adresse (IP/Domain) des eigenen Home Assistant.
  Die ntfy-Option bleibt als kostenlose Alternative erkennbar.
- **Definition of Done:** Label des Felds `alarm_source` im Schritt `reconfigure` ist
  eine Frage (de und en). Optionstext oder Feldbeschreibung nennt die Voraussetzung
  (Abo oder erreichbare Adresse). Kein Herstellername. Texte im Screenshot bzw. in
  der Gegenprobe des Nutzers bestätigt.
- **Verweise:** Nutzerpunkt 1 im Chat vom 2026-10-18; `translations/*.json` (`config.step.reconfigure`,
  `selector.alarm_source`)

### 261018-ntfy-abschluss-redundant – Abschlussdialog ntfy wiederholt die Webhook-Werte
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** niedrig
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** Rückmeldung des Nutzers zur Einrichtung über ntfy. Der Dialog `ntfy`
  (Schritt 3) nennt alle Werte für den Webhook in FF Agent. Nach „Erledigt, Entität
  suchen“ zeigt der Abschlusstext (`config.create_entry.ntfy`) dieselbe Liste noch einmal
  zur Prüfung. Das wirkt redundant.
  - Vorschlag: Der Abschluss bestätigt nur kurz, dass die Einrichtung fertig ist, und
    empfiehlt einen Testalarm. Den Hinweis „Gut zu wissen“ (ntfy sieht Alarmzeitpunkte,
    keine Nachlieferung) behalten oder in den Schritt `ntfy` verschieben.
  - Die volle Liste nur zeigen, wenn sich die Adresse von der in Schritt 3 gezeigten
    unterscheidet. Das ist der Fall, wenn im Schritt `ntfy_select` eine andere Entität
    bzw. ein anderes Thema gewählt wurde. Die Variante `ntfy_topic_unknown` bleibt
    ausführlich, denn dort wurde keine Adresse gezeigt.
  - Gleiches für die Neukonfiguration prüfen (`abort.reconfigure_successful_ntfy`).
- **Definition of Done:** Nach dem Standardweg (Thema aus Schritt 3 gefunden) wiederholt
  der Abschluss die Webhook-Werte nicht. Bei abweichendem oder unbekanntem Thema erhält
  der Nutzer weiter alle nötigen Werte. de und en angepasst, Tests für beide Fälle.
- **Verweise:** Chat vom 2026-10-18 (Screenshot nicht im Repo, enthält ein geheimes
  Thema); `config_flow.py` (`async_step_ntfy_select`), `translations/*.json`

### 261018-geraet-ohne-link – Kein Link zu FF Agent in der Dienst-Info
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** niedrig
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** Wunsch des Nutzers: Die Karte „Dienst-Informationen“ des Geräts zeigt
  den Button „Besuchen“ mit Link zur Produkt-Website. Der Link soll dort nicht stehen.
  Ursache: `configuration_url=CONFIGURATION_URL` in `entity.py` (`DeviceInfo`).
- **Definition of Done:** `DeviceInfo` ohne `configuration_url`. Die Konstante entfällt,
  wenn sie sonst nicht genutzt wird. Test `tests/test_entities.py` (prüft bisher die URL)
  angepasst, er verlangt jetzt `configuration_url is None`. CHANGELOG-Eintrag.
- **Verweise:** Chat vom 2026-10-18; `custom_components/ff_agent/entity.py`,
  `const.py`, `tests/test_entities.py`

### 261018-einrichtung-zusage-optionen – Verkehrsmittel und Standort schon bei der Einrichtung abfragen
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** mittel
- **Rolle(n):** architekt (kurzes Design), entwickler, tester, reviewer, doku
- **Beschreibung:** Wunsch des Nutzers: Bei der Einrichtung soll man das Verkehrsmittel
  und die Adresse für die Zusage festlegen können. Die Werte sollen in die vom Nutzer
  eingetragene, generische Zusage-URL von FF Agent einfließen. Damit der erste Dialog
  übersichtlich bleibt, kommt diese Abfrage als **eigener Schritt nach** der Eingabe
  der URL (vor der Wahl der Alarmquelle oder danach, im Design festlegen).
  - Stand im Code: Die Integration speichert die URL nicht, sondern nur Host und UUID,
    und hängt beim Zusagen `transport` sowie `lat`/`lng` als Query-Parameter an
    (`reply.py`). Verkehrsmittel (`default_transport`) und Standort-Entität
    (`location_entity`) gibt es bisher nur in den Optionen, nicht in der Einrichtung.
  - Kern der Aufgabe also: beide Felder als Schritt in die Einrichtung übernehmen,
    Vorbelegung wie in den Optionen, später in den Optionen änderbar.
  - **Rückfrage an den Nutzer:** Ist mit „Adresse“ die vorhandene Standort-Entität
    gemeint (z. B. `person.x` oder `device_tracker`), oder eine feste Adresse bzw.
    feste Koordinaten? Eine feste Adresse als Text unterstützt die Integration bisher
    nicht; ob FF Agent einen Adress-Parameter kennt, ist ungeklärt (ggf. researcher).
- **Definition of Done:** Nach der URL folgt ein Schritt mit Verkehrsmittel und Standort
  (optional). Die Werte landen in den Optionen des Eintrags und wirken auf Button und
  Aktion „Zusagen“. de und en, Config-Flow-Tests, README aktualisiert.
- **Verweise:** Chat vom 2026-10-18; `config_flow.py`, `reply.py`, `const.py`
  (`CONF_DEFAULT_TRANSPORT`, `CONF_LOCATION_ENTITY`)

### 261018-reihenfolge-zusage – „Zusagen“ vor „Absagen“ anzeigen
- **Status:** verworfen (2026-10-18, Entscheidung des Nutzers: Namen „Zusagen“/„Absagen“ bleiben; HA sortiert die Geräteseite alphabetisch, siehe docs/architektur.md)
- **Priorität:** niedrig
- **Rolle(n):** researcher (kurz), entwickler, tester, reviewer
- **Beschreibung:** Wunsch des Nutzers: In der Integration (Geräteseite, Bereich
  Steuerelemente) steht „Absagen“ vor „Zusagen“. Gewünscht ist die umgekehrte
  Reihenfolge. Vermutung: Home Assistant sortiert Entitäten dort alphabetisch nach Namen,
  die Reihenfolge in `button.py` wirkt also nicht. Vorher klären, welche Stellschrauben
  es gibt (Namen, z. B. „Rückmeldung: Zusage“/„Rückmeldung: Absage“ ändern nichts an
  der Sortierung; ggf. andere Benennung oder keine Lösung ohne Umbenennung). Mögliche
  Folgen für Entity-IDs und Automationen der Nutzer beachten.
- **Definition of Done:** Auf der Geräteseite steht „Zusagen“ vor „Absagen“, ohne dass
  bestehende Entity-IDs brechen; oder dem Nutzer ist begründet, warum es nicht geht,
  mit Alternativvorschlag.
- **Verweise:** Chat vom 2026-10-18; `custom_components/ff_agent/button.py`,
  `translations/*.json` (`entity.button`)

### 261018-alarm-reset – „Alarm aktiv“ von Hand zurücksetzen
- **Status:** erledigt (2026-10-18, PR rauchstefan/ha-ff-agent#8, 24d4f43)
- **Priorität:** mittel
- **Rolle(n):** architekt, entwickler, tester, reviewer, doku
- **Beschreibung:** „Alarm aktiv“ geht nur nach Ablauf der Rücksetzzeit oder bei
  Neustart/Reload aus. Der Nutzer stimmt im Chat einem manuellen Zurücksetzen zu
  („Das klingt gut“). Annahme des Projektleiters: ein Button „Alarm zurücksetzen“ und
  eine Aktion `ff_agent.reset_alarm`. Eine Absage setzt den Alarm **nicht** automatisch
  zurück, sonst gingen Automationen anderer Hausbewohner aus.
- **Definition of Done:** Button und Aktion schalten „Alarm aktiv“ sofort aus und stoppen
  den Timer. „Letzter Alarm“ bleibt. Ohne aktiven Alarm passiert nichts. de und en,
  Tests, README.
- **Verweise:** Chat vom 2026-10-18; `alarm.py`, `button.py`, `services.py`

### 261016-ffagent-klaerung – Ausgehende FF-Agent-Schnittstelle klären
- **Status:** erledigt (2026-10-17, ADR 0002 vorgeschlagen)
- **Rolle(n):** Nutzer, researcher, architekt
- **Verweise:** docs/adr/0002-integrationsweg-webhook-und-rueckmelde-url.md,
  docs/recherche/261016-ffagent-webhook-zusage.md

### 261016-ffagent-schnittstellen – Recherche: FF-Agent-Schnittstellen
- **Status:** erledigt (2026-10-16, siehe Commit „docs: add FF Agent interface research“)
- **Rolle(n):** researcher, Projektleiter (PDFs gelesen)
- **Verweise:** docs/recherche/261016-ffagent-schnittstellen.md

### 261016-hacs-geruest – HACS-konformes Grundgerüst + CI
- **Status:** erledigt (2026-10-16, PR rauchstefan/ha-ff-agent-archiv#1, 1d9ac86)
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** custom_components/ff_agent (Manifest, Config-Flow mit
  Bestätigungsschritt, Übersetzungen, Platzhalter-Icons), bereinigte hacs.json,
  Workflows validate.yml und tests.yml, dependabot.yml, Tests.
- **Verweise:** docs/recherche/261016-hacs-anforderungen.md

### 261016-hacs-anforderungen – Recherche: HACS-Kompatibilität
- **Status:** erledigt (2026-10-16, 1aa83ea)
- **Rolle(n):** researcher
- **Beschreibung:** Klären, was eine Integration HACS-kompatibel macht: Repo-Struktur,
  hacs.json, manifest.json, Releases, Brands, CI, Custom Repository und Default-Store.
- **Verweise:** docs/recherche/261016-hacs-anforderungen.md

### 261016-projektsetup – Projekt aufsetzen
- **Status:** erledigt (2026-10-16, Initial-Commit)
- **Rolle(n):** Projektleiter
- **Beschreibung:** Rollen-Agenten, Orchestrierungsregeln, Doku-Struktur, Übergabedateien,
  Repo-Grundgerüst.

### 261230-rueckmelde-ohne-einsatz – Rückmeldung ohne offenen Einsatz nicht als Erfolg werten
- **Status:** erledigt (2026-12-30, rauchstefan/ha-ff-agent#49)
- **Priorität:** mittel
- **Rolle(n):** entwickler, tester, reviewer
- **Beschreibung:** Laut Nutzer antwortet FF Agent ohne offenen Einsatz „Updated MissionStatus: kein passender Einsatz aktiv“. Die Integration wertet jede 2xx-Antwort vermutlich als erfolgreiche Zu-/Absage. Zu prüfen: Text erkennen und als eigenes Ergebnis melden. Außerdem offen (Review K2, #48): vor dem Speichern der Neukonfiguration die Dublettenprüfung wiederholen.
