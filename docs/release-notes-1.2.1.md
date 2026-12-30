**Achtung:** Der An/Aus-Sensor (Binary-Sensor) „Letzter Einsatz zugesagt (App und Home Assistant)“ aus 1.2.0 entfällt und wird nach dem Update entfernt. An seine Stelle tritt der neue Sensor „Letzte Zusage via App und Home Assistant“, ein Zeitstempel mit eigener Entity-ID, zum Beispiel `sensor.ff_agent_letzte_zusage_via_app_und_home_assistant`. **Passe Automationen und Dashboards an, die den alten Sensor verwenden.** Bedingungen auf „an“ oder „aus“ funktionieren mit dem neuen nicht.

**Update:** Nach dem Update Home Assistant neu starten. Zeigen Dialoge danach alten Text, lade den Browser hart neu (Strg+F5) oder starte die Companion-App neu.

### Geändert

- **Letzte Zusage mit Datum und Uhrzeit:** Der neue Sensor zeigt, wann du zuletzt zugesagt hast, egal ob in der App oder über Home Assistant. Es gilt der spätere Zeitpunkt aus Beginn des jüngsten Einsatzes in deinem Einsatzkalender und deiner letzten Zusage über Home Assistant. Den Moment einer Zusage in der App nennt FF Agent nicht, deshalb zählt dort der Beginn des Einsatzes. Der Wert stimmt gleich nach dem Einrichten des Kalenders, auch für frühere Einsätze. Ohne Einsatzkalender ist der Sensor deaktiviert.
- **Einsatzkalender mit Bild:** Der Dialog zum Einrichten und die README zeigen jetzt einen Screenshot mit den richtigen Haken und dem Kopieren-Symbol. Das Bild lädt dein Browser von GitHub.
- **„Letzte Rückmeldung (Home Assistant)“ heißt jetzt „Letzte Rückmeldung via Home Assistant“.** Bei bestehenden Einträgen ändert sich nur der Anzeigename, die Entity-ID bleibt.

Alle Details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.2.1/CHANGELOG.md)

### English

**Attention:** The on/off sensor (binary sensor) "Last mission accepted (app and Home Assistant)" of 1.2.0 is gone and gets removed after the update. The new sensor "Last acceptance via app and Home Assistant" replaces it, a timestamp with its own entity ID, for example `sensor.ff_agent_last_acceptance_via_app_and_home_assistant`. **Adjust automations and dashboards that use the old sensor.** Conditions on "on" or "off" do not work with the new one.

**Update:** After updating, restart Home Assistant. If dialogs show old text afterwards, do a hard reload in the browser (Ctrl+F5) or restart the companion app.

#### Changed

- **Last acceptance with date and time:** The new sensor shows when you last accepted, whether in the app or through Home Assistant. It is the later one of the start of the latest mission in your mission calendar and your last acceptance through Home Assistant. FF Agent does not provide the moment of an acceptance in the app, so the start of the mission counts there. The value is right as soon as the calendar is set up, even for earlier missions. Without a mission calendar the sensor is disabled.
- **Mission calendar with a picture:** The setup dialog and the README now show a screenshot with the right boxes and the copy icon. Your browser loads the picture from GitHub.
- **"Last reply (Home Assistant)" is now called "Last reply via Home Assistant".** For existing entries only the displayed name changes; the entity ID stays.

All details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.2.1/CHANGELOG.md)
