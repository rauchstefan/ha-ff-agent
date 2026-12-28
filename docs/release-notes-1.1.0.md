Geplante Probealarme, Test-Buttons, Blueprints, Zähler und ein eigener Auslöser für Automationen.

**Update:** Nach dem Update Home Assistant neu starten.

### Neu

- **Geplante Probealarme:** bis zu drei regelmäßige Termine mit Zeitfenster, eingerichtet unter
  „Konfigurieren“. Sie melden sich über „Probealarm aktiv“ und das Ereignis „Probealarm“. Ohne
  Termin sind diese Entitäten deaktiviert.
- **Testen nur in Home Assistant:** „Einsatz testen“, „Probealarm testen“ und
  `ff_agent.simulate_alarm`. FF Agent erfährt davon nichts; Zusagen und Absagen sind während eines
  Tests gesperrt.
- **Auslöser „Alarm eingegangen“** für Automationen, ohne Filter.
- **Blueprints** (deutsch und englisch): Licht, Durchsage und Handy-Meldung mit Zusagen und
  Absagen. Import über die Knöpfe in der README.
- **Verkehrsmittel** beim Zusagen als Auswahl-Entität.
- **Zähler** für Alarme und zugesagte Einsätze (gesamt, Tag, Monat, Jahr).
- **Diagnose-Sensor „Alarmweg verbunden“** und ein Beispiel-Dashboard in der README.

### Beim Update beachten

- **Home Assistant neu starten.**
- **„Alarm aktiv“ heißt jetzt „Einsatz aktiv“.** Bestehende Einträge behalten ihre Entity-ID.
- **Sobald du einen Probealarm-Termin einrichtest, gilt auch ein echter Einsatz im Zeitfenster als
  Probealarm:** „Einsatz aktiv“ bleibt aus, das Ereignis „Alarm“ bleibt still, die Zähler zählen
  ihn nicht. Das gilt, bis die optional eingestellte Zahl an Eingängen überschritten ist. Wähle
  in wichtigen Automationen auch „Probealarm“. Ohne Termin ändert sich nichts.
- **„Zusagen“ ohne Angabe folgt der Entität „Verkehrsmittel“.** Die Auswahl bleibt, auch für den
  nächsten Einsatz.
- **Eigene `state`-Trigger auf „Alarm“:** `not_from: [unavailable, unknown]` aus früheren Beispielen
  verwirft den ersten Alarm einer neuen Event-Entität. Richtig ist `not_from: unavailable`, siehe README.
- Testalarme aus FF Agent zählen in den Alarmzählern mit. Zugesagt zählt nur, was über
  Home Assistant zugesagt wird.
- Zurück auf 1.0.0: Automationen mit „Alarm eingegangen“ sind dort ungültig. Entferne sie vorher.

### Behoben

- Nach einem neuen Alarm wird dieselbe Zusage oder Absage nicht mehr als Doppelklick
  übersprungen.
- Eine gelöschte Home-Assistant-Cloud-Adresse legt „Neu konfigurieren“ neu an.

Alle Details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.1.0/CHANGELOG.md)

### English

Scheduled tests, simulation buttons, blueprints, counters and a trigger of its own for
automations.

**Update:** After updating, restart Home Assistant.

#### New

- **Scheduled tests:** up to three regular times with a time window, set up under "Configure". They
  are reported by "Scheduled test active" and the event "Scheduled test". Without a time these
  entities are disabled.
- **Test in Home Assistant only:** "Simulate mission", "Simulate scheduled test" and
  `ff_agent.simulate_alarm`. FF Agent is not notified; accepting and declining are blocked while a
  test runs.
- **Trigger "Alarm received"** for automations, no filters needed.
- **Blueprints** (German and English): light, announcement and phone notification with accept and
  decline. Import them with the buttons in the README.
- **Mode of transport** for accepting, as a select entity.
- **Counters** for alarms and accepted missions (total, day, month, year).
- **Diagnostic sensor "Alarm path connected"** and an example dashboard in the README.

#### Before you update

- **Restart Home Assistant.**
- **"Alarm active" is now called "Mission active".** Existing entries keep their entity ID.
- **Once you set up a scheduled test time, a real mission in the time window counts as a scheduled
  test, too:** "Mission active" stays off, the event "Alarm" stays silent and the counters do not
  count it. This applies until the optional number of calls is exceeded. Choose "Scheduled test" as
  well in important automations. Without a time nothing changes.
- **"Accept" without a value follows the entity "Mode of transport".** The choice stays, also for
  the next mission.
- **Your own `state` triggers on "Alarm":** `not_from: [unavailable, unknown]` from earlier examples
  discards the first alarm of a new event entity. Use `not_from: unavailable`, see the README.
- Test alarms from FF Agent count in the alarm counters. Only acceptances through Home Assistant
  count as accepted missions.
- Back to 1.0.0: automations with "Alarm received" are invalid there. Remove them first.

#### Fixed

- After a new alarm, the same accept or decline is no longer skipped as a double click.
- "Reconfigure" creates a new Home Assistant Cloud address if it was deleted.

All details: [CHANGELOG](https://github.com/rauchstefan/ha-ff-agent/blob/v1.1.0/CHANGELOG.md)
