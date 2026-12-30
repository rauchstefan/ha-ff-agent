Zusage-Anzeige über den persönlichen Einsatzkalender, Prüfung der Rückmelde-URL und klarere Antworten von FF Agent.

**Update:** Nach dem Update Home Assistant neu starten. Danach zeigen Hinweise unter *Einstellungen → System → Reparaturen*, was du neu einrichten kannst: den Einsatzkalender und, falls noch nicht geschehen, die regelmäßigen Probealarme aus 1.1.0. Brauchst du etwas davon nicht, wähle „Ignorieren“.

### Neu

- **Letzter Einsatz zugesagt, auch über die App:** Neuer Binary-Sensor „Letzter Einsatz zugesagt (App und Home Assistant)“. Er zeigt, ob du dem letzten Einsatz zugesagt hast, egal ob in der App oder über Home Assistant. Dafür richtest du unter „Konfigurieren“ > „Einsatzkalender“ deinen persönlichen Kalender aus FF Agent ein, als ein URL-Feld. Vorher setzt du in FF Agent den Haken „nur meine Einsätze anzeigen (Teilnehmer)“. „Nur anstehende/aktive Einsätze anzeigen“ bleibt dabei ausgeschaltet. Mit Kalender speichert Home Assistant die Alarmzeiten der letzten 14 Tage, mindestens die letzte. Die Zähler „Zugesagte Einsätze“ zählen weiter nur Zusagen über Home Assistant. Die Anleitung steht in der README unter „Einsatzkalender“.
  **Noch nicht geprüft:** ob eine Zusage in der FF-Agent-App sofort im Kalender erscheint. Der Sensor kann also zunächst „aus“ zeigen, obwohl du zugesagt hast. Bitte melde deine Beobachtung als Issue.
- **Rückmelde-URL prüfen:** Bei der Einrichtung und nach einer neuen Rückmelde-URL kann Home Assistant auf Wunsch testen, ob FF Agent unter dieser Adresse wie erwartet antwortet. **Prüfe nur, wenn für dich kein Einsatz offen ist, sonst sendet die Prüfung eine echte Absage.**

### Geändert

- **„Letzte Rückmeldung“ heißt jetzt „Letzte Rückmeldung (Home Assistant)“.** Bei bestehenden Einträgen ändert sich nur der Anzeigename, die Entity-ID bleibt.

### Behoben

- **Rückmeldung ohne offenen Einsatz:** Antwortet FF Agent „kein passender Einsatz aktiv“, gilt das nicht mehr als Erfolg. Buttons und Actions melden einen Fehler, der Sensor „Letzte Rückmeldung (Home Assistant)“ zeigt `Kein Einsatz offen`, und es wird nichts gezählt.
- **Keine doppelte Rückmeldung nach einem Verbindungsabbruch:** Bricht die Verbindung vor der Antwort ab, wird die Zusage oder Absage nicht mehr automatisch ein zweites Mal gesendet.
- **Einrichten und neu konfigurieren:** Verwendet inzwischen eine andere Einrichtung dieselbe Rückmelde-URL, bricht der Dialog vor dem Speichern ab.

Alle Details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.2.0/CHANGELOG.md)

### English

Mission calendar for showing whether you accepted the last mission, a check of the mission reply URL and clearer answers from FF Agent.

**Update:** After updating, restart Home Assistant. Hints under *Settings → System → Repairs* then show what you can set up: the mission calendar and, if you have not done so yet, the regular tests from 1.1.0. If you do not need one of them, choose "Ignore".

#### New

- **Last mission accepted, also through the app:** New binary sensor "Last mission accepted (app and Home Assistant)". It shows whether you accepted the last mission, whether in the app or through Home Assistant. For this, set up your personal calendar from FF Agent under "Configure" > "Mission calendar", as one URL field. Before that, tick "only show my missions (participant)" in FF Agent. Keep "only show upcoming/active missions" switched off. With a calendar, Home Assistant stores the alarm times of the last 14 days, at least the latest one. The counters "Accepted missions" keep counting only replies through Home Assistant. The guide is in the README under "Mission calendar".
  **Not yet checked:** whether an acceptance in the FF Agent app appears in the calendar right away. The sensor may therefore show "off" although you have accepted. Please report what you observe as an issue.
- **Check the mission reply URL:** During setup and after a new mission reply URL, Home Assistant can test on request whether FF Agent answers as expected at this address. **Only check while no mission is open for you, otherwise the check sends a real rejection.**

#### Changed

- **"Last reply" is now called "Last reply (Home Assistant)".** For existing entries only the displayed name changes; the entity ID stays.

#### Fixed

- **Reply without an open mission:** If FF Agent answers that no matching mission is active, this is no longer a success. Buttons and actions report an error, the sensor "Last reply (Home Assistant)" shows `No open mission`, and nothing is counted.
- **No second reply after a broken connection:** If the connection breaks before the answer, the acceptance or rejection is no longer sent a second time automatically.
- **Setup and reconfigure:** If another entry uses the same mission reply URL by now, the dialog aborts before saving.

All details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.2.0/CHANGELOG.md)
