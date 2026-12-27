# Plan 261227: Verkehrsmittel beim Zusagen wählen

- **TODO:** 261017-zusage-standort-transport, Teil 2 (Funktionspaket 5/7), ein eigener PR,
  Squash-Merge nach Gate.
- **Ziel:** Eine Select-Entität „Verkehrsmittel“ auf dem Gerät bestimmt, was „Zusagen“ an FF Agent
  sendet (Entscheidung des Nutzers, 2026-12-26).
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen:
  `entity-translations`, `icon-translations`, `parallel-updates`.

**Nicht-Ziele:** kein Button je Verkehrsmittel, keine Änderung an den Blueprints, kein neuer
Konfigurationsschritt, keine neue Option, keine Änderung an der Absage oder am Standort.

## Verhalten

| Thema | Festlegung |
|---|---|
| Werte | `car` Auto / Car, `feet` Zu Fuß / On foot, `bicycle` Fahrrad / Bicycle (`TRANSPORTS`) |
| Option „Standard-Verkehrsmittel“ | Bleibt. Sie ist der Ausgangswert der Entität. Die Auswahl ändert die Option nicht und lädt nichts neu |
| Dauer | Eine Auswahl gilt **12 Stunden ab der letzten Auswahl**, danach gilt wieder der Standard |
| Auswahl des Standardwerts | Beendet die Abweichung sofort |
| Standard in den Optionen geändert | Der neue Standard gilt sofort, eine laufende Auswahl verfällt |
| Neustart, Reload | Auswahl und Ablaufzeit bleiben erhalten; die Frist beginnt nicht neu |
| Button „Zusagen“ | Sendet den Wert der Entität |
| Action `ff_agent.accept` ohne `transport` | Sendet ebenfalls den Wert der Entität |
| Action mit `transport` | Die Angabe gewinnt und ändert die Entität nicht |
| Absage | Sendet wie bisher kein Verkehrsmittel |
| Blueprint-Knopf „Zusagen“ | Ruft die Action ohne `transport` auf, folgt also der Entität |
| Auswahl nach der Zusage | Sendet nichts. Zum Ändern erneut „Zusagen“ drücken |
| Simulierter Alarm | Auswahl möglich und bleibt danach bestehen; Zusagen ist wie bisher gesperrt |
| Sichtbarkeit | Immer sichtbar, keine Kategorie |

### Begründungen

- **Rückfall überhaupt:** Eine vergessene Auswahl würde Wochen später still ein falsches
  Verkehrsmittel melden. Am Handy (Blueprint) sieht man die Entität beim Zusagen nicht.
- **Zeit statt Einsatzende:** „Einsatz aktiv“ endet nach der Rücksetzzeit (Standard 30 Minuten), nicht
  mit dem Einsatz. Eine Auswahl kurz vor diesem Zeitpunkt wäre beim Drücken schon weg. Reload,
  Tests und Probealarme bräuchten Sonderregeln. Eine feste Frist ist vorhersehbar.
- **12 Stunden:** reicht für „heute bin ich mit dem Rad unterwegs“ und endet vor dem nächsten Tag.
  **Restrisiko:** Bei einem zweiten Einsatz innerhalb der Frist gilt die Auswahl noch.
- **Kein Rückfall direkt nach der Zusage:** Ein Doppelklick sendete sonst als zweites den Standard und
  überschriebe womöglich die richtige Zusage.
- **Action wie Button:** Sonst sendeten Button und Handy-Knopf Verschiedenes. Wer die Entität nie
  benutzt, merkt keinen Unterschied, denn sie steht auf dem Standard.
- **Immer sichtbar:** Die Rückmelde-URL ist Pflicht und ein Standard immer vorhanden, das Zusagen ist
  also immer eingerichtet. Ohne Kategorie steht die Entität neben „Zusagen“ statt unter
  „Konfiguration“.
- **`EntryStore` statt `RestoreEntity`:** `reply.py` braucht den Wert auch bei deaktivierter Entität,
  und `RestoreEntity` sichert nur alle 15 Minuten und beim Beenden.

### Wiederholschutz anpassen

Heute wird jede zweite Zusage innerhalb von 10 s übersprungen und als Erfolg gemeldet. Wer „Auto“
zusagt, sofort auf „Fahrrad“ wechselt und erneut drückt, bekäme eine Erfolgsmeldung, obwohl nichts
gesendet wurde. Neu: Als Wiederholung gilt nur **gleiche Aktion und gleiches Verkehrsmittel**. Ein
anderer Standort allein bleibt eine Wiederholung. Bei der Absage zählt das Verkehrsmittel nicht.

**Annahme (unbelegt):** FF Agent übernimmt bei einer zweiten Zusage das neue Verkehrsmittel. Die Doku
sagt deshalb nur, dass erneut gesendet wird, und verweist auf die Kontrolle in FF Agent. Die Prüfung
kommt zu TODO 261018-test-zusage-absage.

### Blueprints und Release 1.0.0

Die Vorlagen bleiben unverändert. Mit 1.0.0 senden sie weiter den Standard, mit der neuen Version den
Wert der Entität. Ein Verweis auf die Select-Entität in den Vorlagen ist verboten, weil sie in 1.0.0
fehlt.

## Umsetzung

Pfade unter `custom_components/ff_agent/`, soweit nicht anders genannt.

1. **`const.py`:** `KEY_TRANSPORT = "transport"`, `TRANSPORT_SELECTION_HOURS = 12`,
   `SIGNAL_TRANSPORT = "ff_agent_transport_{entry_id}"` (ohne Daten).
2. **`models.py`:** `TransportChoice` (frozen dataclass, slots): `value`, `default` (Standard zum
   Zeitpunkt der Auswahl), `until` (UTC). `FFAgentData.transport: TransportSelection` als Pflichtfeld.
3. **`entry_store.py`:** Schlüssel `transport` mit `value`, `default`, `until` (ISO), Property
   `transport_choice`, Callback `async_set_transport_choice(choice | None)`; gespeichert wird nur bei
   einer Änderung. Beim Lesen prüfen: `value` und `default` in `TRANSPORTS`, `until` gültig und mit
   Zeitzone, sonst ignorieren. Ein Fehler hier darf `configured` und `windows` nicht verlieren:
   `_parse` kehrt heute vorzeitig zurück, wenn `windows` fehlt, deshalb vorher lesen.
   `STORAGE_VERSION` bleibt 1. `_as_dict` schreibt den Schlüssel nur bei vorhandener Auswahl.
4. **`transport.py`** (neu): `TransportSelection(hass, entry, store)`:
   - `current`: Auswahl, wenn sie gilt (`now < until` und `default` gleich dem heutigen Standard),
     sonst `configured_transport(entry.options.get(CONF_DEFAULT_TRANSPORT))`. Die Prüfung geschieht bei
     jedem Lesen, nicht nur über den Timer.
   - `async_start()`: ungültige Auswahl aus dem Store löschen, `until` auf höchstens jetzt + 12 h
     begrenzen (Uhr zurückgestellt), Timer mit `async_track_point_in_utc_time` stellen.
   - `async_select(value)`: gleich dem Standard: löschen; sonst mit neuer Frist speichern. Alten Timer
     abbrechen, Signal senden.
   - Ablauf: Auswahl löschen, Signal senden. `async_stop()` bricht nur den Timer ab
     (`HassJob` mit `cancel_on_shutdown=True` wie in `alarm.py`).
   - Logs höchstens auf DEBUG und ohne den Wert.
5. **`__init__.py`:** nach dem Laden des Stores anlegen und starten, vor Webhook bzw. ntfy;
   `async_on_unload(stop)`. `Platform.SELECT` in `PLATFORMS`.
6. **`select.py`** (neu): `TransportSelect(FFAgentEntity, SelectEntity)`, Key `KEY_TRANSPORT`,
   `_attr_options = list(TRANSPORTS)`, `current_option` aus `runtime_data.transport.current`,
   `async_select_option` ruft `async_select`; Signal in `async_added_to_hass`. `PARALLEL_UPDATES = 0`,
   keine Attribute. Ungültige Werte weist Home Assistant selbst ab.
7. **`reply.py`:** In `async_send_reply` ohne Angabe `entry.runtime_data.transport.current` verwenden.
   Der Wert steht beim Drücken fest, nicht erst nach dem Lock. `_last_success` um das gesendete
   Verkehrsmittel erweitern und wie oben vergleichen. Docstrings hier und in `button.py` anpassen.
8. **`diagnostics.py`:** im Block `reply` nur `transport_selected` (bool: weicht eine Auswahl vom
   Standard ab), weder Wert noch Ablaufzeit.
9. **`icons.json`:** `select.transport`: `mdi:car`; `state`: `feet` `mdi:walk`, `bicycle` `mdi:bicycle`.
10. **Übersetzungen** (de, en):
    - `entity.select.transport`: Name „Verkehrsmittel“ / „Mode of transport“, `state` wie in der
      Tabelle.
    - `data_description.default_transport` (drei Stellen): „Ausgangswert der Entität
      „Verkehrsmittel“. Wird beim Zusagen gesendet, solange dort und in der Action nichts anderes
      gewählt ist.“ / „Starting value of the entity "Mode of transport". Sent with an acceptance unless
      another one is chosen there or in the action.“
    - `services.accept`: Beschreibungen der Action und des Felds `transport` ebenso anpassen.
11. **Doku (`doku`):** README de und en: Zeile in „Entitäten“, 16 durch 17 ersetzen (je zwei Stellen,
    in der Aufzählung ein Select), Zeile „Zusagen“, Option „Standard-Verkehrsmittel“ (Einrichtung und
    Tabelle), Feld `transport` der Action, Wiederholschutz; kurzer Abschnitt mit 12-Stunden-Frist,
    „Auswahl sendet nichts“, Wirkung auf Handy-Knöpfe und Hinweis auf den Verlauf (siehe
    Datenschutz). CHANGELOG `[Unreleased]`, auch die Änderung bei der Action ohne `transport`.
    `docs/architektur.md`: Struktur, Entitätentabelle, Actions, Speicher, Wiederholschutz.
    `docs/quality-scale.md`.
12. **ADR 0002:** kein neues ADR. Im Punkt „Schutz vor Doppelklick“ ergänzen: „Seit 2026-12-27 zählt
    eine Zusage mit anderem Verkehrsmittel nicht als gleiche Rückmeldung
    (`docs/plaene/261227-verkehrsmittel.md`).“ Die Tabellenzeile zu `accept` auf die Entität beziehen.

## Datenschutz

- An FF Agent geht nichts Neues: dieselben drei Werte, nur beim Zusagen.
- Der Recorder speichert den Verlauf der Auswahl, daraus lassen sich Gewohnheiten ablesen. Die README
  nennt das und den Ausschluss über `recorder: exclude`.
- `.storage` enthält Wert und Ablaufzeit nur, solange die Auswahl gilt; mit dem Eintrag wird alles
  gelöscht.

## Testfälle

Neu `tests/test_select.py`:

1. Ohne Auswahl zeigt die Entität den Standard, auch bei altem Wert `CAR` und ungültiger Option.
2. Jeder Wert: Auswahl, „Zusagen“, Query enthält `CAR`, `FEET` bzw. `BICYCLE`. Die Auswahl allein
   löst keinen Request und keinen Reload aus, die Optionen bleiben gleich.
3. Action ohne `transport` folgt der Entität; mit `transport` gewinnt die Angabe, die Entität bleibt.
   Absage ohne Query.
4. Ablauf: kurz vor 12 h gilt die Auswahl, genau bei 12 h der Standard, Zustand ohne Zutun
   aktualisiert. Erneute Auswahl, auch desselben Werts, startet die Frist neu. Senden nach Ablauf bei
   ausgefallenem Timer: Standard.
5. Auswahl des Standardwerts beendet die Abweichung; kein alter Timer wirkt nach.
6. Reload und simulierter Neustart (Store neu geladen): Auswahl und ursprüngliche Ablaufzeit bleiben.
   Frist während des Stillstands abgelaufen: Standard.
7. Standard in den Optionen geändert: neuer Standard gilt, Auswahl weg. Andere Option geändert:
   Auswahl bleibt.
8. Uhr zurückgestellt: Die Auswahl gilt nach dem Laden höchstens weitere 12 h.
9. Store: Datei der Version 1.0.0 ohne den Schlüssel; kaputte Werte je Feld; `windows` und
   `configured` bleiben in jedem Fall erhalten. Auswahl ohne Termine legt die Datei an und übersteht
   den Neustart. Eintrag gelöscht: Datei weg.
10. Simulierter Alarm: Auswahl möglich, Zusage gesperrt ohne Request; danach sendet „Zusagen“ die
    Auswahl. Echter Alarm, Reset und Einsatzende ändern die Auswahl nicht.
11. Deaktivierte Entität ohne Auswahl: Zusage mit Standard. Unbekannter Wert: Fehler, nichts ändert
    sich. Zwei Einträge beeinflussen sich nicht.
12. Sichtbar (`hidden_by` leer) und ohne Kategorie, auch ohne Alarmweg und Termine.

Anpassen und ergänzen:

- `test_reply.py`: gleiche Zusage mit gleichem Verkehrsmittel wird übersprungen, mit anderem gesendet,
  nur anderer Standort übersprungen; Auto, Fahrrad, Auto sendet dreimal. Doppelklick bleibt ein Request.
- `test_blueprints.py`: Der Aufruf von `ff_agent.accept` enthält weiter nur `config_entry_id`.
- `test_entities.py` (17), `test_diagnostics.py`, `test_metadata.py` (Icon, Name, Werte de und en),
  `test_privacy_lifecycle.py` (Wert nicht im Log).

## Risiken

- **Falsches Verkehrsmittel durch vergessene Auswahl:** begrenzt durch die Frist und in der Doku genannt.
- **Erwartung „Auswahl ändert meine Zusage“:** Die Doku sagt, dass erneut zugesagt werden muss.
- **Verhalten der Action ohne `transport` ändert sich**, aber nur nach einer Auswahl. Im CHANGELOG
  nennen; wer ein festes Verkehrsmittel will, gibt es in der Action an.
- **Downgrade auf 1.0.0:** Die alte Version ignoriert den Schlüssel im Speicher.

## Definition of Done

- [ ] Verhalten wie in der Tabelle; alle Testfälle vorhanden.
- [ ] Ohne Benutzung der Entität sendet die Integration dasselbe wie 1.0.0.
- [ ] Blueprint-Dateien unverändert.
- [ ] Wert weder im Log noch in der Diagnose (außer dem Standard in den Optionen).
- [ ] Übersetzungen de und en vollständig; kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] README, CHANGELOG, `docs/architektur.md`, `docs/quality-scale.md` und ADR 0002 aktualisiert.
- [ ] TODO 261018-test-zusage-absage um die Annahme zur zweiten Zusage ergänzt.
- [ ] Beide pytest-Jobs, ruff, hassfest und HACS grün; Abdeckung mindestens 95 %.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
