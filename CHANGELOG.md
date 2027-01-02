# Changelog

Alle nennenswerten Änderungen an dieser Integration. Format angelehnt an
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach SemVer.

## [1.2.4] – 2027-01-02

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Geändert

- **Zugesagte Einsätze zählen auch Zusagen aus der App:** Mit eingerichtetem Einsatzkalender zählt ein Alarm
  als zugesagt, sobald sein Einsatz in deinem Kalender erscheint. Sagst du in der App wieder ab, verschwindet
  der Einsatz aus dem Kalender, und die Zählung wird zurückgenommen. Eine Absage über Home Assistant gilt jetzt
  auch nach dem Ende von „Einsatz aktiv“, bis 24 Stunden nach dem Alarm. **Beim ersten Abruf nach dem Update
  werden die Alarme der letzten 14 Tage nachgezählt, und der letzte Alarm auch dann, wenn er älter ist; die
  Zähler können dabei einmalig springen.** Ohne Kalender ändert sich nichts. / **Accepted missions also count
  acceptances in the app:** With a mission calendar an alarm counts as accepted as soon as its mission shows up
  in your calendar. If you decline in the app afterwards, the mission leaves the calendar and the count is taken
  back. Declining through Home Assistant now also works after the end of "Mission active", up to 24 hours after
  the alarm. **The first retrieval after the update makes up for the alarms of the last 14 days, and for the
  latest alarm even if it is older, so the counters can jump once.** Without a calendar nothing changes.

### Behoben

- **„Letzte Zusage via App und Home Assistant“:** Ist der Einsatzkalender bei einem Abruf leer, geht der Wert
  nicht mehr sofort verloren. Sagst du über Home Assistant erneut zu, nachdem der Einsatz bei einem Abruf
  gefehlt hat, wird die neue Zusage nicht mehr beim nächsten Abruf zurückgenommen. / **"Last acceptance via
  app and Home Assistant":** If the mission calendar is empty in one retrieval, the value is no longer lost at
  once. If you accept again through Home Assistant after the mission was missing in one retrieval, the next
  retrieval no longer takes the new acceptance back.

## [1.2.3] – 2026-12-31

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Geändert

- **Lizenztext liegt der Installation bei:** Der Ordner der Integration enthält jetzt eine Kopie der Datei
  `LICENSE`, weil HACS nur diesen Ordner installiert. / **License text ships with the installation:** The
  integration folder now contains a copy of the `LICENSE` file because HACS installs only this folder.
- **HACS lädt eine ZIP-Datei:** Jede neue Version enthält die Datei `ff_agent.zip`. HACS installiert die
  Integration daraus und kann so anzeigen, wie oft die Version heruntergeladen wurde. / **HACS downloads a
  ZIP file:** Every new version contains the file `ff_agent.zip`. HACS installs the integration from it and
  can therefore show how often the version was downloaded.

### Behoben

- **Zähler der zugesagten Einsätze:** Wird eine Zusage zu einem älteren Alarm erst gezählt, wenn für den
  neuen Tag, Monat oder das neue Jahr schon eine Zusage gezählt ist, bleibt der aktuelle Zähler jetzt
  erhalten. Bisher sprang er auf 0; die Gesamtzahl war immer richtig. Das konnte nur in sehr seltenen
  Fällen passieren. / **Counters of accepted missions:** If an acceptance for an older alarm is counted
  only after one has already been counted for the new day, month or year, the current counter now keeps its
  value. Before, it dropped to 0; the total was always correct. This could only happen in very rare cases.

## [1.2.2] – 2026-12-31

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Geändert

- **Neue Lizenz AGPL-3.0-or-later:** Die Integration steht ab Version 1.2.2 unter der GNU Affero
  General Public License, Version 3 oder später, statt unter MIT. Wer den Code oder eine geänderte Fassung
  weitergibt oder eine geänderte Fassung über ein Netzwerk anbietet, muss den Quellcode unter derselben
  Lizenz offenlegen und den Urheberhinweis erhalten. Für die Nutzung in Home Assistant ändert sich nichts.
  Die Blueprints bleiben unter MIT, ebenso alle Versionen bis einschließlich 1.2.1. Jede Python-Datei der
  Integration nennt jetzt Urheber und Lizenz im Kopf. / **New license AGPL-3.0-or-later:** From
  version 1.2.2 on, the integration is licensed under the GNU Affero General Public License, version 3 or
  later, instead of MIT. Anyone who passes on the code or a modified version, or offers a modified version
  over a network, must make the source code available under the same license and keep the copyright notice.
  Nothing changes for using it in Home Assistant. The blueprints stay under MIT, as do all versions up to
  and including 1.2.1. Every Python file of the integration now names author and license at the top.

### Behoben

- **Probealarm simulieren direkt nach dem Aktivieren des Ereignisses:** Mit Home Assistant 2026.12 startete die
  Simulation schon, bevor das von Hand aktivierte Ereignis „Probealarm“ geladen war. Dann lief keine
  Automation an, aber Rückmeldungen waren blockiert. Jetzt erscheint wieder der Hinweis, etwa 30 Sekunden zu
  warten. / **Simulating a scheduled test right after enabling its event:** With Home Assistant 2026.12 the
  simulation started before the event "Scheduled test", enabled by hand, was loaded. No automation ran, but
  replies were blocked. Now the hint to wait about 30 seconds appears again.

## [1.2.1] – 2026-12-30

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Geändert

- **Letzte Zusage mit Datum und Uhrzeit:** „Letzte Zusage via App und Home Assistant“ zeigt jetzt, wann du
  zuletzt zugesagt hast, statt nur an oder aus. Es gilt der spätere Zeitpunkt aus Beginn des jüngsten
  Einsatzes im Einsatzkalender und deiner letzten von FF Agent angenommenen Zusage über Home Assistant. Der
  Wert stimmt gleich nach dem Einrichten, auch für Einsätze, die Home Assistant nicht als Alarm gesehen
  hat. **Achtung:** Der Binary-Sensor „Letzter Einsatz zugesagt (App und Home Assistant)“ aus 1.2.0
  entfällt und wird beim Start entfernt. An seine Stelle tritt ein neuer Sensor mit eigener Entity-ID, zum
  Beispiel `sensor.ff_agent_letzte_zusage_via_app_und_home_assistant`. Passe Automationen und Dashboards an,
  die den alten verwenden. / **Last acceptance with date and time:** "Last acceptance via app and Home
  Assistant" now shows when you last accepted instead of just on or off. It is the later one of the start of
  the latest mission in the mission calendar and your last acceptance through Home Assistant that FF Agent
  took. The value is right as soon as the calendar is set up, even for missions whose alarm Home Assistant
  never saw. **Note:** The binary sensor "Last mission accepted (app and Home Assistant)" of 1.2.0 is gone
  and gets removed at the start. A new sensor with its own entity ID replaces it, for example
  `sensor.ff_agent_last_acceptance_via_app_and_home_assistant`. Adjust automations and dashboards that use
  the old one.
- **Einsatzkalender mit Bild:** Der Dialog zum Einrichten, die erneute Anmeldung und die README zeigen jetzt
  einen Screenshot mit den richtigen Haken und dem Kopieren-Symbol bei „Integrierte Authentifizierung“. Das
  Bild lädt dein Browser von GitHub. / **Mission calendar with a picture:** The setup dialog, the
  reauthentication and the README now show a screenshot with the right boxes and the copy icon at
  "Integrierte Authentifizierung" (integrated authentication). Your browser loads the picture from GitHub.
- **„Letzte Rückmeldung (Home Assistant)“ heißt jetzt „Letzte Rückmeldung via Home Assistant“.** Bei
  bestehenden Einträgen ändert sich nur der Anzeigename, die Entity-ID und damit deine Automationen
  bleiben. Nur neu angelegte Einträge bekommen IDs nach dem neuen Namen, zum Beispiel
  `sensor.ff_agent_letzte_ruckmeldung_via_home_assistant` statt
  `sensor.ff_agent_letzte_ruckmeldung_home_assistant`. / **"Last reply (Home Assistant)" is now called "Last
  reply via Home Assistant".** For existing entries only the displayed name changes; the entity ID and so
  your automations stay. Only newly added entries get IDs that follow
  the new name, for example `sensor.ff_agent_last_reply_via_home_assistant` instead of
  `sensor.ff_agent_last_reply_home_assistant`.

## [1.2.0] – 2026-12-30

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Neu

- **Hinweis auf neue Funktionen:** Bringt ein Update eine Funktion mit, die du erst einrichten musst, zeigt
  Home Assistant unter „Reparaturen“ einen Hinweis mit dem Weg dorthin. Nach diesem Update gilt das für den
  Einsatzkalender und die regelmäßigen Probealarme (seit 1.1.0), wenn du sie noch nicht eingerichtet hast. Der
  Hinweis verschwindet nach dem Einrichten und lässt sich ignorieren. / **Hint about new functions:** If an
  update brings a function that you have to set up first, Home Assistant shows a hint with the way there under
  "Repairs". After this update this applies to the mission calendar and the regular tests (since 1.1.0) if you
  have not set them up yet. The hint disappears after the setup and can be ignored.
- **Letzter Einsatz zugesagt, auch über die App:** Der neue Binary-Sensor „Letzter Einsatz zugesagt (App und Home Assistant)“
  zeigt, ob du dem letzten Einsatz zugesagt hast, egal auf welchem Weg. Dafür liest Home
  Assistant auf Wunsch deinen persönlichen Kalender aus FF Agent („Konfigurieren“ > „Einsatzkalender“).
  Eingerichtet wird der Kalender als ein URL-Feld: Du kopierst die Adresse der „Integrierten
  Authentifizierung“ aus FF Agent und fügst sie ein. Vorher setzt du in FF Agent den Haken „nur meine
  Einsätze anzeigen (Teilnehmer)“, sonst gelten Einsätze anderer als deine.
  Mit Kalender speichert Home Assistant die Alarmzeiten der letzten 14 Tage, mindestens die letzte. Die Zähler „Zugesagte
  Einsätze“ zählen weiter nur Zusagen über Home Assistant. / **Last mission accepted, also through the
  app:** The new binary sensor "Last mission accepted (app and Home Assistant)" shows whether you accepted the last
  mission, no matter how. For this, Home Assistant reads your personal calendar from FF Agent if you set it
  up ("Configure" > "Mission calendar"). The calendar is set up as one URL field: copy the address of the
  "Integrated authentication" from FF Agent and paste it. Before that, tick "only show my missions (participant)"
  in FF Agent, otherwise missions of others count as yours.
  With a calendar, Home Assistant stores the alarm times of the last
  14 days, at least the latest one. The counters "Accepted missions" keep counting only replies through Home Assistant.
  Noch nicht geprüft: ob eine Zusage in der App sofort im Kalender erscheint. / Not yet verified: whether
  an acceptance in the app shows up in the calendar immediately.
- **Rückmelde-URL prüfen:** Bei der Einrichtung und nach einer neuen Rückmelde-URL unter „Neu
  konfigurieren“ kann Home Assistant auf Wunsch testen, ob FF Agent unter dieser Adresse wie erwartet
  antwortet. **Prüfe nur, wenn für dich kein Einsatz offen ist, sonst sendet die Prüfung eine echte
  Absage.** Ohne deine Auswahl wird nichts gesendet. / **Check the mission reply URL:** During setup
  and after entering a new mission reply URL under "Reconfigure", Home Assistant can test on request
  whether FF Agent answers as expected at this address. **Only check while no mission is open for you,
  otherwise the check sends a real rejection.** Nothing is sent unless you choose it.

### Geändert

- **„Letzte Rückmeldung“ heißt jetzt „Letzte Rückmeldung (Home Assistant)“**, weil der Sensor nur zeigt,
  was Home Assistant gesendet hat. Bei bestehenden Einträgen ändert sich nur der Anzeigename, die
  Entity-ID bleibt. / **"Last reply" is now called "Last reply (Home Assistant)"**, because the sensor only
  shows what Home Assistant sent. For existing entries only the displayed name changes; the entity ID stays.

### Behoben

- **Rückmeldung ohne offenen Einsatz:** Antwortet FF Agent „kein passender Einsatz aktiv“, gilt das
  nicht mehr als Erfolg. Buttons und Actions melden einen Fehler, „Letzte Rückmeldung (Home Assistant)“ zeigt den neuen
  Zustand `Kein Einsatz offen` (`no_mission`), und es wird nichts gezählt. / **Reply without an open
  mission:** If FF Agent answers that no matching mission is active, this is no longer a success. Buttons
  and actions report an error, "Last reply (Home Assistant)" shows the new state `No open mission` (`no_mission`), and
  nothing is counted.
- **Keine doppelte Rückmeldung nach einem Verbindungsabbruch:** Bricht die Verbindung vor der Antwort ab,
  wird die Zusage oder Absage nicht mehr automatisch ein zweites Mal gesendet. / **No second reply after a
  broken connection:** If the connection breaks before the answer, the acceptance or rejection is no longer
  sent a second time automatically.
- **Einrichten und neu konfigurieren:** Verwendet inzwischen eine andere Einrichtung dieselbe
  Rückmelde-URL, bricht der Dialog vor dem Speichern ab. / **Setup and reconfigure:** If another entry
  uses the same mission reply URL by now, the dialog aborts before saving.

## [1.1.0] – 2026-12-28

**Update:** Nach dem Update Home Assistant neu starten. / After updating, restart Home Assistant.

### Neu

- **Beispiel-Dashboard in der README:** Eine Karte zum Kopieren, nur mit Bordmitteln von Home
  Assistant, mit Status, Zusagen und Absagen (mit Rückfrage), Zählern und getrennt davon den Tests.
  / **Example dashboard in the README:** A card to copy, built only from cards that come with Home
  Assistant, with status, accept and decline (with confirmation), counters and, separately, the
  simulations.

- **Einsatz testen und Probealarm testen, nur in Home Assistant:** Die Buttons „Einsatz testen“
  und „Probealarm testen“ sowie die Action
  `ff_agent.simulate_alarm` lösen in Home Assistant einen Alarm aus, damit du deine Automationen
  testen kannst. FF Agent erfährt davon nichts. „Einsatz testen“ löst das Ereignis „Alarm“ aus,
  „Probealarm testen“ das Ereignis „Probealarm“, beide mit dem Attribut `simulated` (`true`).
  Zusagen und Absagen sind während eines Tests gesperrt, bis er endet. / **Simulate mission and
  simulate scheduled test, only in Home Assistant:** The buttons "Simulate mission" and "Simulate scheduled test" and the action `ff_agent.simulate_alarm` trigger
  an alarm in Home Assistant only, so you can test your automations. FF Agent is not notified.
  "Simulate mission" fires the event "Alarm", "Simulate scheduled test" the event "Scheduled test",
  both with the attribute `simulated` (`true`). Accepting and declining are blocked while a test runs.
- **Geplante Probealarme:** Bis zu drei feste Termine, zum Beispiel jeden Mittwoch um 19:00 oder
  am letzten Samstag im Monat um 11:00, mit einstellbarem Zeitfenster. Ein Alarm von FF Agent in
  einem Zeitfenster gilt als Probealarm: „Probealarm aktiv“ geht an und die neue Event-Entität
  „Probealarm“ löst aus; „Einsatz aktiv“ und das Ereignis „Alarm“ bleiben still.
  Optional gelten nur die ersten x Eingänge als Probealarm, ab dem nächsten ist es ein echter
  Einsatz. Neu dazu: „Probealarm aktiv“, „Letzter Probealarm“, „Eingänge beim letzten
  Probealarm“ (je Termin), „Geplanten Probealarm zurücksetzen“ (Button und Action) und
  „Probealarm testen“. Die Termine richtest du unter „Konfigurieren“ ein. **Wichtig: Auch ein echter
  Einsatz im Zeitfenster wird als Probealarm gewertet** (bis die Zahl x überschritten ist); das ist
  eine technische Grenze, weil FF Agent keine Einsatzdaten liefert. Eine Automation, die nur auf
  „Alarm“ oder „Einsatz aktiv“ hört, bleibt dann still. Speichern schaltet beide Zustände aus, die Zähler bleiben. Zwei
  ntfy-Meldungen mit gleichem Zeitstempel zählen als eine. **Ohne Termin sind alle
  Probealarm-Entitäten deaktiviert**, der erste Termin aktiviert sie von selbst. Was du selbst
  deaktivierst, bleibt deaktiviert. Nach einem neuen Termin lädt Home Assistant die Integration etwa
  30 Sekunden später noch einmal; teste erst danach. „Probealarm testen“ ohne Termin meldet einen
  Fehler, statt ohne Wirkung zu laufen. Details unter „Geplante Probealarme“
  in der README, was wann auslöst unter „Was löst was aus?“. / **Scheduled test alarms:** Up to three fixed times, for example every
  Wednesday at 19:00 or on the last Saturday of the month at 11:00, each with an adjustable time
  window. An alarm from FF Agent in a time window counts as a scheduled test: "Scheduled test
  active" turns on and the new event entity "Scheduled test" fires; "Mission active" and the event
  "Alarm" stay silent. Optionally only the first x calls count as a test;
  from the next one on it is a real mission. New are "Scheduled test active", "Last scheduled
  test", "Calls during the last test" (per time), "Reset scheduled test" (button and action) and
  "Simulate scheduled test". You set up the times under "Configure". **Important: a real mission in
  the time window counts as a scheduled test, too** (until the number x is exceeded); this is a
  technical limit, because FF Agent provides no mission data. An automation that only listens to
  "Alarm" or "Mission active" stays silent then. Saving switches both states off; the counters stay. Two ntfy messages with the
  same timestamp count as one. **Without a time all scheduled-test entities are disabled**; the first
  time enables them by itself. What you disable yourself stays disabled. After a new time Home
  Assistant reloads the integration once more about 30 seconds later; wait for that before you test.
  "Simulate scheduled test" without a time reports an error instead of running without effect. Details under "Scheduled tests" and "What triggers what?" in the README.

- **Blueprints für Automationen:** Drei fertige Vorlagen zum Import per Knopf in der README:
  „Licht bei Alarm“, „Durchsage bei Alarm“ und „Handy-Meldung mit Zusagen und Absagen“ (mit den
  Knöpfen Zusagen und Absagen; jede Antwort wird bestätigt). Je Vorlage gibt es eine deutsche
  und eine englische Datei. Du wählst die Ereignisse „Alarm“ und, wenn die Automation auch beim
  geplanten Probealarm laufen soll, „Probealarm“; ohne „Probealarm“ bleibt sie auch bei einem
  echten Einsatz im Zeitfenster still. HACS liefert sie nicht mit; Aktualisieren über „Erneut
  importieren“.
  / **Blueprints for automations:** Three ready-made templates to import with a button from the
  README: "Light on alarm", "Announcement on alarm" and "Phone notification with accept and
  decline" (with the buttons Accept and Decline; every reply is confirmed). Each template has a
  German and an English file. You select the events "Alarm" and, if the automation should also run
  for a scheduled test, "Scheduled test"; without "Scheduled test" it stays silent for a real
  mission in the time window, too. HACS does not deliver them; update with "Re-import blueprint".
- **Auslöser „Alarm eingegangen“ für Automationen:** `ff_agent.alarm_received` startet bei jedem
  neuen Alarm und braucht keine Filter mehr: Reload und Neustart lösen ihn nicht aus. Als Ziel
  wählst du „Alarm“, „Probealarm“ oder beide; ein Gerät umfasst beide. `trigger.simulated`
  und `trigger.scheduled_test` stehen in Vorlagen bereit. Bestehende Automationen laufen
  unverändert weiter. Nach einem Downgrade auf 1.0.0 sind Automationen mit
  diesem Auslöser ungültig. / **Trigger "Alarm received" for automations:**
  `ff_agent.alarm_received` fires on every new alarm and needs no filters: a reload or restart
  does not fire it. As the target you choose "Alarm", "Scheduled test" or both; a device covers both.
  `trigger.simulated` and `trigger.scheduled_test` are available in
  templates. Existing automations keep working unchanged. After a downgrade to
  1.0.0, automations with this trigger are invalid.
- **Diagnose-Sensor „Alarmweg verbunden“:** Er zeigt, ob Home Assistant auf dem eingerichteten
  Alarmweg (Home Assistant Cloud oder ntfy) gerade empfangen kann, und nennt im Attribut `reason`
  den Grund für einen Ausfall. Bei einer eigenen Adresse steht er auf „Unbekannt“, weil Home
  Assistant die Erreichbarkeit aus dem Internet nicht prüfen kann. **Die Einrichtung in FF Agent
  prüft er nicht**; das kann nur ein Testalarm von FF Agent. Auch nicht erkennbar: eine
  Cloud-Adresse, die verloren ging, während FF Agent nicht geladen war, ein falsches ntfy-Thema
  und ein ntfy-Ausfall in den ersten rund 70 Sekunden. Für Automationen `for:` verwenden, zum
  Beispiel 10 Minuten. Ohne Alarmweg ist der Sensor versteckt. / **Diagnostic sensor "Alarm path
  connected":** It shows whether Home Assistant can currently receive on the alarm path that is
  set up (Home Assistant Cloud or ntfy) and names the reason for an outage in the attribute
  `reason`. With an own address it is "Unknown", because Home Assistant cannot check whether it
  can be reached from the internet. **It does not check the setup in FF Agent**; only a test alarm
  from FF Agent can. Also not detectable: a cloud address that was lost while FF Agent was not
  loaded, a wrong ntfy topic and an ntfy outage in the first 70 seconds or so. Use `for:` in
  automations, for example 10 minutes. Without an alarm path the sensor is hidden.
- **Gelöschte Cloud-Adresse reparieren:** Wurde die Adresse von Home Assistant Cloud gelöscht oder
  ersetzt, legt „Neu konfigurieren“ jetzt eine neue an und zeigt sie. Trage sie danach in FF Agent
  ein. / **Repair a deleted cloud address:** If the Home Assistant Cloud address was deleted or
  replaced, "Reconfigure" now creates a new one and shows it. Enter it in FF Agent afterwards.
- **Verkehrsmittel beim Zusagen wählen:** Die neue Select-Entität „Verkehrsmittel“ (Auto, Zu Fuß,
  Fahrrad) bestimmt, was „Zusagen“ sendet. Ausgangswert ist das Standard-Verkehrsmittel aus den
  Optionen. **Die Auswahl fällt nicht zurück:** Sie bleibt bis zur nächsten Änderung, auch nach
  einem Neustart, und gilt damit auch beim nächsten Einsatz. Ein anderer Standard in den Optionen
  ersetzt sie. Die Auswahl allein sendet nichts. / **Choose the mode of transport when accepting:**
  The new select entity "Mode of transport" (car, on foot, bicycle) decides what "Accept" sends. It
  starts with the default transport from the options. **The choice does not fall back:** it stays
  until you change it, also after a restart, so it also applies to the next mission. Another default
  in the options replaces it. Choosing alone sends nothing.
- **Alarme zählen:** Vier neue Sensoren, „Alarme gesamt“, „Alarme heute“, „Alarme diesen Monat“ und
  „Alarme dieses Jahr“, auch für die Langzeitstatistik. Sie starten bei 0 und bleiben nach einem
  Neustart erhalten; Tag, Monat und Jahr beginnen um Mitternacht neu. Geplante Probealarme und in
  Home Assistant ausgelöste Tests zählen nicht. **Testalarme aus FF Agent zählen mit**, weil Home
  Assistant sie nicht unterscheiden kann. / **Count alarms:** Four new sensors, "Total alarms",
  "Alarms today", "Alarms this month" and "Alarms this year", also for long-term statistics. They
  start at 0 and survive a restart; day, month and year start again at midnight. Scheduled tests and
  tests triggered in Home Assistant do not count. **Test alarms from FF Agent do count**, because
  Home Assistant cannot tell them apart.
- **Zugesagte Einsätze zählen:** Vier neue Sensoren, „Zugesagte Einsätze gesamt“, „… heute“,
  „… diesen Monat“ und „… dieses Jahr“, zählen die Alarme, die du zugesagt hast, solange „Einsatz
  aktiv“ an war (Rücksetzzeit, Standard 30 Minuten). Eine Absage in dieser Zeit nimmt die Zählung
  zurück. **Es zählen nur Zusagen über Home Assistant**, nicht die in der FF-Agent-App, per SMS oder
  Anruf. / **Count accepted missions:** Four new sensors, "Total accepted missions", "Accepted
  missions today", "Accepted missions this month" and "Accepted missions this year", count the alarms
  that you accepted while "Mission active" was on (reset time, 30 minutes by default). Declining
  during that time takes the count back. **Only replies through Home Assistant count**, not those in
  the FF Agent app, by text message or by phone call.

### Geändert

- **`ff_agent.accept` ohne `transport` folgt der Entität „Verkehrsmittel“**, ebenso der Knopf
  „Zusagen“ in der Handy-Meldung. Ohne Auswahl ist das wie bisher das Standard-Verkehrsmittel. Wer
  immer dasselbe senden will, gibt `transport` in der Action an. / **`ff_agent.accept` without
  `transport` follows the entity "Mode of transport"**, and so does "Accept" in the phone
  notification. Without a choice this is the default transport as before. To always send the same
  one, set `transport` in the action.
- **Schutz vor Doppelklick:** Eine Zusage mit einem anderen Verkehrsmittel wird auch innerhalb von
  10 Sekunden nach der letzten gesendet. Schlägt eine Rückmeldung fehl, wird die nächste immer
  gesendet und nicht mehr als Wiederholung einer früheren übersprungen. / **Protection against
  double clicks:** An acceptance with another mode of transport is sent even within 10 seconds
  after the last one. If a reply fails, the next one is always sent and no longer skipped as a
  repetition of an earlier one.
- **Umbenennung „Alarm aktiv“ → „Einsatz aktiv“:** Der Binary-Sensor heißt jetzt „Einsatz aktiv“
  (früher „Alarm aktiv“, englisch „Mission active“). Bestehende Einträge behalten ihre Entity-ID
  (deutsch `binary_sensor.ff_agent_alarm_aktiv`), neue Einträge erhalten `binary_sensor.ff_agent_einsatz_aktiv`.
  Der Button „Alarm zurücksetzen“ behält seinen Namen. Automationen auf „Einsatz aktiv“ starten im
  Zeitfenster eines eingerichteten Termins nicht, weil dort nur „Probealarm aktiv“ schaltet.
  / **Renamed "Alarm active" to "Mission active":** The binary sensor is now called "Mission
  active" (German "Einsatz aktiv", earlier "Alarm aktiv"). Existing entries keep their entity
  ID (German `binary_sensor.ff_agent_alarm_aktiv`); new German entries get
  `binary_sensor.ff_agent_einsatz_aktiv`.
  The button "Reset alarm" keeps its name. Automations on "Mission active" do not start in the time
  window of a configured time, because only "Scheduled test active" switches there.
- **Konfigurieren ist ein Menü:** „Allgemeine Einstellungen“ (das bisherige Formular) und
  „Regelmäßige Probealarme“ (Termine anlegen, ändern, löschen). / **Options are a menu:**
  "General settings" (the previous form) and "Regular tests" (add, change, delete times).

### Behoben

- **Rückmeldung nach einem neuen Alarm wird immer gesendet:** Kam kurz nach einer Zusage oder Absage
  ein neuer Alarm, wurde dieselbe Rückmeldung innerhalb von 10 Sekunden als Doppelklick übersprungen
  und trotzdem als Erfolg gemeldet. Ein neuer Alarm, auch ein geplanter Probealarm, hebt den Schutz
  vor Doppelklick jetzt auf. / **A reply after a new alarm is always sent:** If a new alarm arrived
  shortly after you accepted or declined, the same reply within 10 seconds was skipped as a double
  click but still reported as a success. A new alarm, including a scheduled test, now ends the
  protection against double clicks.
- **Filter in den Beispiel-Automationen:** Der Filter `not_from: [unavailable, unknown]` verwarf
  den ersten Alarm einer frisch eingerichteten Event-Entität, die auf `unknown` steht. Richtig
  ist `not_from: unavailable` mit `not_to: [unavailable, unknown]` und der Bedingung
  `{{ trigger.from_state is not none and trigger.to_state is not none }}`.
  Wer den alten Filter in eigenen Automationen hat, passt ihn an. / **Filter in the example automations:** The filter `not_from: [unavailable, unknown]`
  discarded the first alarm of a freshly set up event entity, which is `unknown` at that point.
  The correct filter is `not_from: unavailable` with `not_to: [unavailable, unknown]` and the
  condition `{{ trigger.from_state is not none and trigger.to_state is not none }}`.
  If your own automations use the old filter, please adjust it.

### Dokumentation

- Alarmsensor, Zusage und Absage sind inzwischen in einer Liveumgebung mit einem echten
  FF Agent getestet. Die README nennt das. / The alarm sensor, accepting and declining have
  now been tested live against a real FF Agent. The README says so.
- README: Neuer Abschnitt „Automationen testen“ mit Hinweisen zum Test, zum kurzen Aus und
  Wieder-an bei einem echten Alarm und Beispielen. Neu: Abschnitt „Geplante Probealarme“ mit
  Einrichtung, Zahl x und den Grenzen der Erkennung. Entitäten, Actions, Optionen und Blueprints
  aktualisiert. / README: New section "Testing automations" with notes on the test, on the brief
  off and on again for a real alarm, and examples. New section "Scheduled tests" with setup, the
  number x and the limits of recognition. Entities, actions, options and blueprints updated.

## [1.0.0] – 2026-10-18

Erste stabile Version, Funktionsumfang wie 0.4.0. Test- und Echtalarm aus FF Agent sind beim
Entwickler über ntfy erfolgreich angekommen. Zusagen und Absagen sind noch nicht gegen ein
echtes FF Agent geprüft. Rückmeldungen dazu bitte als Issue.

**Update:** Nach dem Update Home Assistant neu starten.

### Geändert

- HACS soll den Branch `main` nicht zur Installation anbieten (`hide_default_branch`). Der
  Update-Dialog zeigt Versionsnummern statt Commit-Kennungen, seit 0.4.0 ein reguläres
  Release ist.

### Dokumentation

- Fehlerbehebung: neuer Eintrag für den Fall, dass HACS statt einer Versionsnummer eine
  Zeichenfolge wie `7192103` zeigt.

### English

First stable release, same features as 0.4.0. A test alarm and a real alarm from FF Agent
have arrived successfully through ntfy on the developer's system. Accepting and declining
have not yet been checked against a real FF Agent. Please report your results as an issue.

**Update:** After updating, restart Home Assistant.

#### Changed

- HACS should not offer the branch `main` for installation (`hide_default_branch`). The
  update dialog shows version numbers instead of commit identifiers since 0.4.0 became a
  regular release.

#### Documentation

- Troubleshooting: new entry for when HACS shows a string such as `7192103` instead of a
  version number.

## [0.4.0] – 2026-10-18

Erste reguläre Version (bisher nur Vorabversionen). Test- und Echtalarm aus FF Agent sind beim Entwickler über ntfy erfolgreich angekommen; Zusagen und Absagen sind noch nicht gegen ein echtes FF Agent geprüft.

**Update:** Nach dem Update Home Assistant neu starten **und die Seite im Browser hart neu
laden** (Strg+F5, am Mac Cmd+Umschalt+R). In der Companion-App die App neu starten bzw.
den Frontend-Cache in den App-Einstellungen leeren. Sonst zeigen Dialoge der Integration
unter Umständen keinen oder alten Text.

### Geändert

- **Standortquelle statt Standort-Entität:** Das optionale Feld „Standort-Entität“ ist durch
  die Pflicht-Auswahl „Standortquelle“ ersetzt, im Einrichtungsschritt „Zusage: Verkehrsmittel
  und Standort“ und unter „Konfigurieren“. Zur Auswahl stehen „Kein Standort“ (Standard),
  „Zuhause-Position von Home Assistant“ (wird beim Zusagen gelesen), „Koordinaten manuell
  eingeben“ (Breiten- und Längengrad in Dezimalgrad) und „Person oder Geräte-Tracker
  (Live-Standort)“. Bestehende Einträge mit Standort-Entität laufen unverändert weiter.
  Wechsel der Quelle löscht die Werte der alten Quelle. Koordinaten sind in den Diagnosedaten
  geschwärzt und werden nie geloggt. Die Action `ff_agent.accept` mit `latitude` und
  `longitude` hat weiter Vorrang; die Absage sendet nie einen Standort.
- **Neues Symbol:** Das Symbol der Integration ist jetzt ein Haus mit „FF“ auf rotem,
  abgerundetem Quadrat statt des schlichten „FF“-Quadrats. Es ist ein eigenes, allgemeines
  Motiv (kein Logo von FF Agent, Home Assistant oder HACS). Die Quelle liegt unter
  `docs/assets/logo.svg`, die README zeigt das Symbol oben.

### Dokumentation

- **README überarbeitet:** Neue Badge-Leiste (Release, Contributors, Issues, Discussions,
  HACS, Tests, Lizenz), Button „In HACS öffnen“ (My Home Assistant), Hinweisboxen zur
  Vorabversion und zum Datenschutz sowie ein Haftungsausschluss. Neu sind die Abschnitte
  „Probleme melden und Fragen“, „Mitmachen“, „Unterstützen“ und „Weiterführende Links“.
- **CONTRIBUTING.md:** Neue Datei mit Hinweisen zum Mitmachen.
- **GitHub Discussions:** Für Fragen eingeschaltet; die README verlinkt dorthin.

### English

First regular release (previously only pre-releases). A test alarm and a real alarm from FF Agent have arrived successfully through ntfy on the developer's system; accepting and declining have not yet been checked against a real FF Agent.

**Update:** After updating, restart Home Assistant **and hard-reload the page in the
browser** (Ctrl+F5, on a Mac Cmd+Shift+R). In the companion app, restart the app or clear
the frontend cache in the app settings. Otherwise the dialogs of the integration may show
no text or old text.

#### Changed

- **Location source instead of location entity:** The optional field "Location entity" is
  replaced by the required choice "Location source", in the setup step "Accepting: transport
  and location" and under "Configure". The choices are "No location" (default), "Home position
  of Home Assistant" (read when accepting), "Enter coordinates manually" (latitude and
  longitude in decimal degrees) and "Person or device tracker (live location)". Existing
  entries with a location entity keep working unchanged. Changing the source deletes the
  values of the old source. Coordinates are redacted in the diagnostics and are never logged.
  The action `ff_agent.accept` with `latitude` and `longitude` still takes precedence;
  declining never sends a location.
- **New icon:** The icon of the integration is now a house with "FF" on a red rounded
  square instead of the plain "FF" square. It is an original, generic motif (not a logo of
  FF Agent, Home Assistant or HACS). The source is `docs/assets/logo.svg`, and the README
  shows the icon at the top.

#### Documentation

- **README revised:** New badge bar (release, contributors, issues, discussions, HACS, tests,
  license), an "Open in HACS" button (My Home Assistant), notice boxes on the pre-release
  status and on privacy, and a disclaimer. New sections are "Issues and questions",
  "Contributing", "Support the project" and "Further resources".
- **CONTRIBUTING.md:** New file with notes on contributing.
- **GitHub Discussions:** Enabled for questions; the README links there.

## [0.3.0] – 2026-10-18 (Vorabversion)

Dritte Vorabversion. Ein Testalarm und ein echter Alarm aus FF Agent sind beim Entwickler über ntfy erfolgreich angekommen; Zusagen und Absagen sind noch nicht gegen ein echtes FF Agent geprüft.

**Update:** Nach dem Update Home Assistant neu starten **und die Seite im Browser hart neu
laden** (Strg+F5, am Mac Cmd+Umschalt+R). In der Companion-App die App neu starten bzw.
den Frontend-Cache in den App-Einstellungen leeren. Sonst zeigen Dialoge der Integration
unter Umständen keinen oder alten Text.

### Neu

- **Alarm zurücksetzen:** Neuer Button „Alarm zurücksetzen“ und neue Action
  `ff_agent.reset_alarm` schalten „Alarm aktiv“ sofort aus und beenden die Rücksetzzeit.
  „Letzter Alarm“ bleibt, und das 30-Sekunden-Fenster gegen Doppelalarme läuft weiter.
  Ohne aktiven Alarm passiert nichts; an FF Agent wird nichts gesendet.
- **Verkehrsmittel und Standort bei der Einrichtung:** Die Einrichtung fragt jetzt nach der
  Rückmelde-URL das Standard-Verkehrsmittel und die optionale Standort-Entität ab (Person
  oder Geräte-Tracker). Beides war bisher nur unter „Konfigurieren“ einstellbar und bleibt
  dort änderbar.

### Geändert

- **Neukonfiguration:** Die Auswahl des Alarmwegs heißt „Wie bekommt Home Assistant den
  Alarm?“ und nennt die Voraussetzungen (Cloud-Abo oder aus dem Internet erreichbare
  Adresse bzw. kostenlos über ntfy ohne Abo).
- **Kürzerer ntfy-Abschluss:** Der Abschlussdialog wiederholt die Werte für FF Agent nur
  noch, wenn die gewählte Entität eine andere Adresse hat als der Dialog davor. Sonst
  genügt ein Hinweis auf den Testalarm.

### Entfernt

- **Link „Besuchen“ in der Geräte-Info:** Das Gerät verweist nicht mehr auf eine Website.
  Der Link bestehender Geräte verschwindet nach dem Neustart bzw. Neuladen der Integration.

### Dokumentation

- Die README enthält jetzt die vollständige Anleitung auf Deutsch und auf Englisch in einer
  Datei (Sprachumschalter am Anfang) und ist redaktionell überarbeitet.

### English

Third pre-release. A test alarm and a real alarm from FF Agent have arrived successfully through ntfy on the developer's system; accepting and declining have not yet been checked against a real FF Agent.

**Update:** After updating, restart Home Assistant **and hard-reload the page in the
browser** (Ctrl+F5, on a Mac Cmd+Shift+R). In the companion app, restart the app or clear
the frontend cache in the app settings. Otherwise the dialogs of the integration may show
no text or old text.

#### Added

- **Reset alarm:** A new button "Reset alarm" and a new action `ff_agent.reset_alarm` turn
  "Alarm active" off right away and stop the reset time. "Last alarm" stays, and the
  30-second window against duplicate alarms keeps running. Without an active alarm nothing
  happens; nothing is sent to FF Agent.
- **Transport and location during setup:** After the mission reply URL, the setup now asks
  for the default transport and the optional location entity (a person or device tracker).
  Both could previously only be set under "Configure" and stay changeable there.

#### Changed

- **Reconfigure:** The choice of the alarm way is now called "How does Home Assistant
  receive the alarm?" and names the requirements (a cloud subscription or an address
  reachable from the internet, or free through ntfy without a subscription).
- **Shorter ntfy ending:** The final dialog only repeats the values for FF Agent if the
  chosen entity has another address than the dialog before. Otherwise a pointer to the test
  alarm is enough.

#### Documentation

- The README now contains the complete guide in German and English in one file, with a
  language switch at the top, and has been edited throughout.

#### Removed

- **"Visit" link in the device info:** The device no longer points to a website. The link
  on existing devices disappears after a restart or reload of the integration.

## [0.2.0] – 2026-10-18 (Vorabversion)

Zweite Vorabversion. **Noch nicht gegen ein echtes FF Agent getestet.** Besonders der
Weg über ntfy ist bisher nur mit Mocks geprüft, nicht gegen einen echten ntfy-Dienst und
nicht mit einem echten Alarm aus FF Agent.

**Update:** Nach dem Update Home Assistant neu starten. Bestehende Einträge laufen
unverändert über den Webhook weiter. Wer auf ntfy wechseln will, richtet die
Core-Integration ntfy ein und wählt unter „Neu konfigurieren“ den neuen Alarmweg.

### Behoben

- **Neutraler Hersteller in der Geräte-Info:** Die Geräte-Info zeigt jetzt
  „ha-ff-agent (inoffiziell)“ als Hersteller. Das Projekt ist ein inoffizielles
  Community-Projekt; die Integration nennt keinen Firmennamen von FF Agent.
- **Fundort der Rückmelde-URL:** Die URL steht in FF Agent nicht unter „Automatisierung“,
  sondern unter *Personen → (dein Name) → Bereich „Übung/Einsatz“ → „Weblinks für
  Einsatzmeldung“*. Korrigiert sind die Hilfetexte im Einrichtungsdialog (Deutsch und
  Englisch), die README und die Doku. Neu dokumentiert: Die URLs gelten je Person für den
  jeweils aktiven Einsatz, und Zu- und Absage gehen nur, wenn die Person dafür alarmiert
  wurde.

### Neu

- **Verkehrsmittel zu Fuß und Fahrrad:** Neben `car` (Auto) gibt es `feet` (zu Fuß) und
  `bicycle` (Fahrrad), in der Action `ff_agent.accept` und als Standard-Verkehrsmittel in
  den Optionen. An FF Agent gehen `CAR`, `FEET` und `BICYCLE`.
- **Alarm über ntfy:** Ohne Home Assistant Cloud und ohne eigene Internetadresse kommt der
  Alarm jetzt kostenlos über den Dienst ntfy. FF Agent ruft per GET eine ntfy-Adresse auf,
  die Core-Integration ntfy holt die Meldung ab, und FF Agent in Home Assistant wertet ihre
  Event-Entität aus. Neustarts, Reloads und Verbindungsabbrüche lösen in aller Regel keinen
  Fehlalarm aus (seltene Ausnahmen siehe README, „Grenzen von ntfy“). Fehlt die
  ntfy-Entität, erscheint eine Reparatur-Meldung; ein neues Abo mit demselben Thema
  übernimmt die Einrichtung selbst. Im ntfy-Modus ist kein Webhook offen (ADR 0003).
- **Verständliche Hilfe, wenn Home Assistant nicht erreichbar ist:** Die Einrichtung fragt
  „Nutzt du Home Assistant Cloud?“ und führt je Weg mit nummerierten Schritten und Links
  durch die Einrichtung. Statt einer Sackgasse gibt es „Erneut prüfen“, „Stattdessen ntfy
  nutzen“ und „Trotzdem fortfahren“.
- **Weg wechseln:** Unter „Neu konfigurieren“ lässt sich der Alarmweg in beide Richtungen
  wechseln; „Neue geheime Adresse erzeugen“ gilt für Webhook und ntfy.
- Bestehende Einträge werden beim Update automatisch übernommen und bleiben beim Webhook
  (Config-Eintrag Version 1.2).

### Bekannte Einschränkungen

Details in der README unter „Bekannte Einschränkungen“ und „Grenzen von ntfy“. Die
wichtigsten:

- Testalarm und echter Alarm sind in Home Assistant nicht unterscheidbar.
- ntfy: Ein Alarm während einer Unterbrechung der ntfy-Verbindung geht verloren.
- Zu- und Absage gehen nur, wenn die Person für den aktiven Einsatz alarmiert wurde. Eine
  Antwort mit Status 2xx heißt nur „gesendet“, nicht sicher „verbucht“.
- Einsatzdetails gibt es noch nicht.

## [0.1.0] – 2026-10-17 (Vorabversion)

Erste Version. **Noch nicht gegen ein echtes FF Agent getestet.** Deshalb ist sie in
HACS als Vorabversion (Beta) markiert.

### Neu

- **Einrichtung über die UI:** ein Eintrag je Person, mit der persönlichen Rückmelde-URL
  aus FF Agent. Die Webhook-Adresse ermittelt die Integration automatisch: Nabu Casa,
  externe URL oder intern.
- **Alarm-Eingang** über einen persönlichen Webhook aus FF Agent (GET oder POST),
  optional mit Zusatz-Token im Header.
- **Entitäten:**
  - Event „Alarm“
  - Binary-Sensor „Alarm aktiv“ mit einstellbarer Rücksetzzeit
  - Sensoren „Letzter Alarm“ und „Letzte Rückmeldung“
  - Buttons „Zusagen“ und „Absagen“
- **Actions** `ff_agent.accept` (mit Verkehrsmittel und optionalem Standort) und
  `ff_agent.reject`.
- **Optionen und Neu konfigurieren:** Token-Pflicht, Rücksetzzeit, Verkehrsmittel,
  Standort-Entität; neue Rückmelde-URL; Webhook-Zugang neu erzeugen.
- **Datenschutz:** Webhook-Aufrufe werden nur in ihrer Form erfasst, nie mit Werten.
  Diagnose und Logs sind redigiert.
- Deutsche und englische Übersetzung, README mit Einrichtungsanleitung.

### Bekannte Einschränkungen

Siehe README, Abschnitt „Bekannte Einschränkungen“. Die wichtigsten:

- Testalarm und echter Alarm sind in Home Assistant nicht unterscheidbar.
- Einsatzdetails gibt es noch nicht.
- Belegt ist nur das Verkehrsmittel „Auto“.
- Eine Antwort mit Status 2xx heißt nur „gesendet“, nicht sicher „verbucht“.

[Unreleased]: https://github.com/rauchstefan/ha-ff-agent/compare/v1.2.4...HEAD
[1.2.4]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.2.4
[1.2.3]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.2.3
[1.2.2]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.2.2
[1.2.1]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.2.1
[1.2.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.2.0
[1.1.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.1.0
[1.0.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v1.0.0
[0.4.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.4.0
[0.3.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.3.0
[0.2.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.2.0
[0.1.0]: https://github.com/rauchstefan/ha-ff-agent/releases/tag/v0.1.0
