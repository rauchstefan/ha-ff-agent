# Plan 261227: Verkehrsmittel beim Zusagen wählen

- **TODO:** 261017-zusage-standort-transport, Teil 2 (Funktionspaket 5/7), ein eigener PR,
  Squash-Merge nach Gate.
- **Ziel:** Eine Select-Entität „Verkehrsmittel“ auf dem Gerät bestimmt, was „Zusagen“ an FF Agent
  sendet (Entscheidung des Nutzers, 2026-12-26).
- **Entscheidungen des Nutzers (2026-12-27):** Die Auswahl fällt nie zurück; die zuerst geplante
  Frist von 12 Stunden entfällt. Sie gilt überall: Button, Blueprint-Knopf und Action ohne
  Verkehrsmittel.
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen:
  `entity-translations`, `icon-translations`, `parallel-updates`.

**Nicht-Ziele:** kein Button je Verkehrsmittel, keine Änderung an den Blueprints, kein neuer
Konfigurationsschritt, keine neue Option, keine Änderung an der Absage oder am Standort.

## Verhalten

| Thema | Festlegung |
|---|---|
| Werte | `car` Auto / Car, `feet` Zu Fuß / On foot, `bicycle` Fahrrad / Bicycle (`TRANSPORTS`) |
| Option „Standard-Verkehrsmittel“ | Bleibt. Sie ist der Ausgangswert der Entität. Die Auswahl ändert die Option nicht und lädt nichts neu |
| Dauer | Eine Auswahl gilt **ohne Frist** bis zur nächsten Änderung, auch beim nächsten Einsatz |
| Auswahl des Standardwerts | Beendet die Abweichung sofort |
| Standard in den Optionen geändert | Der neue Standard gilt sofort, die Auswahl verfällt |
| Neustart, Reload | Die Auswahl bleibt erhalten |
| Button „Zusagen“ | Sendet den Wert der Entität |
| Action `ff_agent.accept` ohne `transport` | Sendet ebenfalls den Wert der Entität |
| Action mit `transport` | Die Angabe gewinnt und ändert die Entität nicht |
| Absage | Sendet wie bisher kein Verkehrsmittel |
| Blueprint-Knopf „Zusagen“ | Ruft die Action ohne `transport` auf, folgt also der Entität |
| Auswahl nach der Zusage | Sendet nichts. Zum Ändern erneut „Zusagen“ drücken |
| Simulierter Alarm | Auswahl möglich und bleibt danach bestehen; Zusagen ist wie bisher gesperrt |
| Sichtbarkeit | Immer sichtbar, keine Kategorie |

### Begründungen

- **Kein Rückfall:** Entscheidung des Nutzers. Die Auswahl ist damit vorhersehbar und ändert sich nie
  von selbst. **Restrisiko:** Eine vergessene Auswahl meldet Wochen später ein falsches
  Verkehrsmittel, und am Handy sieht man die Entität beim Zusagen nicht. Die README nennt das und
  zeigt den Weg über eine eigene Automation.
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
Ein Fehlschlag oder Abbruch beendet den Schutz: FF Agent kann die Anfrage trotzdem verarbeitet haben,
deshalb wird die nächste Rückmeldung immer gesendet.

**Annahme (unbelegt):** FF Agent übernimmt bei einer zweiten Zusage das neue Verkehrsmittel. Die Doku
sagt deshalb nur, dass erneut gesendet wird, und verweist auf die Kontrolle in FF Agent. Die Prüfung
kommt zu TODO 261018-test-zusage-absage.

### Blueprints und Release 1.0.0

Die Vorlagen bleiben unverändert. Mit 1.0.0 senden sie weiter den Standard, mit der neuen Version den
Wert der Entität. Ein Verweis auf die Select-Entität in den Vorlagen ist verboten, weil sie in 1.0.0
fehlt.

## Umsetzung

Pfade unter `custom_components/ff_agent/`, soweit nicht anders genannt.

1. **`const.py`:** `KEY_TRANSPORT = "transport"`.
2. **`models.py`:** `TransportChoice` (frozen dataclass, slots): `value`, `default` (Standard zum
   Zeitpunkt der Auswahl). `FFAgentData.transport: TransportSelection` als Pflichtfeld.
3. **`entry_store.py`:** Schlüssel `transport` mit `value` und `default`, Property
   `transport_choice`, Callback `async_set_transport_choice(choice | None)`; gespeichert wird nur bei
   einer Änderung. Beim Lesen prüfen: `value` und `default` in `TRANSPORTS`, sonst ignorieren. Ein
   Fehler hier darf `configured` und `windows` nicht verlieren: `_parse` kehrt vorzeitig zurück, wenn
   `windows` fehlt, deshalb vorher lesen. `STORAGE_VERSION` bleibt 1. `_as_dict` schreibt den
   Schlüssel nur bei vorhandener Auswahl.
4. **`transport.py`** (neu): `TransportSelection(entry, store)`, ohne Timer und ohne Signal:
   - `current`: Auswahl, wenn ihr `default` gleich dem heutigen Standard ist, sonst
     `configured_transport(entry.options.get(CONF_DEFAULT_TRANSPORT))`.
   - Beim Anlegen eine ungültige Auswahl aus dem Store löschen.
   - `async_select(value)`: gleich dem Standard: löschen; sonst speichern.
   - Der Wert wird nie geloggt.
5. **`__init__.py`:** nach dem Laden des Stores anlegen, vor Webhook bzw. ntfy.
   `Platform.SELECT` in `PLATFORMS`.
6. **`select.py`** (neu): `TransportSelect(FFAgentEntity, SelectEntity)`, Key `KEY_TRANSPORT`,
   `_attr_options = list(TRANSPORTS)`, `current_option` aus `runtime_data.transport.current`,
   `async_select_option` ruft `async_select` und schreibt den Zustand. `PARALLEL_UPDATES = 0`,
   keine Attribute. Ungültige Werte weist Home Assistant selbst ab.
7. **`reply.py`:** In `async_send_reply` ohne Angabe `entry.runtime_data.transport.current` verwenden.
   Der Wert steht fest, bevor die Zusage auf den Lock des Clients wartet. Wartet ein Knopfdruck
   schon vorher auf einen anderen Button (`PARALLEL_UPDATES = 1`), gilt der Wert, wenn er an der
   Reihe ist. `_last_success` um das gesendete Verkehrsmittel erweitern, wie oben vergleichen und
   direkt vor jeder Anfrage löschen; nur ein Erfolg setzt es wieder. Docstrings hier und in `button.py` anpassen.
8. **`diagnostics.py`:** im Block `reply` nur `transport_selected` (bool: weicht eine Auswahl vom
   Standard ab), nicht den Wert.
9. **`icons.json`:** `select.transport`: `mdi:car`; `state`: `feet` `mdi:walk`, `bicycle` `mdi:bicycle`.
10. **Übersetzungen** (de, en):
    - `entity.select.transport`: Name „Verkehrsmittel“ / „Mode of transport“, `state` wie in der
      Tabelle.
    - `data_description.default_transport` (drei Stellen): „Ausgangswert der Entität
      „Verkehrsmittel“. Wird beim Zusagen gesendet, solange weder dort noch in der Action etwas anderes
      gewählt ist. Ein anderer Standard ersetzt die Auswahl dort.“ / „Starting value of the entity "Mode of transport". Sent with an acceptance unless
      another one is chosen there or in the action.“
    - `services.accept`: Beschreibungen der Action und des Felds `transport` ebenso anpassen.
11. **Doku (`doku`):** README de und en: Zeile in „Entitäten“, 16 durch 17 ersetzen (je zwei Stellen,
    in der Aufzählung ein Select), Zeile „Zusagen“, Option „Standard-Verkehrsmittel“ (Einrichtung und
    Tabelle), Feld `transport` der Action, Wiederholschutz; kurzer Abschnitt mit
    „kein Rückfall, gilt auch beim nächsten Einsatz“,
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
- `.storage` enthält den Wert nur, solange er vom Standard abweicht; mit dem Eintrag wird alles
  gelöscht.

## Testfälle

Neu `tests/test_select.py`:

1. Ohne Auswahl zeigt die Entität den Standard, auch bei altem Wert `CAR` und ungültiger Option.
2. Jeder Wert: Auswahl, „Zusagen“, Query enthält `CAR`, `FEET` bzw. `BICYCLE`. Die Auswahl allein
   löst keinen Request und keinen Reload aus, die Optionen bleiben gleich.
3. Action ohne `transport` folgt der Entität; mit `transport` gewinnt die Angabe, die Entität bleibt.
   Absage ohne Query.
4. Kein Rückfall: Nach Tagen ohne Zutun gilt die Auswahl noch.
5. Auswahl des Standardwerts beendet die Abweichung.
6. Reload und simulierter Neustart (Store neu geladen): Die Auswahl bleibt.
7. Standard in den Optionen geändert: neuer Standard gilt, Auswahl weg. Andere Option geändert:
   Auswahl bleibt.
8. Entfällt (betraf die Frist).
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

- **Falsches Verkehrsmittel durch vergessene Auswahl:** vom Nutzer bewusst in Kauf
  genommen, in der Doku deutlich genannt.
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
