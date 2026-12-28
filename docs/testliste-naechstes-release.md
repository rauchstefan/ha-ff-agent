# Testliste vor dem nächsten Release

Stand: Commit `a9e863590ced08fad1a4eabe0ed7bcf159a7a340` auf `main`.

## Diesen Stand installieren (ohne Release)

1. **Backup:** *Einstellungen → System → Backups* ein Backup anlegen.
2. *Entwicklerwerkzeuge → Aktionen*, Ansicht auf YAML stellen. Die Update-Entität von FF
   Agent kommt von HACS. Prüfe ihre ID (sie beginnt mit `update.`).

   ```yaml
   action: update.install
   target:
     entity_id: update.ff_agent_update
   data:
     version: a9e863590ced08fad1a4eabe0ed7bcf159a7a340
   ```

3. Home Assistant neu starten.

HACS zeigt danach die Commit-Nummer als Version, die Integration selbst meldet weiter 1.0.0.

**Falls HACS die Version ablehnt:** Den Ordner `custom_components/ff_agent` aus
`https://github.com/rauchstefan/ha-ff-agent/archive/a9e863590ced08fad1a4eabe0ed7bcf159a7a340.zip`
nach `/config/custom_components/ff_agent` kopieren (alten Ordner ersetzen) und neu starten.

**Zurück zu 1.0.0:** Dieselbe Aktion mit `version: v1.0.0`, dann neu starten. Automationen
mit dem Auslöser „Alarm eingegangen“ vorher entfernen.

## Ohne FF Agent testbar

- [ ] Start ohne Fehler im Log; Einrichtung und Zugangsdaten sind unverändert.
- [ ] Bestehende Automationen auf „Einsatz aktiv“ (früher „Alarm aktiv“) laufen noch.
- [ ] *Konfigurieren*: Allgemeine Einstellungen öffnen und speichern.
- [ ] Ohne Termin: Die acht Probealarm-Entitäten sind deaktiviert, keine ist nur versteckt.
      `ff_agent.simulate_alarm` mit Art „Probealarm“ meldet „Es ist kein Probealarm-Termin
      eingerichtet …“, eine Automation startet nicht.
- [ ] Probealarm-Termin hinzufügen: Die Probealarm-Entitäten sind sofort da, dazu nur der
      Eingangs-Sensor dieses Termins. Nach etwa 30 Sekunden lädt Home Assistant die Integration noch
      einmal, danach nicht mehr.
- [ ] Termin ändern, dann löschen: Nach dem Löschen sind alle acht wieder deaktiviert, keine steht
      auf „Nicht verfügbar“.
- [ ] Eine Probealarm-Entität selbst deaktivieren, Termin hinzufügen: Sie bleibt deaktiviert.
- [ ] „Einsatz testen“: „Einsatz aktiv“ geht an, das Ereignis „Alarm“ bekommt eine neue Zeit,
      „Probealarm“ nicht. Zähler bleiben gleich.
- [ ] „Probealarm testen“ (braucht einen Termin; nach dem Anlegen 30 Sekunden warten): nur „Probealarm aktiv“ geht an, nur das Ereignis „Probealarm“ bekommt
      eine neue Zeit; Zurücksetzen funktioniert.
- [ ] Automations-Editor: Auslöser „Alarm eingegangen“ ist da, als Ziel sind „Alarm“ und
      „Probealarm“ wählbar. Eine Auswahl „Art des Alarms“ gibt es nicht mehr.
- [ ] Test-Automationen mit der früheren „Art des Alarms“ sind nicht verfügbar: Auslöser neu
      anlegen.
- [ ] Auslöser nur auf „Alarm“: „Einsatz testen“ startet die Automation, „Probealarm testen“
      nicht. Mit beiden Ereignissen starten beide. Neustart startet sie nicht.
- [ ] „Alarmweg verbunden“ zeigt den erwarteten Wert (eigene Adresse: „Unbekannt“).
- [ ] „Verkehrsmittel“ wählen, Home Assistant neu starten: Auswahl bleibt.
- [ ] Beispiel-Dashboard aus der README einfügen, IDs anpassen. Mit Termin: keine Karte fehlt. Ohne
      Termin: Die Karte „Probealarm“ und der Knopf „Probealarm testen“ sind ausgeblendet, es
      steht nirgends „Entität nicht gefunden“.
- [ ] Blueprints aus der README neu importieren und in den Automationen „Probealarm“ ergänzen;
      Handy-Meldung mit Knöpfen kommt an, auch bei „Probealarm testen“ (mit eigenem Vorspann).

## Mit echtem Alarm oder Testalarm von FF Agent

Testalarme in FF Agent löst du selbst aus. Zusagen und Absagen gehen wirklich an die Wehr,
sprich sie vorher ab.

- [ ] Alarm kommt an, „Einsatz aktiv“ geht an, alle Alarmzähler steigen um 1.
- [ ] Zusagen: Zusagezähler steigen um 1, FF Agent zeigt die Zusage.
- [ ] Anderes Verkehrsmittel wählen, erneut zusagen: Übernimmt FF Agent das neue? Zähler
      bleiben gleich.
- [ ] Absagen, solange der Einsatz aktiv ist: Zusagezähler sinken um 1.
- [ ] Termin auf die nächsten Minuten legen, Testalarm auslösen: „Probealarm aktiv“ und
      Ereignis „Probealarm“, „Alarm“ bleibt still, Zähler bleiben gleich, „Eingänge beim letzten
      Probealarm“ steigt.
- [ ] Mit Zahl x = 1 zwei Testalarme im Fenster: Der zweite ist ein Einsatz und meldet sich über
      das Ereignis „Alarm“.
- [ ] Rückmeldung ohne aktiven Einsatz: Was zeigt „Letzte Rückmeldung“?

## Am nächsten Tag

- [ ] „Alarme heute“ und „Zugesagte Einsätze heute“ stehen auf 0, Gesamtwerte bleiben.
- [ ] Die Statistik der Zähler zeigt keine Sprünge.

Ergebnis bitte zurückmelden: was nicht ging, mit Fehlermeldung aus dem Log (ohne Adressen,
Token oder Einsatzdaten).
