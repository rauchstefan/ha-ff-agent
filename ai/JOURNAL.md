# Session-Journal

Übergabeprotokoll zwischen Sessions. Jede Session schreibt **am Ende** einen Eintrag,
auch bei Abbruch oder Teilstand. Neueste oben. Beim Start die obersten ~5 lesen.

Das Journal ist Verlauf, keine Wissensbasis: Dauerhaftes gehört nach `docs/` oder
`CLAUDE.md`, Offenes nach `ai/TODO.md`. Parallele Einträge erzeugen keine Konflikte
(`merge=union` in `.gitattributes`), deshalb nur neue Einträge hinzufügen.

## 2026-12-31 – lokal-261231-push-idee – Idee „Push mitlesen“ notiert
- **Nutzer-Auftrag:** Alarm aus der Push der FF-Agent-App über die HA Companion App mitlesen; „erstmal ins ToDo schreiben, nicht umsetzen“.
- **Gemacht:** Eintrag `261231-push-mitlesen` in `ai/TODO.md`. Keine Code-Änderung.

## Vorlage

```markdown
## JJJJ-MM-TT HH:MM – <session> – <Thema>
- **Nutzer-Auftrag:** kurz, möglichst wörtlich
- **Delegiert:** welche Agenten mit welchem Modell (Abweichungen begründen)
- **Erledigt:** was ist fertig (Commits/PRs)
- **Offen / Übergabe:** angefangen, nicht fertig; berührte TODO-Einträge
- **Für die nächste Session:** Hinweise, Stolperfallen, Kontext
```

## 2026-12-30 23:15 – new-pr-95f36c – Release 1.2.1 (#56)
- **Nutzer-Auftrag:** Screenshot in die Kalenderkonfiguration, Sensoren umbenennen, „Letzte Zusage“ als Zeitpunkt (neuerer aus Kalender und HA-Zusage), Release 1.2.1; Todos für Multiuser und Einrichtungsdoku.
- **Delegiert:** entwickler, tester, reviewer (Standardmodelle).
- **Erledigt:** #53, #54, #55, #56; GitHub-Release v1.2.1.
- **Offen / Übergabe:** Prüfung in echter HA-Instanz; TODO 261230-zusage-randfaelle, 261230-multiuser, 261230-doku-einrichtung. Öffentliche Beiträge nennen 1.2.x noch nicht.
- **Für die nächste Session:** Sensorwerte der Nutzerinstanz kann die Session „PC-Stefan HA“ lesen.

## 2026-12-30 – new-pr-95f36c – Release 1.2.0 (#51)
- **Nutzer-Auftrag:** „Ja, vorbereiten“; nach Test „Dann kannst du version 1.2.0 releasen“. Zusatz: nach Updates auf neu Einzurichtendes hinweisen.
- **Delegiert:** entwickler (opus), tester (sonnet), reviewer (opus).
- **Erledigt:** #51 gemergt (Update-Hinweise über `features.py`, Release-Notes), Tag und Release `v1.2.0`.
- **Offen / Übergabe:** Beiträge zum Projekt aktualisiert der Nutzer. PR 3 (Zusagezähler) wartet auf den Test an einem echten Alarm.
- **Für die nächste Session:** Jedes neue Feature, das eingerichtet werden muss, kommt in `FEATURES` (docs/architektur.md). Denselben Branchstand installiert HACS nur unter neuem Branchnamen erneut.

## 2026-12-30 – new-pr-95f36c – Kalender PR 2 (#50)
- **Nutzer-Auftrag:** „Ja, PR 2 beginnen“; Sensornamen „(Home Assistant)“ bzw. „(App und Home Assistant)“.
- **Delegiert:** entwickler (opus), tester (sonnet), reviewer (opus).
- **Erledigt:** #50 gemergt: Sensor „Letzter Einsatz zugesagt (App und Home Assistant)“, Abrufplan, Filter-Wächter, Doku.
- **Offen / Übergabe:** Nie gegen echten Kalender getestet. PR 3 wartet auf den Test der Zusage in der App. Nicht behoben (Review): kein Zufallsanteil beim Abruf nach Rückmeldung; alte Alarmzeiten werden bei dauerhaft fehlschlagendem Abruf erst später gelöscht. Release nur mit Freigabe des Nutzers.

## 2026-12-30 – new-pr-95f36c – Rückmeldung ohne offenen Einsatz (#49)
- **Nutzer-Auftrag:** „Ja, umsetzen“.
- **Delegiert:** entwickler (opus), tester (sonnet), reviewer (opus).
- **Erledigt:** #49 gemergt: „kein passender Einsatz aktiv“ ist ein eigenes Ergebnis, keine Zusage; keine aiohttp-Zweitsendung; Dublettenprüfung vor dem Speichern.
- **Offen / Übergabe:** Nie gegen echtes FF Agent getestet. Redirect-Härtung (261017-reply-redirects) offen.
- **Für die nächste Session:** Eine Middleware je Request ersetzt die von HA (Redirect-Schutz); deshalb eigene Session in reply.py.

## 2026-12-30 – new-pr-95f36c – Zugriffstest Rückmelde-URL (#48)
- **Nutzer-Auftrag:** „einen Access Check einführen für alle URLs, die man von FF-Agent konfiguriert“.
- **Delegiert:** entwickler (opus), tester (sonnet), reviewer (opus).
- **Erledigt:** #48 gemergt: freiwillige Prüfung der Rückmelde-URL über /reject, bestanden nur bei „kein passender Einsatz aktiv“. Zwei Review-Runden (Doppelklick, Menü-Reihenfolge).
- **Offen / Übergabe:** Unbekannt, ob eine falsche UUID denselben Text liefert. TODO 261230-rueckmelde-ohne-einsatz. Nie gegen echtes FF Agent getestet.
- **Für die nächste Session:** PR 2 des Kalender-Plans ist noch nicht beauftragt.

## 2026-12-30 – claude/ff-agent-status-query-4561d2 – Sonderzeichen in der Kalender-Adresse
- **Nutzer-Auftrag:** Sonderzeichen umsetzen; Zugriffstest für alle FF-Agent-Adressen.
- **Delegiert:** entwickler, tester (sonnet), reviewer.
- **Erledigt:** rauchstefan/ha-ff-agent#47 gemergt.
- **Offen / Übergabe:** Rückmelde-URL nie testweise mit accept/reject aufrufen. Nutzer prüft im Browser, ob die URL ohne Aktion echte und falsche Kennung unterscheidet. PR 2 nicht beauftragt.

## 2026-12-30 – claude/ff-agent-status-query-4561d2 – Nur integrierte Anmeldung
- **Nutzer-Auftrag:** „Lass uns nur die integrierte authentifizierung anbieten“.
- **Delegiert:** entwickler, tester (sonnet), reviewer.
- **Erledigt:** rauchstefan/ha-ff-agent#46 gemergt (ein Adressfeld; Abruf weiter mit Basis-Authentifizierung).
- **Offen / Übergabe:** PR 2 (noch nicht beauftragt). Annahme K10 (Kodierung in der Adresse) ungeprüft.

## 2026-12-30 – claude/ff-agent-status-query-4561d2 – Kalenderabruf (PR 1)
- **Nutzer-Auftrag:** ADR 0004 annehmen und umsetzen.
- **Delegiert:** architekt, entwickler, tester, reviewer (Standardmodelle).
- **Erledigt:** rauchstefan/ha-ff-agent#44 (Abruf, Einrichtung, Reauth), Tester PASS, Reviewer freigegeben.
- **Offen / Übergabe:** PR 2, danach PR 3 nur nach Test einer Zusage in der App. Kein Release vor PR 2.
- **Für die nächste Session:** GitHub wendet `merge=union` nicht an; vor dem Merge `origin/main` lokal einmergen.

## 2026-12-30 – claude/ff-agent-status-query-4561d2 – Zusagestatus über iCal
- **Nutzer-Auftrag:** Rückmeldestatus abfragen; „Kalender einfach direkt in die Integration selbst einbinden“.
- **Delegiert:** nichts (Diagnose-Skript und Notizen, kein Integrationscode).
- **Erledigt:** `scripts/ical_probe.ps1`, erster echter Abruf in docs/recherche/261230-ical-feed.md.
- **Offen / Übergabe:** 261230-ical-zusagestatus wartet auf den Lauf nach einer Zusage in der App; danach architekt.
## 2026-12-30 12:45 – claude/github-google-search-visibility-cad28c – Projektseite
- **Nutzer-Auftrag:** Warum findet Google unser Repo nicht? Danach: „Ja, Seite anlegen“.
- **Delegiert:** entwickler (Standardmodell).
- **Erledigt:** Befund: kein GitHub-Schalter, das Repo ist nur nicht im Google-Index. Projektseite (rauchstefan/ha-ff-agent#45), GitHub Pages (Quelle GitHub Actions) aktiviert, Deploy grün, Seite und Sitemap liefern 200.
- **Offen / Übergabe:** Nutzer: Search Console anmelden. Homepage-Feld des Repos ist noch leer.
- **Für die nächste Session:** Bei neuen Funktionen auch `site/index.html` nachziehen.

## 2026-12-30 – claude/alarm-counter-reset-update-e0ccee – Issue #43 Zähler-Reset
- **Nutzer-Auftrag:** prüfen, ob die Zähler beim Update von a9e8635 auf 1.1.0 zurückgesetzt wurden; danach Issue schließen.
- **Delegiert:** keine Fach-Agenten; Lesezugriff auf die Instanz durch die Session „PC-Stefan HA“ (auf Wunsch des Nutzers).
- **Erledigt:** kein Reset belegbar (Speicherdatei und Recorder-Verlauf über zwei Updates hinweg unverändert, Speicherlogik seit a9e8635 gleich). rauchstefan/ha-ff-agent#43 als „not planned“ geschlossen.
- **Für die nächste Session:** Zähler gibt es erst seit 1.1.0 (Vorstände ab 27.12.) und beginnen bei 0. Ob alle übrigen Optionen ein Update überstehen, wurde nicht gesondert geprüft.

## 2026-12-28 – claude/homeassistant-integration-improvements-a23e23 – Release 1.1.0
- **Nutzer-Auftrag:** „Dann lass uns doch mal das Release 1.1 anstoßen“, Freigabe nach Test von 7053f4d: „Starte die Veröffentlichung“.
- **Delegiert:** entwickler (sonnet), tester, reviewer.
- **Erledigt:** #42 gemergt, Tag und GitHub-Release v1.1.0 (Latest).
- **Offen / Übergabe:** Beiträge (simon42, Reddit) aktualisiert der Nutzer. Kleine Reviewpunkte: CHANGELOG ohne Eintrag zu #41, Cloud-Adresse dort unter „Neu“.

## 2026-12-28 – claude/homeassistant-integration-improvements-a23e23 – Kategorien im Manifest
- **Nutzer-Auftrag:** Warnung der HACS-Prüfung klären und beheben.
- **Delegiert:** entwickler (sonnet, Einzeiler), tester, reviewer (sonnet).
- **Erledigt:** rauchstefan/ha-ff-agent#41 gemergt (`categories` in manifest.json), Warnung weg.
- **Offen / Übergabe:** nichts Neues; Nutzer testet den Stand 7053f4d.

## 2026-12-28 – claude/homeassistant-integration-improvements-a23e23 – Testfeedback umgesetzt
- **Nutzer-Auftrag:** Testfeedback (Probealarm als eigenes Ereignis, Entitäten ohne Termin nicht zeigen), Auslöse-Entscheidungen genau dokumentieren.
- **Delegiert:** architekt, entwickler, tester, reviewer (Standardmodelle). entwickler einmal durch Nutzungslimit unterbrochen und fortgesetzt.
- **Erledigt:** rauchstefan/ha-ff-agent#39 und #40 gemergt; Testliste auf Stand 7053f4d.
- **Offen / Übergabe:** Nutzer testet den neuen Stand; Release nur nach Freigabe.
- **Für die nächste Session:** Auslöser ohne Option `alarm_type`. In Bash-Aufrufen nie `cat > datei` ohne Eingabe (hängt).

## 2026-12-26 – claude/new-pr-95f36c – Dependabot-PR #29 mergen
- **Nutzer-Auftrag:** „Es gibt einen neuen PR“, danach „Ja, mergen“
- **Delegiert:** keine Agenten (einzeiliger Patch-Bump).
- **Erledigt:** rauchstefan/ha-ff-agent#29 `ruff` 0.17.7 → 0.17.8 per Squash gemergt (`2c29797`); alle 5 Checks waren grün.
- **Offen / Übergabe:** nichts.
- **Für die nächste Session:** Der geplante `Validate`-Lauf vom 2026-12-26 09:34 UTC scheiterte an „invalid hacs.json“; die späteren Läufe mit unveränderter Datei waren grün. Ursache ungeklärt.

---

<!-- Neue Einträge direkt unter dieser Zeile einfügen -->

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Wiederholschutz bei neuem Alarm
- **Nutzer-Auftrag:** Übersprungene Zusage beheben.
- **Delegiert:** entwickler, tester, reviewer (Standardmodelle). Review fand beim ersten Stand eine mögliche Doppelsendung, behoben.
- **Erledigt:** rauchstefan/ha-ff-agent#38 gemergt.
- **Offen / Übergabe:** Prüfungen des Nutzers in der echten Instanz; Release nur mit Freigabe, danach öffentliche Beiträge aktualisieren.

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Beispiel-Dashboard, Paket abgeschlossen
- **Nutzer-Auftrag:** PR 7/7.
- **Delegiert:** doku (mit sonnet statt haiku, wegen früherer Fehler in der Doku), reviewer.
- **Erledigt:** Dashboard in README de/en direkt auf main. Das Funktionspaket vom 2026-12-26 ist damit fertig.
- **Offen / Übergabe:** 261226-wiederholschutz-neuer-alarm (hoch) vor einem Release; Prüfungen des Nutzers in der echten Instanz; Release nur mit Freigabe.

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Zusagezähler
- **Nutzer-Auftrag:** Zähler zugesagter Einsätze (vor dem Dashboard); Absage nimmt zurück; kein inoffizieller Weg zum Zusagestatus.
- **Delegiert:** entwickler, tester, reviewer (Standardmodelle).
- **Erledigt:** rauchstefan/ha-ff-agent#37 gemergt.
- **Offen / Übergabe:** 261226-dashboard. 261226-wiederholschutz-neuer-alarm auf hoch gesetzt: Zusage zu neuem Alarm kann innerhalb von 10 s still übersprungen werden.

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Alarmzähler
- **Nutzer-Auftrag:** PR 6/7. Zähler auch je Jahr, Monat, Tag; nur echte Einsätze.
- **Delegiert:** entwickler, tester, reviewer (Standardmodelle). Kein architekt (klein, klar beschrieben), kein doku-Lauf.
- **Erledigt:** rauchstefan/ha-ff-agent#36 gemergt.
- **Offen / Übergabe:** Als Nächstes 261226-dashboard (7/7).

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Auswahl „Verkehrsmittel“
- **Nutzer-Auftrag:** PR 5/7. Entscheidungen: Auswahl fällt nie zurück, gilt überall.
- **Delegiert:** architekt, entwickler, tester, reviewer (Standardmodelle). Kein doku-Lauf.
- **Erledigt:** rauchstefan/ha-ff-agent#35 gemergt (2ecf229). Review-Fund behoben: Nach fehlgeschlagener Rückmeldung konnte die nächste als Wiederholung verschluckt werden.
- **Offen / Übergabe:** Als Nächstes 261226-alarmzaehler (6/7). Nutzer prüft bei einem Testalarm die zweite Zusage mit anderem Verkehrsmittel.

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Sensor „Alarmweg verbunden“
- **Nutzer-Auftrag:** PR 4/7 starten; Doku soll sagen, dass „Unbekannt“ bei eigener Adresse erwartet ist.
- **Delegiert:** architekt, entwickler, tester, reviewer (Standardmodelle). Kein doku-Lauf.
- **Erledigt:** rauchstefan/ha-ff-agent#34 gemergt (e0ec11b); README-Hinweis zur Diagnose direkt auf main.
- **Offen / Übergabe:** Als Nächstes 261017-zusage-standort-transport (5/7, Verkehrsmittel).

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Auslöser „Alarm eingegangen“
- **Nutzer-Auftrag:** PR 3/7 starten.
- **Delegiert:** researcher, architekt, entwickler, tester, reviewer (Standardmodelle). Kein doku-Lauf: README kam vom entwickler, der reviewer hat sie gegen den Code geprüft.
- **Erledigt:** rauchstefan/ha-ff-agent#33 gemergt (3980a52); drei README-Hinweise aus dem Review direkt auf main.
- **Offen / Übergabe:** Als Nächstes 261226-verbindungssensor. Nach dem Release Auslöser im Automations-Editor ansehen. Nicht behoben (Review, optional): leeres `target: {}` wird akzeptiert und startet nie.

## 2026-12-27 – claude/homeassistant-integration-improvements-a23e23 – Geplante Probealarme
- **Nutzer-Auftrag:** Zeitfenster-Erkennung für Probealarme, vor dem Auslöser; Test von Opus/Sonnet mit Aufwand low.
- **Delegiert:** architekt, entwickler (opus), tester, reviewer, doku. Laut Protokollen Opus 5.6, Sonnet 5.6, Haiku 5.5, alle low.
- **Erledigt:** rauchstefan/ha-ff-agent#32 gemergt (2e07e1a).
- **Offen / Übergabe:** Als Nächstes 261226-ausloeser. Nutzer prüft Dialoge und Erkennung in HA. Beim Release die öffentlichen Beiträge aktualisieren.

## 2026-12-26 – claude/homeassistant-integration-improvements-a23e23 – Blueprints (PR 2/7)
- **Nutzer-Auftrag:** Blueprints deutsch und englisch; Meldung durchbricht Lautlos nicht.
- **Delegiert:** architekt, entwickler, tester, reviewer, doku (Standardmodelle).
- **Erledigt:** rauchstefan/ha-ff-agent#31 gemergt (a9745e2). Nebenbei Fehler im README-Filter behoben (erster Alarm ging verloren).
- **Offen / Übergabe:** Als Nächstes 261226-ausloeser (zuerst Recherche). Nutzer prüft Import und Meldung am Handy.

## 2026-12-26 – claude/homeassistant-integration-improvements-a23e23 – Probealarm (PR 1/7)
- **Nutzer-Auftrag:** „Ja, starte PR 1“; Merge nach grüner CI bestätigt.
- **Delegiert:** architekt, entwickler, tester, reviewer, doku (Standardmodelle).
- **Erledigt:** rauchstefan/ha-ff-agent#30 gemergt (d095b01). Review-Finding (wartende Rückmeldung während des Probealarms) behoben.
- **Offen / Übergabe:** Als Nächstes 261226-blueprints. Blueprints mit `mode: restart`. Kein Release, kein Test in echter HA-Instanz.

## 2026-12-26 – claude/homeassistant-integration-improvements-a23e23 – Funktionspaket geplant
- **Nutzer-Auftrag:** „Alles von 1-7 klingt gut. Alles einplanen, separate PRs pro Feature bitte“
- **Delegiert:** nichts (nur Planung).
- **Erledigt:** Sieben Aufgaben in ai/TODO.md (sechs neu, Verkehrsmittel im bestehenden Eintrag).
- **Offen / Übergabe:** Umsetzung noch nicht begonnen; Start mit 261226-probealarm.
- **Für die nächste Session:** Features nacheinander (gemeinsame Dateien). GitHub-Issues wurden nicht angelegt.

## 2026-12-26 – claude/ha-ff-agent-seo-priority-141a45 – Forenbeitrag simon42 online
- **Nutzer-Auftrag:** Texte für Foren; Nutzer hat bei simon42 gepostet.
- **Erledigt:** Beitrag online: https://community.simon42.com/t/ff-agent-in-home-assistant-feuerwehr-alarm-schaltet-licht-und-mehr-marketplace-hacs/98737 (Showroom, 2026-12-26).
- **Offen / Übergabe:** TODO 261226-sichtbarkeit: Home-Assistant-Community (Anmeldung ging nicht), Reddit, Mail an den Anbieter und Meldung an Google liegen beim Nutzer. Suchbegriffe in 4 bis 6 Wochen prüfen. HomeSmartHome scheidet aus (Registrierung geschlossen).

## 2026-12-26 – claude/update-description-test-status – Teststand in der Doku
- **Nutzer-Auftrag:** Zusage, Absage und Alarmsensor sind live getestet; „ungetestet“-Hinweis anpassen.
- **Delegiert:** nichts (wenige Doku-Zeilen, selbst erledigt)
- **Erledigt:** README-Kopf (de/en), CHANGELOG [Unreleased], STATUS, TODO 261018-test-zusage-absage
- **Offen / Übergabe:** Randfälle und Annahmen (A7 u. a.) bleiben offen; der Text der
  GitHub-Releases (v1.0.0 und älter) nennt den alten Stand.

## 2026-12-26 – claude/ha-ff-agent-seo-priority-141a45 – Dependabot-Ausnahme
- **Nutzer-Auftrag:** „Ja, eintragen“
- **Delegiert:** nichts (vier Zeilen Konfiguration, Vorschlag des Reviewers).
- **Erledigt:** rauchstefan/ha-ff-agent#28: Dependabot ignoriert `habluetooth`.
- **Offen / Übergabe:** TODO 261226-habluetooth-pin.

## 2026-12-26 – claude/ha-ff-agent-seo-priority-141a45 – Rote Tests repariert
- **Nutzer-Auftrag:** „Ja, Tests reparieren“
- **Delegiert:** entwickler, tester, reviewer (Standardmodelle).
- **Erledigt:** rauchstefan/ha-ff-agent#27 gemergt: `habluetooth==7.1.2` gepinnt (10.0.0 entfernte `recover_adapter`, 782 Setup-Fehler). Tester PASS, Reviewer freigegeben.
- **Offen / Übergabe:** TODO 261226-habluetooth-pin.

## 2026-12-26 – claude/ha-ff-agent-seo-priority-141a45 – About, Topics, README für Sichtbarkeit
- **Nutzer-Auftrag:** „Bitte About, Topic und Readme anpassen.“ Dazu eine Rückmeldung an Google zur Falschaussage.
- **Delegiert:** nichts (kleine Doku-Änderung mit fertigen Texten aus der Recherche).
- **Erledigt:** README-Einleitung und HACS-Badge, About und Topics auf GitHub, Meldetext für Google im Chat, Archiv-Hinweis in CLAUDE.md (Archiv vom Nutzer gelöscht).
- **Offen / Übergabe:** TODO 261226-sichtbarkeit: Meldung und Forenbeiträge durch den Nutzer; Suchbegriffe in 4 bis 6 Wochen erneut prüfen.

## 2026-12-26 – claude/ha-ff-agent-seo-priority-141a45 – Google-Sichtbarkeit und zweites Projekt
- **Nutzer-Auftrag:** „Welche Art von SEO müssen wir machen?“ und „welches der beiden Repos zuerst entstanden ist. Wurde meine Idee von jemandem kopiert?“
- **Delegiert:** researcher (Standardmodell): SEO-Recherche. Repo-Vergleich selbst per gh/git (researcher hat keine Shell).
- **Erledigt:** Bericht docs/recherche/261226-google-sichtbarkeit.md. Unser Repo ist älter (angelegt 17.10. gegenüber 21.10.; erster Commit 16.10.). Codevergleich zeigt nur HA-Boilerplate, README ohne gleiche längere Zeile: kein Hinweis auf kopierten Code.
- **Offen / Übergabe:** TODO 261226-sichtbarkeit wartet auf den Nutzer.
- **Für die nächste Session:** Das Archiv-Repo ha-ff-agent-archiv liefert per API 404 (gelöscht oder umbenannt?). CLAUDE.md verweist noch darauf.

## 2026-12-26 – claude/main-status-open-prs-da6e31 – Stand prüfen, Dependabot-PR #26 mergen
- **Nutzer-Auftrag:** „Hol dir den aktuellen Stand von main, und prüfe offene Pullrequests“, danach „Ja, mergen“
- **Delegiert:** keine Agenten (einzeiliger Patch-Bump).
- **Erledigt:** #26 `ruff` 0.17.6 → 0.17.7 per Squash gemergt (`2ff28d6`); alle 5 Checks waren grün.
  Danach keine offenen PRs.
- **Offen / Übergabe:** nichts.

## 2026-11-04 – claude/neue-dependencies-8b7f44 – Dependabot-PRs #19, #20 und #21 mergen
- **Nutzer-Auftrag:** „Es gibt 3 neue Dependencies. Bitte prüfen und umsetzen“
- **Delegiert:** keine Agenten. Reine Patch-Bumps mit grüner CI (Ruff, Pytest, Hassfest, HACS,
  Repository visibility), Diffs und Release-Notes selbst geprüft; Vorgehen wie am 2026-10-25.
- **Erledigt:** per Squash gemergt:
  - #19 `home-assistant/actions/hassfest` cd6f363 → 86d4564 (SHA-Pin erhalten, nur Release-Tooling
    der Action geändert)
  - #20 `pytest-homeassistant-custom-component` 0.13.373 → 0.13.375 (HA 2026.10.4)
  - #21 `ruff` 0.17.1 → 0.17.3 (Bugfixes, keine neuen Default-Regeln); nach #20 per
    `@dependabot rebase` neu aufgesetzt, CI danach erneut grün.
  - Versionskommentar in `requirements_test.txt` auf 0.13.375 / HA 2026.10.4 nachgezogen.
- **Offen / Übergabe:** nichts.
- **Für die nächste Session:** Dependabot-PRs auf `requirements_test.txt` kollidieren
  untereinander (benachbarte Zeilen). Nach dem ersten Merge `@dependabot rebase` kommentieren und
  die neue CI abwarten (`gh pr checks <n> --watch`), statt selbst zu ändern.

## 2026-10-25 – main – Dependabot-PRs #17 und #18 mergen
- **Nutzer-Auftrag:** Offene PRs prüfen; danach beide per Squash mergen und den Kommentar in
  `requirements_test.txt` anpassen.
- **Delegiert:** keine Agenten. Reine Abhängigkeits-Bumps mit grüner CI (Ruff, Pytest, Hassfest,
  HACS, Repository visibility), Diffs selbst geprüft.
- **Erledigt:** #17 (`actions/setup-python` 7.0.0 → 7.1.0, SHA-Pin erhalten) und #18
  (`pytest-homeassistant-custom-component` 0.13.372 → 0.13.373, HA 2026.10.2) per Squash gemergt.
  Kommentar in `requirements_test.txt` auf 0.13.373 / HA 2026.10.2 aktualisiert.
- **Offen / Übergabe:** nichts.
- **Für die nächste Session:** Dependabot ändert den Versionskommentar in
  `requirements_test.txt` nicht mit; bei künftigen Bumps von Hand nachziehen.

## 2026-10-25 – main – README-Installation auf HACS-Suche umstellen
- **Nutzer-Auftrag:** Projektleiter-Auftrag nach Review-Kommentar von @frenck zu hacs/default#12188:
  Installationsabschnitt (de und en) soll mit der HACS-Suche beginnen, Custom Repository als
  Alternative.
- **Delegiert:** keine Agenten, Änderung direkt durch die Doku-Session.
- **Erledigt:**
  - README.md: Abschnitte „Installation“ und „Installing“ umgebaut (HACS-Suche zuerst, Button
    danach, Custom Repository als Alternative, Manuell als dritte Option).
  - Badge „HACS Custom“ auf „HACS Integration“, Ziel hacs.xyz.
  - Commit: d52c10a (die Doku-Session hatte kein Shell-Werkzeug; Commit und Push hat der
    Projektleiter nach Prüfung des Diffs übernommen).
- **Offen / Übergabe:** `tests/test_metadata.py` nicht ausgeführt (kein Python lokal), keine
  verbotenen Begriffe eingeführt (nur Diff geprüft).
- **Für die nächste Session:** Der HACS-Button öffnet `my.home-assistant.io/redirect/hacs_repository`.
  Ob er für Nutzer mit Default-Store direkt auf die Repo-Seite führt, ist nicht im Repo geprüft.

## 2026-10-18 – claude/readme-update-ha-anker-solix-2ea3b2 – Namen Dritter entfernt, TODO aufgeräumt
- **Nutzer-Auftrag:** „Entferne Firmenname, Personennamen und Adresse aus den öffentlichen
  Recherche-Dateien und räum die TODO-Liste auf.“
- **Delegiert:**
  - entwickler (Sonnet, zweimal): Herstellerwörter im Test base64-kodiert; der Test prüft
    jetzt auch docs/, ai/, CLAUDE.md, CONTRIBUTING.md und .claude/agents/.
  - reviewer (Opus): freigegeben.
  - Die Doku-Ersetzungen (wenige Zeilen) und das Umsortieren der TODO-Liste per
    Node-Skript habe ich selbst gemacht. Die Zahl der Einträge ist geprüft: 46 vorher und
    nachher.
- **Erledigt:** rauchstefan/ha-ff-agent#16 gemergt (14b32ba). Im aktuellen Stand gibt es
  keine Treffer mehr für Firma, Personen oder Adresse.
- **TODO-Liste:**
  - 11 offene Einträge, nach Priorität sortiert.
  - 261017-echter-test und 261017-hacs-default sind erledigt bzw. aufgegangen in
    261018-test-zusage-absage und 261018-release-1-0.
  - 261017-zusage-standort-transport: Teil 1 erledigt (#11), offen ist nur noch
    „Verkehrsmittel beim Zusagen wählen“.
- **Offen / Übergabe:** Die Git-Historie enthält die Angaben weiter, in den Commits bis
  dabe583. Sie zu entfernen hieße, die Historie umzuschreiben und force-zu-pushen. Das
  geht nur mit ausdrücklicher Freigabe des Nutzers, und Tags und Releases wären
  betroffen.
- **Für die nächste Session:** Neue Texte in docs/ und ai/ dürfen keine Namen Dritter
  enthalten, der Test `test_no_vendor_name_in_code_and_user_docs` schlägt sonst an.

## 2026-10-18 – claude/readme-update-ha-anker-solix-2ea3b2 – Release v1.0.0 und PR an hacs/default
- **Nutzer-Auftrag:** „Ich würde den Release 1.0.0 und den PR an hacs/default jetzt schon
  stellen, selbst ohne die Zusage Absage Tests. Mach das bitte jetzt“. Das ist die
  ausdrückliche Freigabe für Release und öffentlichen PR.
- **Vorher geklärt:**
  - Ein Brands-PR ist nicht möglich, da home-assistant/brands keine Custom-Integrationen
    mehr annimmt. Das Logo soll mit dem Marketplace ab HA 2026.11 kommen.
  - Recherche zum Marketplace: docs/recherche/261018-marketplace.md (researcher, Sonnet).
- **Delegiert:**
  - tester (Sonnet): PASS, 782 Tests.
  - reviewer (Opus): freigegeben. Die STATUS-Hinweise sind umgesetzt.
  - CHANGELOG [1.0.0] und README-Versionen habe ich selbst geschrieben (kleiner Umfang).
    Der reviewer hat sie geprüft.
- **Erledigt:**
  - rauchstefan/ha-ff-agent#15 gemergt (1b22692).
  - Validate/Tests auf main grün, danach Release v1.0.0 (Latest). So verlangt es die
    Vorlage von hacs/default.
  - Fork rauchstefan/default angelegt, Eintrag `rauchstefan/ha-ff-agent` per API
    eingefügt (alphabetisch zwischen `rany2/…` und `Raznor09/…`).
  - PR hacs/default#12188 gestellt, mit vollständig ausgefüllter Vorlage.
- **Offen / Übergabe:**
  - hacs/default#12188 wartet auf Review. Der Check „Editable PR“ verlangt, dass
    Maintainer-Edits erlaubt sind.
  - Kann-Hinweise des reviewers (CHANGELOG-Doku-Zeile, Bekannte Einschränkungen, „neueste
    Version“ statt v0.4.0 in der Fehlerbehebung) sind nicht umgesetzt.
- **Für die nächste Session:**
  - Ein Klon von hacs/default scheitert im Scratchpad an der Windows-Pfadlänge. Änderungen
    dort per GitHub-Contents-API machen (`gh api -X PUT … --input`).
  - Ab 1.0.0 gilt SemVer streng: Inkompatible Änderungen an Entitäten, Actions oder
    Optionen erfordern 2.0.0.

## 2026-10-18 – claude/readme-update-ha-anker-solix-2ea3b2 – HACS-Update-Dialog: Hash statt Version, Logo fehlt
- **Nutzer-Auftrag:** Im HACS-Update-Dialog fehlt das Logo, und die Version erscheint als
  Hash (7192103 → 36c857e) statt 0.4.0. Entscheidung des Nutzers: „mach zuerst 0.4.0
  regulär“. Danach, wenn alles abgeschlossen ist, 1.0.0 releasen und in den HACS-Store.
- **Ursachen (Recherche, im HACS-Code selbst nachgeprüft):**
  - Gibt es nur Pre-Releases, zeigt HACS den letzten Commit des Default-Branch.
  - Das Bild der Update-Entität kommt fest von `brands.home-assistant.io/_/ff_agent/icon.png`.
    Den lokalen `brand/`-Ordner liest HACS dafür nicht.
- **Delegiert:**
  - researcher (Sonnet): Recherche `docs/recherche/261018-hacs-update-dialog.md`.
  - entwickler (Sonnet): `hacs.json` `hide_default_branch` und Test.
  - doku (Haiku): README und CHANGELOG.
  - reviewer (Opus): freigegeben.
  - Die Review-Hinweise habe ich selbst umgesetzt. Erstens wertet HACS 2.x
    `hide_default_branch` nicht aus; geholfen hat das reguläre Release. Zweitens heißt die
    deutsche Bezeichnung „Erneut herunterladen“. Außerdem: Badge ohne `include_prereleases`.
- **Erledigt:**
  - v0.4.0 auf GitHub zum regulären Release (Latest) hochgestuft, Freigabe durch den Nutzer.
  - Release-Notes aktualisiert.
  - rauchstefan/ha-ff-agent#14 gemergt (4dd4153).
- **Offen / Übergabe:**
  - 261018-hacs-icon: Der Nutzer fragte, ob der Ordnername `ff_agent` stimmt. Antwort: ja, er
    muss der Domain entsprechen. Ob ein PR an home-assistant/brands gestellt wird, ist noch
    nicht entschieden.
  - 261018-release-1-0 ist neu.
- **Für die nächste Session:** Für Releases künftig reguläre Releases nutzen. Bei
  Pre-Releases zeigt HACS ohne Beta-Schalter Commit-Hashes.

## 2026-10-18 – claude/readme-update-ha-anker-solix-2ea3b2 – Pre-Release v0.4.0
- **Nutzer-Auftrag:** „update nochmal auf eine neue Vorabversion und gib diese frei“. Das
  ist die ausdrückliche Freigabe für Tag und GitHub-Release.
- **Delegiert:**
  - doku (Haiku, Standard) schrieb CHANGELOG [0.4.0], die README-Versionsangaben und die
    Release-Notes.
  - tester (Sonnet) meldete PASS: 782 Tests, alle 5 CI-Checks grün.
  - reviewer (Opus) meldete „freigegeben“ ohne blockierende Findings. Die zwei
    Formulierungs-Hinweise im englischen CHANGELOG sind übernommen.
- **Erledigt:**
  - Version 0.4.0 (Minor: neue Standortquelle) per rauchstefan/ha-ff-agent#13 gemergt
    (e05621a).
  - Tag `v0.4.0` und GitHub-Release als Vorabversion angelegt.
  - Bei den CHANGELOG-Vergleichslinks setzt [0.4.0] wie bisher auf `releases/tag`.
    [Unreleased] vergleicht `v0.4.0...HEAD`.
- **Offen / Übergabe:** 261018-test-zusage-absage bleibt offen (Test durch den Nutzer).
- **Für die nächste Session:** Auto-Merge ist im Repo ausgeschaltet. PRs nach grüner CI
  von Hand mergen.

## 2026-10-18 – claude/readme-update-ha-anker-solix-2ea3b2 – README nach Vorbild ha-anker-solix
- **Nutzer-Auftrag:** README-Update nach `thomluther/ha-anker-solix`: Badge-Leiste mit
  aktuellen Werten, Button zur direkten Installation in HACS; weitere Elemente nur nach
  Rückfrage. Der Nutzer hat alle Vorschläge gewählt (zusätzliche Badges, Hinweisboxen,
  Haftungsausschluss, Referenz-Links, Probleme melden, Mitmachen, Unterstützen mit
  Buy-me-a-coffee `https://buymeacoffee.com/rauchstefan`, Weiterführende Links).
- **Freigabe:** GitHub Discussions eingeschaltet (Repo-Einstellung), ausdrücklich vom
  Nutzer bestätigt.
- **Delegiert:** doku mit **Sonnet** statt Haiku (README mit 1200+ Zeilen, zweisprachig,
  viele Anker und Referenzen: zu fehleranfällig für Haiku/low). Kein reviewer, da reine
  Doku und kein Release.
- **Erledigt:** README.md (Badges, HACS-Button oben und in beiden Installationsabschnitten,
  `[!NOTE]`/`[!IMPORTANT]`/`[!WARNING]`-Boxen, Haftungsausschluss, vier neue Abschnitte je
  Sprache, Referenzdefinitionen am Ende), neue CONTRIBUTING.md. Grep auf Herstellernamen: 0.
- **Offen / Übergabe:** PR mergen, sobald CI grün ist. Badges nach dem Merge auf GitHub
  ansehen.
- **Nutzerentscheidung:** Kein Link zur FF-Agent-Website im README. Die Website-Zeile
  unter „Weiterführende Links“ wurde entfernt. Die technischen Beispiel-URLs zur Zusage in
  der Einrichtung bleiben stehen.
- **Für die nächste Session:** Die Badge-URLs stehen gesammelt am Ende von README.md. Das
  Tests-Badge hängt am Dateinamen `tests.yml`; wird der Workflow umbenannt, die URL mitziehen.

## 2026-10-18 – lokal-2026-10-18-standort-quelle – Standortquelle wählbar
- **Nutzer-Auftrag:** Das Feld „Standort-Entität“ ist seltsam; wählbar sein sollen die
  HA-Zuhause-Position oder selbst eingetragene Koordinaten. Rückfrage: Entität behalten,
  „allerdings als letzte Option“.
- **Delegiert:** entwickler (Sonnet), tester (Sonnet), reviewer (Opus), doku (Haiku);
  Standardmodelle, kein architekt (Design im Briefing vorgegeben, überschaubar).
- **Erledigt:** rauchstefan/ha-ff-agent#11: Option `location_source`
  (none/home/manual/entity), Folgeschritte `location_manual`/`location_entity` in Einrichtung
  und Options-Flow, Auflösung in `reply.py`, Diagnostics-Redaktion, 782 Tests, 100 %.
  Altbestand per Ableitung `configured_location_source` statt Migration. README, CHANGELOG
  `[Unreleased]`, `docs/architektur.md` angepasst. Tester PASS, reviewer freigegeben.
- **Offen / Übergabe:** Nicht in echter HA-Instanz getestet. Reviewer-Hinweise (nicht
  blockierend): Mixin-Typisierung für mypy, gelöschte Entität im Options-Flow ist Pflichtfeld.
  `docs/plaene/261017-beispiel-automationen.md` nennt noch „Standort-Entität“ (historischer
  Plan, bewusst unverändert).
- **Für die nächste Session:** Der Options-Flow ersetzt die Optionen nicht mehr als Ganzes,
  sondern nur die Standortschlüssel.

## 2026-10-18 – lokal-2026-10-18-v0-2-feedback – Neues Icon
- **Nutzer-Auftrag:** „Cooles Logo, das Home Assistant/HACS zeigt, mit FF oder FF-Agent;
  nicht das offizielle FF-Agent-Logo.“
- **Vorgehen:** Der Projektleiter hat drei Entwürfe als Skizze gezeigt; der Nutzer wählte
  Entwurf A (rot, Haus-Umriss, „FF“). Die echten Logos von Home Assistant und HACS sind
  bewusst nicht verwendet, sie sind Marken.
- **Delegiert:**
  - entwickler (Sonnet): Rendering per PowerShell/System.Drawing, ohne Downloads
  - reviewer mit `model: sonnet` und tester mit `model: haiku`: kleiner Diff ohne Python-Code
- **Erledigt:** PR rauchstefan/ha-ff-agent#10 per Squash gemergt (2b760c9):
  - `brand/icon.png` und `brand/icon@2x.png` neu
  - Quelle `docs/assets/logo.svg`
  - Logo in der README mit absoluter URL, damit es auch in HACS erscheint
  - CHANGELOG `[Unreleased]`
- **Offen:** Ob HA ohne `brand/logo.png` das Icon als Logo zeigt, ist ungeprüft. Fehlt es in
  der Integrationsansicht, eine Kopie als `logo.png` nachreichen. Das Icon ist noch in
  keinem Release.

## 2026-10-18 – lokal-2026-10-18-v0-2-feedback – Doku zweisprachig, Release v0.3.0
- **Nutzer-Auftrag:** „Doku auf GitHub sauber ziehen, Deutsch und Englisch, dann auf 0.3
  hochziehen und veröffentlichen.“
- **Nutzerentscheidungen:** README zweisprachig in einer Datei; v0.3.0 als Vorabversion.
- **Delegiert:**
  - doku mit `model: sonnet` statt Haiku, weil eine 650-Zeilen-README vollständig zu
    übersetzen und gegen den Code zu prüfen war; ohne Bash, der Projektleiter hat
    committet
  - entwickler (Sonnet) für die Release-Vorbereitung
  - reviewer (Opus) und tester mit `model: haiku` parallel; der Tester musste nur
    CI-Ergebnisse und Release-Artefakte prüfen, es gab keine Code-Änderung
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent#9 per Squash gemergt (619a53e), Pre-Release v0.3.0:
    https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.3.0
  - Review-Hinweise (volle Menü-Labels, Platzhalter statt `event.ff_agent_alarm` im
    Recorder-Beispiel, Einleitung im CHANGELOG) hat der Projektleiter selbst eingearbeitet;
    es waren reine Doku-Kleinigkeiten.
- **Offen / Übergabe:** Gegenprobe des Nutzers in der echten Instanz. Die
  `docs-*`-Marker der Quality Scale stehen nur im deutschen Teil der README; das ist
  unschädlich.
- **Für die nächste Session:** Release-Notes = Abschnitt `[0.3.0]` aus dem CHANGELOG. Er
  hat DE oben und EN unter `### English`; neue Einträge in beiden Sprachen pflegen.

## 2026-10-18 – lokal-2026-10-18-v0-2-feedback – Rückmeldungen des Nutzers zu v0.2.0
- **Nutzer-Auftrag:** Erst Themen als TODOs sammeln, dann „starte jetzt mit der
  Implementation der ToDos“.
- **Delegiert:**
  - architekt (Opus) für den Plan `docs/plaene/261018-v0-2-feedback.md`; er hatte kein
    Bash, der Projektleiter hat committet
  - entwickler (Sonnet) für die Umsetzung, danach entwickler mit `model: sonnet` explizit
    für die Textkorrekturen aus dem Review
  - tester (Sonnet) und reviewer (Opus) parallel; beide brachen an einem API-Limit ab und
    wurden per SendMessage fortgesetzt
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent#8 per Squash gemergt (24d4f43). tester PASS, reviewer
    freigegeben, CI grün.
  - Sechs TODOs erledigt, `261018-reihenfolge-zusage` verworfen: Der Nutzer will die
    Namen behalten, und HA sortiert die Geräteseite alphabetisch nach Namen.
  - Leere Menütexte nach dem Update: Ursache war der Browser-Cache (Strg+F5 half), kein
    Code-Fehler. Der Hinweis steht jetzt in README und CHANGELOG.
- **Nutzerentscheidungen:**
  - Button-Namen bleiben „Zusagen“/„Absagen“.
  - Reset-Button heißt „Alarm zurücksetzen“ und darf vorne stehen.
  - Standort im Setup wie in den Optionen, nur person/device_tracker, ohne Zonen.
- **Offen / Übergabe:** Nicht in echter HA-Instanz geprüft. Offen ist vor allem, ob der
  alte Geräte-Link verschwindet. Kein Release, ein Versionssprung braucht die Freigabe des
  Nutzers.
- **Für die nächste Session:** Der Worktree-Branch `claude/v0-2-0-reconfig-adjustments-99f09e`
  steht auf `main`; `ai/`-Commits gehen per `git push origin HEAD:main`.

## 2026-10-18 – lokal-2026-10-16-hacs-recherche – Release v0.2.0 (Vorabversion)
- **Nutzer-Aufträge:**
  - „Bereite ein Release v0.2.0 als Vorabversion vor.“
  - Hersteller: neutraler Eintrag (Rückfrage).
  - „Go: Lege Tag und GitHub-Release v0.2.0 als Pre-Release auf dabe583 an.“
- **Delegiert:** entwickler (Sonnet) für den Release-PR, tester (Sonnet) und reviewer (Opus)
  parallel.
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent#7 per Squash gemergt (dabe583):
    - `MANUFACTURER = "ha-ff-agent (inoffiziell)"`
    - Version 0.2.0
    - CHANGELOG `[0.2.0]`
    - README und Testanleitung
    - Test: kein Herstellername in Code und Nutzerdoku
    - Test: Manifest-Version = oberste CHANGELOG-Version
    - Regel in CLAUDE.md
  - tester PASS, reviewer freigegeben. Seine Text-Hinweise hat der Projektleiter direkt
    auf dem Branch korrigiert: Reichweite der Firmennamen-Aussage, Einschränkungen,
    Update-Hinweis, „Vorabversionen“.
  - **Pre-Release v0.2.0** auf dabe583 angelegt; die Release-Notes stammen aus dem
    CHANGELOG plus Installationshinweis.
- **Offen / Übergabe:**
  - 261018-recherche-namen (Entscheidung des Nutzers)
  - Ergebnisse des echten Tests (Rückmeldeliste)
  - 261018-ntfy-feinschliff, 261018-configflow-aufteilen, 261017-zusage-standort-transport,
    261017-quality-todos, 261017-hacs-default

## 2026-10-18 – lokal-2026-10-16-hacs-recherche – Merge von #4 und #6
- **Nutzer-Auftrag:** „Ich bin mit dem Testen fertig. Merge #4 und #6.“
- **Erledigt:**
  - #4 per Squash nach main (5696f51).
  - Die Base von #6 auf main umgestellt. Danach gab es Konflikte, weil #4 als Squash
    gemergt war und #6 dieselben Änderungen als Einzelcommits trug.
  - Gelöst durch Merge von origin/main in den Branch von #6, mit der Fassung von #6 in
    den vier Konfliktdateien (CHANGELOG, de.json, en.json, test_metadata.py).
  - Geprüft: Gegenüber dem freigegebenen Stand f3fa723 ändern sich nur `ai/`-Dateien.
  - CI grün, #6 per Squash gemergt (dddc3f9), beide Branches gelöscht, main grün.
- **Lernpunkt:** Gestapelte PRs, die einzeln per Squash gemergt werden, erzeugen beim
  zweiten PR Konflikte. Künftig entweder den unteren PR mergen und den oberen sofort
  rebasen lassen, oder gestapelte Arbeit in einem PR bündeln.
- **Offen / Übergabe:**
  - Ergebnisse des echten Tests des Nutzers (Rückmeldeliste) stehen noch aus und gehören
    in ADR 0002/0003.
  - Ein Release v0.2.0 nur mit Freigabe.
  - Folge-TODOs: 261018-ntfy-feinschliff, 261018-configflow-aufteilen,
    261017-geraeteinfo-hersteller, 261017-zusage-standort-transport.

## 2026-10-18 – lokal-2026-10-16-hacs-recherche – Wählbare Alarmquelle (ADR 0003), Gate für #4 und #6
- **Nutzer-Aufträge:**
  - „bitte 1 und 2 umsetzen, und dem Nutzer die Wahl geben“ (Nabu Casa und ntfy).
  - Flow: Nabu Casa als empfohlen darstellen, nicht erzwingen; bei „Nein“ zu ntfy; je Weg
    ein Einrichtungsdialog Schritt für Schritt.
  - „Trotzdem fortfahren“ behalten, ntfy per GET `/trigger`.
  - Merge erst, wenn sein Test fertig ist.
- **Delegiert:**
  - architekt (Opus): ADR 0003 und Plan, zwei Runden
  - entwickler mit **Opus statt Sonnet**: viele Flow-Verzweigungen, Migration und der
    heikle Laufzeitfilter für eine fremde Entität
  - tester (Sonnet) und reviewer (Opus) für #4 und #6
  - zwei Runden Nacharbeit, Nachprüfung durch den reviewer
  - Beide Prüfer liefen nach einem API-Limit per SendMessage weiter.
- **Erledigt:**
  - ADR 0003 angenommen, Plan docs/plaene/261017-alarmquelle-ntfy.md.
  - PR rauchstefan/ha-ff-agent#5: `docs/` von ruff ausgenommen, weil Python-Beispiele in
    Plänen main zweimal rot gemacht hatten.
  - PR rauchstefan/ha-ff-agent#6 (Base #4), Stand f3fa723:
    - Einstiegsfrage Cloud ja/nein, geführte Dialoge, ntfy über die Core-Integration
    - Migration 1.1 → 1.2
    - Selbstheilung bei neuem ntfy-Abo
    - `reconfigure_successful_local`
    - 642 Tests, Abdeckung 100 %
  - #4 und #6: tester PASS, reviewer freigegeben. **Nicht gemergt**, wartet auf das Okay
    des Nutzers.
  - Neue TODOs: 261018-ntfy-feinschliff, 261018-configflow-aufteilen.
- **Hinweise:**
  - Der tester hat HA-Wheels von PyPI per curl geladen und nur die
    `translations/de.json` der ntfy-Integration gelesen, nichts ausgeführt. Damit hat er
    die deutschen Labels geprüft; Ergebnis: „Dienst-URL“ statt „Dienstadresse“.
  - Der entwickler hat für #6 einmal node lokal zur Prüfung der Übersetzungen genutzt;
    in der Nacharbeit nicht mehr.
- **Offen / Übergabe:**
  - Merge-Reihenfolge nach dem Okay: #4 → main, Base von #6 auf main umstellen, #6 mergen
    (Squash).
  - Danach ist ein Release-Kandidat möglich (v0.2.0), nur mit Freigabe des Nutzers.
  - Der echte Test des Nutzers läuft noch.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – Erste Findings aus dem echten Test
- **Nutzer:**
  - Installation über HACS auf der eigenen Instanz ist erledigt.
  - Finding: Der Fundort der Rückmelde-URL ist falsch beschrieben.
  - „Ich möchte, dass die Implementationen erstmal warten, bis ich fertig bin mit testen.“
  - Feature-Wünsche: Standort aus Home Assistant für die Zusage, Verkehrsmittel beim
    Zusagen wählbar.
- **Delegiert:** entwickler (Sonnet) für den Bugfix. Er war fertig, bevor die Bitte zu
  warten kam.
- **Erledigt:**
  - Recherche 3.7: Fundort „Weblinks für Einsatzmeldung“; die offiziellen Hinweise von
    FF Agent klären A8 und A9 (`transport` CAR/FEET/BICYCLE, Standard CAR).
  - PR rauchstefan/ha-ff-agent#4 (Fundort plus Verkehrsmittel), CI grün, **geparkt**,
    nicht gemergt.
  - Neues TODO 261017-zusage-standort-transport.
- **Offen / Übergabe:**
  - Erst nach dem Signal des Nutzers weiter: tester und reviewer für #4, Merge, dann die
    Feature-Planung.
  - Zugriff auf HA per MCP oder SSH bleibt zurückgestellt.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – Veröffentlichung und Release v0.1.0
- **Nutzer-Auftrag:** „Ich schlage vor, wir schalten es öffentlich und machen die komplette
  Installation einmal durch“
- **Nutzerentscheidungen (per Rückfrage):**
  - Historie umschreiben
  - Repo öffentlich machen
  - v0.1.0 als Pre-Release
  - Nachdem klar war, dass geschlossene PRs die private Mailadresse weiter zeigen
    (`.patch`), entschied der Nutzer: **neues sauberes Repo**, altes Repo wird Archiv.
- **Prüfung vor der Veröffentlichung (Projektleiter):** komplette Git-Historie gescannt.
  - Keine echten UUIDs, Tokens, Koordinaten oder Benutzernamen.
  - Funde: die private Hotmail-Adresse als Commit-Autor in 84 Commits; in einer
    Recherche-Datei die E-Mail-Adresse und eine Kontozuordnung eines Dritten
    (Homey-Entwickler).
- **Erledigt:**
  - Sicherung (Git-Bundle im Scratchpad)
  - `main` per `git filter-branch` umgeschrieben (Autor/Committer auf noreply,
    Drittdaten aus allen Versionen entfernt) und geprüft: 35 Commits, 0 Treffer,
    Dateistand identisch
  - altes Repo umbenannt in `ha-ff-agent-archiv` (privat); neues Repo `ha-ff-agent`
    angelegt, zuerst privat gepusht und geprüft, dann öffentlich mit Beschreibung,
    Topics und Issues
  - lokale `git config user.email` auf noreply gesetzt; Regel in CLAUDE.md
  - PR-Verweise in ai/ und docs/ auf `ha-ff-agent-archiv#N` umgestellt
  - HACS-Validierung erstmals gelaufen: alle 9 Checks bestanden, kein `ignore`
  - Cron täglich (PR rauchstefan/ha-ff-agent#2, nur CI-Zeile, ohne tester/reviewer)
  - CHANGELOG.md, Release **v0.1.0 als Pre-Release** auf grünem Commit
  - README und Testanleitung auf HACS-Installation umgestellt
- **Abweichung vom Standard-Release-Ablauf:** Kein eigener tester- oder reviewer-Lauf für
  das Release. Alle enthaltenen Änderungen hatten das Gate je PR bereits durchlaufen, die
  CI auf dem Release-Commit war grün, das Release ist als Vorabversion markiert, und der
  Nutzer hat es ausdrücklich freigegeben.
- **Offen / Übergabe:**
  - 261017-echter-test: Der Nutzer installiert über HACS und testet nach
    docs/plaene/261017-echter-test-anleitung.md.
  - 261017-dependabot-hassfest (PR rauchstefan/ha-ff-agent#1)
  - 261017-hacs-default
- **Für die nächste Session:**
  - Die Git-Sicherung liegt nur im temporären Scratchpad. Die dauerhafte Sicherung der
    alten Historie ist das Archiv-Repo.
  - Lokale `refs/original/` von filter-branch sind entfernt. Der Remote `archiv` zeigt auf das private Archiv-Repo; nie mit `--all` oder `--mirror` nach `origin` pushen.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – Freigabe echter Test, Anleitung
- **Nutzer-Auftrag:** „Ich gebe den echten Test frei. Gib mir die
  Schritt-für-Schritt-Anleitung für Installation, Webhook und Testalarm.“
- **Delegiert:** nichts. Die Anleitung hat der Projektleiter aus README, Übersetzungen
  und diagnostics.py zusammengestellt.
- **Erledigt:** docs/plaene/261017-echter-test-anleitung.md mit folgenden Teilen:
  - Vorbereitung (Backup, Version, Erreichbarkeit, Empfänger des Testalarms)
  - manuelle Installation
  - Feldwerte für FF Agent, inklusive Dummy-Header zur Messung von A12
  - Messungen A–C
  - Aufräumen
  - Rückmeldeliste mit Diagnose-Schlüsseln je Annahme
- **Offen / Übergabe:**
  - 261017-echter-test wartet auf die Rückmeldeliste des Nutzers.
  - Danach Annahmen in ADR 0002 und architektur.md eintragen und Folge-TODOs anlegen
    (Redirects, Token-Standard, Einsatzdetails).
- **Für die nächste Session:** Claude führt den Test nicht selbst aus und hat keinen
  Zugriff auf FF Agent oder die HA-Instanz. Ausgewertet werden nur die Angaben des
  Nutzers bzw. redigierte Diagnose-Dateien.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – MVP PR 6 (Doku und Qualität), MVP fertig
- **Nutzer-Auftrag:** „Ja, starte mit PR 6 (Doku und Qualitätsabschluss).“
- **Delegiert:**
  - entwickler (Sonnet): Datenschutztest über den ganzen Lebenszyklus
  - doku mit **Sonnet statt Haiku**: Das README enthält sicherheitsrelevante
    Einrichtungsschritte und musste fachlich exakt sein.
  - tester (Sonnet) und reviewer (Opus) parallel
  - danach eine neue reviewer-Nachprüfung, weil die erste Instanz ihren Bericht nicht
    zugestellt hat
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent-archiv#7 per Squash gemergt (fa6a52d). Damit ist das MVP
    fertig.
  - reviewer im ersten Durchlauf **nicht freigegeben**: docs/quality-scale.md stammte
    aus dem Gedächtnis und war falsch (`docs-triggers`/`docs-conditions` gehören zu
    Bronze, `common-modules` hat keine Ausnahme, Gold- und Platin-Regeln fehlten).
  - Korrigiert nach der offiziellen Liste (54 Regeln). Der Projektleiter hat sie selbst
    per WebFetch geprüft.
  - README-Warnungen geschärft (Logs, Header-Reihenfolge). Nachprüfung: freigegeben.
- **Lernpunkt:** Agenten ohne Webzugriff (doku) dürfen Regellisten oder API-Fakten nicht
  aus dem Gedächtnis schreiben. Solche Inhalte vorab vom researcher holen lassen oder vom
  reviewer mit WebFetch prüfen lassen.
- **Offen / Übergabe:**
  - 261017-echter-test (Freigabe des Nutzers nötig)
  - 261016-repo-oeffentlich (Entscheidung des Nutzers)
  - 261017-reply-redirects
  - 261017-quality-todos
  - 261017-token-default
  - 261017-einsatzdetails
  - Ein Release (Tag 0.1.0) nur mit Freigabe.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – MVP PR 5 (Options Flow und Reconfigure)
- **Nutzer-Auftrag:** „Ja, starte mit PR 5 (Options Flow und Reconfigure).“
- **Delegiert:**
  - entwickler (Sonnet): Umsetzung und Härtung
  - tester (Sonnet) und reviewer (Opus) parallel
  - Standardmodelle
- **Entscheidung des Projektleiters:** Ein Reload behält einen laufenden Alarm nicht. Der
  Zustand bleibt flüchtig, der Options-Text weist darauf hin.
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent-archiv#6 per Squash gemergt (348428a), 478 Tests, Abdeckung 100 %
  - tester: PASS; reviewer: freigegeben, ohne „Sollte“-Punkte
  - Härtung: Reload wird vor dem Löschen des alten Cloudhooks geplant; Repair-Issue fällt
    beim neuen Zugang weg
  - 261017-reply-test-k5 mit erledigt
  - Beispiel-Automationen gesichert in docs/plaene/261017-beispiel-automationen.md (stand
    vorher nur im Agentenbericht)
- **Hinweis:**
  - Der entwickler hatte ruff einmal lokal über ein npm-Paket von Astral ausgeführt (Skript
    im Temp-Ordner, nicht im Repo).
  - Danach die Vorgabe gemacht: keine lokalen npm- oder pip-Ausführungen, ruff läuft in
    der CI.
- **Offen / Übergabe:**
  - nächster Schritt 261017-mvp-6-doku-qualitaet (Agent `doku`)
  - danach der echte Test und Release-Vorbereitung, beides nur mit Nutzerfreigabe

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – MVP PR 4 (Zusage/Absage)
- **Nutzer-Auftrag:** „Ja, starte mit PR 4 (Rückmeldung: Zusage/Absage).“
- **Delegiert:**
  - entwickler (Sonnet): Umsetzung und zwei Nacharbeitsrunden
  - tester (Sonnet) und reviewer (Opus) parallel, danach eine gezielte Nachprüfung durch
    den reviewer
  - Standardmodelle
- **Unterbrechung:** Ein API-Limit hat den entwickler mitten in der Arbeit gestoppt. Seine
  uncommitteten Änderungen blieben im Arbeitsverzeichnis, und er hat nach dem Reset per
  SendMessage mit Kontext weitergemacht.
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent-archiv#5 per Squash gemergt (bba8b34), 404 Tests, Abdeckung 100 %.
  - Der reviewer hatte im ersten Durchlauf **nicht freigegeben**, wegen B1: Der
    Wiederholungsschutz merkte sich den Erfolg je Aktion, deshalb wurde bei „Zusagen →
    Absagen → Zusagen“ die dritte Rückmeldung still verschluckt. Behoben: Es zählt nur
    noch der letzte Erfolg; Plan korrigiert. Nachprüfung: freigegeben.
  - Transport in der Action als `car` (übersetzbar, hassfest-konform), Abbildung auf
    `CAR` für FF Agent.
- **Erkenntnis:** HA nutzt seit 2026.9 `probatio`, voluptuous ist nicht mehr installiert.
  `homeassistant/__init__.py` setzt per `probatio.compat.install_as_voluptuous()` einen
  Alias, deshalb funktioniert `import voluptuous as vol` für Custom-Integrationen weiter
  (Blog der HA-Entwickler vom 30.09.2026). Nachgetragen in docs/architektur.md.
- **Offen / Übergabe:**
  - nächster Schritt 261017-mvp-5-options-reconfigure
  - neu: 261017-reply-redirects, 261017-reply-test-k5
  - der echte Test steht weiter aus

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – MVP PR 3 (Alarm-Logik und Entitäten)
- **Nutzer-Auftrag:** „Starte mit PR 3 (Alarm-Logik und Entitäten). Den echten Test machen
  wir später.“
- **Delegiert:**
  - entwickler (Sonnet): Umsetzung und Nacharbeit
  - tester (Sonnet) und reviewer (Opus) parallel
  - Standardmodelle
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent-archiv#4 per Squash gemergt (22a7c4c), 270 Tests, Abdeckung 100 %
  - tester: PASS, 9 Szenario-Tests ergänzt; reviewer: freigegeben
  - Nacharbeit:
    - Uhr-Rücksprung zählt als neuer Alarm
    - Manager wird erst nach dem Lesen des Bodys geholt (Reload-Fenster)
    - Restore ohne Zeitzone wird ignoriert
    - Pflichtfilter der Beispiel-Automation per Test belegt
  - docs/architektur.md: Fallstricke zu Event-Automation, Reload und Uhrzeit
- **Offen / Übergabe:**
  - nächster Schritt 261017-mvp-4-rueckmeldung
  - für PR 5: Hinweise zum Options-Schema und zum Reload-Verhalten
  - für PR 6: Beispiel-Automation mit Filtern
  - der echte Test steht weiter aus (Nutzer: „später“)
- **Für die nächste Session:** In HA 2026.10 wirft `device_registry.async_get_device` in den
  Tests einen Fehler; stattdessen `async_get_device_by_identifier` verwenden.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – Python-Ziel und MVP PR 2 (Webhook)
- **Nutzer-Auftrag:** „Kläre zuerst die Python-Mindestversion (261017-python-target),
  dann PR 2.“
- **Python-Ziel:** Ohne Code erledigt. Laut PyPI verlangt HA ab 2026.3.0
  Python ≥ 3.14.2. Das passt zu ruff `py314` und ist in docs/architektur.md vermerkt.
- **Delegiert:**
  - entwickler (Sonnet): Umsetzung und Nacharbeit
  - tester (Sonnet) und reviewer (Opus) parallel
  - Standardmodelle
- **Erledigt:**
  - PR rauchstefan/ha-ff-agent-archiv#3 per Squash gemergt (bb533a8)
  - tester: PASS, 14 Randfall-Tests ergänzt; reviewer: freigegeben
  - Nacharbeit: persistentes Repair-Issue, Content-Type nur als Medientyp, Diagnostics
    bei nicht geladenem Eintrag
  - Doku zu den Punkten K2 und K6 im ADR bzw. Plan
  - 215 Tests, Abdeckung 100 %
- **Panne:**
  - Der Doku-Commit des Projektleiters ist auf dem Feature-Branch gelandet, weil der
    entwickler ihn im gemeinsamen Arbeitsverzeichnis ausgecheckt hatte.
  - Folgen: keine, der Commit kam per Squash nach main.
  - Fallstrick in CLAUDE.md ergänzt.
- **Offen / Übergabe:**
  - nächster Schritt 261017-mvp-3-alarm-entitaeten
  - erster echter Test (Anleitung im PR-3-Bericht des entwicklers, siehe PR-Beschreibung)
    nur mit Nutzerfreigabe
  - für PR 5: Repair-Issue beim Setup löschen, wenn `require_token` aus ist
- **Für die nächste Session:** HA Core loggt die Webhook-ID selbst auf DEBUG/INFO/WARNING.
  Das muss in PR 6 in die Nutzerdoku (Debug-Logs von webhook und http nicht teilen).

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – MVP PR 1 (Config Flow)
- **Nutzer-Auftrag:** „ADR 0002 ist freigegeben. Starte mit PR 1 (Config Flow).“
- **Delegiert:**
  - entwickler (Sonnet): Umsetzung und Nacharbeit
  - tester (Sonnet) und reviewer (Opus) parallel
  - alle mit Standardmodell
- **Erledigt:**
  - ADR 0002 auf „angenommen“ gesetzt.
  - PR rauchstefan/ha-ff-agent-archiv#2 per Squash gemergt (0fb459a). tester: PASS (30 Tests
    ergänzt), reviewer: freigegeben.
  - Nacharbeit nach dem Review:
    - Cloudhook-Fehler abgefangen
    - Übersetzung `already_in_progress`
    - Host-Härtung (ASCII, LDH)
    - Fallback bei leerem Namen
    - Vertragstest gegen die echte Cloud-API (per `ast`)
    - Coverage-Gate 95 % (gemessen 100 %)
- **Offen / Übergabe:**
  - nächster Schritt 261017-mvp-2-webhook
  - neu: 261017-python-target (ruff `py314` gegenüber HA-Mindestversion 2026.3)
- **Für die nächste Session:**
  - `homeassistant.components.cloud` lässt sich in der CI nicht importieren (turbojpeg).
    Tests nutzen deshalb `tests/common.py::patch_cloud`.
  - ruff formatiert auch Python-Blöcke in Markdown-Dateien.

## 2026-10-17 – lokal-2026-10-16-hacs-recherche – ADR 0002 Integrationsweg
- **Nutzer-Auftrag:** Screenshots der Rückmelde-URLs und des Dialogs „Webhook hinzufügen“
  (generischer Webhook).
- **Delegiert:** architekt (Opus, Standard). Er hat in einer zweiten Runde die
  Webhook-Dialogfakten eingearbeitet.
- **Erledigt:**
  - Rückmelde-URLs geschwärzt dokumentiert (9c4a66e)
  - ADR 0002 (vorgeschlagen) und Plan docs/plaene/261017-mvp-alarm-zusage.md mit 6 PRs
  - docs/architektur.md aktualisiert
  - TODOs 261017-mvp-1 bis -6, token-default und einsatzdetails angelegt
- **Kernentscheidungen:**
  - Alarm kommt per persönlichem Webhook an einen HA-Webhook (Cloudhook, falls vorhanden)
  - Zusage und Absage per GET auf die persönliche Rückmelde-URL; nur UUID und Host werden
    gespeichert
  - `cloud_push`, `service`
  - ein Config-Eintrag pro Person
  - Zusatz-Token im Header optional
- **Datenschutz:** Die Screenshots des Nutzers enthielten eine echte Rückmelde-UUID, Koordinaten
  und einen vom Browser automatisch eingesetzten Benutzernamen. Nichts davon ist im Repo; per
  grep geprüft.
- **Offen / Übergabe:**
  - Die Freigabe des ADR durch den Nutzer und die Fragen in ADR 0002 stehen aus
    (Annahmen A3–A13).
  - Echte Tests in der HA-Instanz nur mit Freigabe.

## 2026-10-16 – lokal-2026-10-16-hacs-recherche – Vertiefung Webhook und Zusage
- **Nutzer-Auftrag:** Antworten des Nutzers, siehe docs/projekt-brief.md:
  - Admin, aber die Integration ist für Einsatzkräfte gedacht
  - PRO-Lizenz mit Gateway
  - persönliche Webhooks vorhanden
  - MVP: Alarm, Zusage, Einsatzdetails
  - Hersteller ist angefragt
- **Delegiert:** researcher (Sonnet, Standard).
- **Erledigt:** docs/recherche/261016-ffagent-webhook-zusage.md.
  - Persönliche Webhooks sind öffentlich nicht dokumentiert.
  - Für die Zusage wurde kein Endpunkt gefunden.
  - Neu gefunden: ein persönlicher iCal-Feed (Einsatzverlauf) und ein öffentliches
    Homepage-Widget der Einheit.
- **Offen / Übergabe:**
  - Das ADR zum Integrationsweg ist bewusst zurückgestellt, bis die Web-UI-Fragen
    (Abschnitt 6 des Dokuments) und die Antwort des Herstellers vorliegen.
  - TODO 261016-ffagent-klaerung bleibt in Arbeit.
- **Für die nächste Session:** Den Homey-Bundle herunterladen oder App-Verkehr mitschneiden
  nur nach ausdrücklicher Nutzerfreigabe.

## 2026-10-16 – lokal-2026-10-16-hacs-recherche – Recherche FF-Agent-Schnittstellen
- **Nutzer-Auftrag:** „Starte die Recherche zu den FF-Agent-Schnittstellen (API, Webhooks,
  Alarmformate).“
- **Delegiert:** researcher (Sonnet, Standard).
- **Erledigt:**
  - docs/recherche/261016-ffagent-schnittstellen.md
  - Der researcher konnte die Hersteller-PDFs nicht lesen. Der Projektleiter hat sie über
    WebFetch geladen, mit dem Read-Tool gelesen und als Abschnitt 0 nachgetragen.
  - Kenntnisstand in docs/architektur.md übernommen.
- **Ergebnis:**
  - Die WebAPI ist nur eingehend und für Admins der Einheit.
  - Instant Commands (2019) haben keinen Alarm-Auslöser und keine HTTP-Aktion.
  - Eine ausgehende Schnittstelle zu HA ist öffentlich nicht dokumentiert. Es gibt Hinweise
    auf einen Webhook (Homey) und einen Reiter „Fireboard-API“.
- **Offen / Übergabe:** 261016-ffagent-klaerung wartet auf Antworten des Nutzers.
- **Für die nächste Session:** PDFs lassen sich mit WebFetch laden (die Datei landet in
  tool-results) und dann mit dem Read-Tool ohne `pages`-Parameter lesen. pdftoppm fehlt.

## 2026-10-16 – lokal-2026-10-16-hacs-recherche – HACS-Grundgerüst + CI
- **Nutzer-Auftrag:** „Repo bleibt vorerst privat. Bau zuerst das HACS-Grundgerüst mit CI.“
- **Delegiert:** entwickler (Sonnet), dann tester (Sonnet) und reviewer (Opus) parallel,
  danach Review-Nacharbeit durch den entwickler. Alle mit Standardmodell.
- **Erledigt:** PR rauchstefan/ha-ff-agent-archiv#1 per Squash gemergt (1d9ac86). tester: PASS,
  reviewer: freigegeben, CI grün, der HACS-Job wird wegen des privaten Repos
  übersprungen.
- **Annahmen des Projektleiters:**
  - HA-Mindestversion 2026.3.0 wegen des `brand/`-Ordners
  - `iot_class: cloud_polling` vorläufig
  - `single_config_entry`
  - Config-Flow ohne Felder
  - Platzhalter-Icon statt FF-Agent-Logo
- **Eigene Korrektur:** Der entwickler hatte `hacs/action` auf das Release 22.5.0 von 2022
  gepinnt. Der Projektleiter hat auf die SHA von `main` (2026-06-08) umgestellt, sonst
  liefen veraltete HACS-Checks.
- **Offen / Übergabe:** 261016-repo-oeffentlich (Nutzer), 261016-hacs-oeffentlich-pruefen.
- **Für die nächste Session:** pytest-homeassistant-custom-component 0.13.372 entspricht
  HA 2026.10.1 und Python 3.14. Wenn Dependabot es anhebt, kann sich die Python-Version
  ändern; dann `PYTHON_VERSION` in tests.yml anpassen.

## 2026-10-16 – lokal-2026-10-16-hacs-recherche – Recherche HACS-Kompatibilität
- **Nutzer-Auftrag:** „vollständige Recherche, was notwendig ist, um eine Integration HACS
  kompatibel zu machen. Wie muss das Repo aussehen, was wird wo definiert“
- **Delegiert:** researcher (Sonnet, Standard).
- **Erledigt:** docs/recherche/261016-hacs-anforderungen.md (1aa83ea). Der Projektleiter
  hat zwei Kernaussagen an den Primärquellen nachgeprüft: Private Repos funktionieren
  nicht mit HACS, und Custom-Integrationen haben ab HA 2026.3 einen eigenen
  `brand/`-Ordner.
- **Offen / Übergabe:** Neue TODOs 261016-repo-oeffentlich (Entscheidung des Nutzers) und
  261016-hacs-geruest.
- **Für die nächste Session:** Solange das Repo privat ist, lässt sich nichts über HACS
  testen. Auf diesem Rechner ist kein `python` im PATH, für Skripte Git Bash oder die
  Edit-Tools verwenden.

## 2026-10-16 – lokal-2026-10-16-projektsetup – Projektsetup
- **Nutzer-Auftrag:** Neues Projekt für eine HACS-Integration „FF Agent für Home
  Assistant“ aufsetzen, mit Orchestrierung über Rollen-Subagenten (Planen, Recherche,
  Implementierung, Testing, Projektleitung …), Modellzuordnung je Rolle, Arbeit auf
  GitHub. Aufgaben gehen immer an den Projektleiter.
- **Delegiert:** nichts (Setup durch die Hauptsession).
- **Erledigt:** `.claude/agents/` (7 Rollen), `.claude/settings.json` (Hauptsession =
  `projektleiter`), `CLAUDE.md`, `docs/` (Brief, Orchestrierung, Architektur-Stub,
  ADR 0001), `ai/`, README, Lizenz, `hacs.json`, Initial-Push nach `main`.
- **Offen / Übergabe:** Die erste fachliche Aufgabe kommt vom Nutzer. Vorschläge in
  `ai/TODO.md`.
- **Für die nächste Session:** Das Setting `agent` in `.claude/settings.json` greift erst
  in einer **neu gestarteten** Session. Prüfen, ob die Hauptsession tatsächlich als
  Projektleiter läuft; sonst gilt die Fallback-Regel aus `CLAUDE.md`.
