# Plan 261227: Diagnose-Sensor „Alarmweg verbunden“

- **TODO:** 261226-verbindungssensor (Funktionspaket 4/7), ein eigener PR, Squash-Merge nach Gate.
- **Ziel:** Ein Binary-Sensor je Eintrag zeigt, ob Home Assistant auf dem eingerichteten Alarmweg
  gerade empfangen kann, soweit Home Assistant das selbst weiß.
- **Quality Scale:** Ziel bleibt Bronze mit den ausgewählten Silber-/Gold-Regeln. Betroffen:
  `entity-category`, `entity-device-class`, `entity-translations`, `icon-translations`.

**Nicht-Ziele:** kein Ping und kein Selbstaufruf der eigenen Adresse, kein Aufruf an FF Agent, kein
Repair-Issue bei Ausfall, keine Benachrichtigung, keine Änderung an der ntfy-Filterregel.

## Was der Sensor nie prüft

Ob der Webhook in FF Agent existiert, aktiv ist, die richtige Adresse und den richtigen Header hat
und ob die Person alarmiert wird. „Verbunden“ heißt nur: Die Seite von Home Assistant ist bereit.
Die ganze Kette prüft nur ein Testalarm von FF Agent. Dieser Satz steht in README und CHANGELOG.

## Geprüfte Schnittstellen

Gelesen über WebFetch (Auszüge) an Tag `2026.3.0` und `dev` von Core sowie an `main` von
`hass-nabucasa` und `aiontfy`. Die Bibliotheken wurden nicht in den Versionen geprüft, die Core
2026.3 festlegt.

| Punkt | Befund (2026.3.0 und dev gleich, wenn nicht anders genannt) |
|---|---|
| `cloud.async_is_connected(hass)` | `iot.connected`: echte Verbindung zum Cloud-Server, nicht nur Anmeldung |
| `cloud.async_listen_connection_change(hass, target)` | `@callback`, liefert die Abmeldung; `target` bekommt `CloudConnectionState.CLOUD_CONNECTED` oder `CLOUD_DISCONNECTED` |
| **Falle beim Trennen** | Das Signal kommt, **bevor** die Bibliothek ihren Zustand ändert. `async_is_connected` liefert dann noch `True`. Es zählt der übergebene Wert |
| `cloud.async_listen_cloudhook_change(hass, webhook_id, on_change)` | `@callback`, meldet nur Änderungen, nie den Anfangsstand; `on_change` bekommt den Eintrag (mit `cloudhook_url`) oder `None` |
| Cloud-Adresse vorhanden? | Keine öffentliche Abfrage ohne Nebenwirkung: `async_get_or_create_cloudhook` legt sonst eine an |
| Verlorene Cloud-Adresse | Wechsel des Cloud-Kontos leert alle Adressen, Abmelden allein nicht. HA beantwortet Aufrufe an unbekannte Adressen mit 200 und **verwirft sie still**. Neu angelegte Adressen sind immer andere |
| `EVENT_CORE_CONFIG_UPDATE` | feuert nach dem Setzen von `external_url`, auch bei anderen Änderungen |
| ntfy-Entität | „verfügbar“ heißt: Die Abo-Aufgabe ist nicht beendet. Geprüft wird alle 10 s, der Heartbeat dauert 60 s. Nach dem Start gilt sie bis zu 10 s ungeprüft als verfügbar, ein hängender Verbindungsversuch ebenfalls |

## Verhalten

| Alarmweg | an | aus (`reason`) | unbekannt (`reason`) | nicht prüfbar |
|---|---|---|---|---|
| Home Assistant Cloud | Cloud verbunden und Cloud-Adresse nicht als verloren bekannt | `cloud_disconnected`: getrennt, abgemeldet, Abo abgelaufen oder Cloud nicht geladen; `cloudhook_missing`: Adresse gelöscht oder ersetzt | nie | Verlust der Adresse, während der Eintrag nicht geladen war |
| Eigene Adresse | **nie** | `no_external_address`: In HA ist keine externe Adresse eingetragen | `not_verifiable`: Adresse eingetragen | DNS, Router, Zertifikat, Tunnel |
| ntfy | Entität vorhanden, Zustand nicht `unavailable` (`unknown` = noch keine Nachricht, zählt als an) | `ntfy_disconnected`: Zustand `unavailable` oder fehlt; `ntfy_entity_missing`: Entität fehlt, ist fremd oder deaktiviert | nie | ob FF Agent dasselbe Thema nutzt; Ausfall in den ersten rund 70 s |

- **Warum „unbekannt“ bei der eigenen Adresse:** Ein Selbstaufruf aus dem Heimnetz kann gelingen,
  obwohl FF Agent draußen scheitert, und umgekehrt. „An“ wäre falsche Sicherheit.
- **Rangfolge bei der Cloud:** `cloudhook_missing` vor `cloud_disconnected`, denn nur dort muss der
  Nutzer handeln.
- **Nicht verfügbar:** nur, solange der Eintrag nicht geladen ist (Standard von HA). Ein Ausfall des
  Wegs ist „aus“, sonst griffen Automationen auf `off` nicht.
- **Aufrufe ändern den Zustand nicht.** Ein eingegangener Alarm beweist nur die Vergangenheit.

**Attribute** (sonst keine): `alarm_path` (`home_assistant_cloud`, `own_address`, `ntfy`) und
`reason` (Wert aus der Tabelle, `None` bei „an“). Nie: Adresse, Webhook-ID, ntfy-Server, Thema,
`entity_id` der ntfy-Entität.

**Aktualisierung:** nur über Ereignisse, kein Polling. Cloud: beide Signale. Eigene Adresse:
`EVENT_CORE_CONFIG_UPDATE`. ntfy: `state_changed` der Entität; Umbenennen, Deaktivieren und ein neues
Abo laden den Eintrag schon heute neu.

**Reload und Neustart:** Der Stand wird neu ermittelt, nichts wird wiederhergestellt. Nach einem
Neustart steht der Sensor kurz auf „aus“, bis Cloud oder ntfy verbunden sind. Empfehlung in der
README für Automationen: `to: "off"` mit `for:` 10 Minuten.

**Wechsel über „Neu konfigurieren“:** Der Eintrag lädt neu; dieselbe Entität (gleiche `unique_id`,
gleiche Entity-ID) zeigt danach den neuen Weg.

**Sichtbarkeit** (Grundsatz „nicht Konfiguriertes ist versteckt“):

- Sichtbar mit Cloud-Adresse, ntfy oder externer Adresse.
- Beim Anlegen versteckt, wenn kein Alarmweg eingerichtet ist („Trotzdem fortfahren“: nur Zusagen
  und Absagen). Das ist genau der Fall `no_external_address`.
- Wird später ein Weg eingerichtet, erscheint er: `hidden_by: integration` wird entfernt.
  `hidden_by: user` bleibt.
- **Danach versteckt die Integration ihn nie wieder.** Fällt die externe Adresse weg, ist das ein
  Ausfall und muss sichtbar bleiben. Deshalb braucht es keinen Merker im Speicher.

## Umsetzung

Pfade unter `custom_components/ff_agent/`, soweit nicht anders genannt.

1. **`const.py`:** `KEY_ALARM_PATH_CONNECTED = "alarm_path_connected"`, `ATTR_ALARM_PATH`,
   `ATTR_REASON`, `SIGNAL_ALARM_PATH = "ff_agent_alarm_path_{entry_id}"`.
2. **`alarm_path.py`** (neu): `AlarmPath` und `PathReason` (StrEnum), `PathStatus` (frozen dataclass:
   `connected: bool | None`, `path`, `reason`; Property `configured` = `reason` ist nicht
   `no_external_address`), dazu `AlarmPathMonitor(hass, entry)`:
   - `status` (Property), `async_start()`, `async_stop()`. Jede Änderung sendet `SIGNAL_ALARM_PATH`.
   - **Cloud** (`data.cloudhook` wahr): `cloud` erst nach der Prüfung von `hass.config.components`
     importieren, wie in `webhook_url.py`. Zuerst anmelden, dann `async_is_connected` lesen. Im
     Signal nur den übergebenen Wert verwenden.
   - **Verlorene Adresse:** Ist der gemeldete Eintrag `None` oder weicht seine `cloudhook_url` von der
     gespeicherten ab, `cloudhook_url` im Eintrag auf `None` setzen (`async_update_entry`), `cloudhook`
     bleibt wahr. Diese Kombination heißt „verloren“ und übersteht einen Neustart. Nur schreiben, wenn
     Webhook-ID, `cloudhook` und eine gespeicherte URL noch zum angemeldeten Stand passen: „Neu
     konfigurieren“ löscht die alte Adresse, während der alte Eintrag noch läuft.
   - **Eigene Adresse:** nur den externen Teil prüfen. Dafür aus `async_probe_reachability` die
     Funktion `async_has_external_url(hass)` herauslösen (`webhook_url.py`).
   - **ntfy:** `runtime_data.source` gibt die Entität (neue Property `entity_id` an
     `NtfyAlarmSource`); ohne Quelle `ntfy_entity_missing`. Nach dem Entfernen (Quelle gestoppt,
     `running` falsch) ebenfalls. `_async_registry_updated` in `__init__.py` meldet das dem Monitor.
   - Logs höchstens auf DEBUG und nur mit `reason`.
3. **`models.py`, `__init__.py`:** `FFAgentData.path: AlarmPathMonitor | None`. In
   `async_setup_entry` nach der Quelle und vor den Plattformen starten, `async_on_unload(stop)`. Der
   Monitor läuft also auch bei deaktivierter Entität. Beim Start und bei jeder Änderung gilt: Ist
   `configured` wahr und die Entität `hidden_by: integration`, einblenden.
4. **`binary_sensor.py`:** `AlarmPathBinarySensor(FFAgentEntity, BinarySensorEntity)`,
   `BinarySensorDeviceClass.CONNECTIVITY`, `EntityCategory.DIAGNOSTIC`,
   `visible=status.configured`, Zustand und Attribute aus dem Monitor, Signal in
   `async_added_to_hass`.
5. **`config_flow.py`:** In `_async_reconfigure_source` führt auch eine verlorene Cloud-Adresse nach
   `async_step_cloud`. Sonst meldet „Neu konfigurieren“ ohne Änderung Erfolg und repariert nichts.
6. **`diagnostics.py`:** Block `alarm_path` mit `connected`, `path`, `reason`.
7. **`icons.json`:** `mdi:lan-pending`, `on`: `mdi:lan-connect`, `off`: `mdi:lan-disconnect`.
8. **Übersetzungen** unter `entity.binary_sensor.alarm_path_connected`:

   | Schlüssel | de | en |
   |---|---|---|
   | `name` | Alarmweg verbunden | Alarm path connected |
   | `alarm_path` (Name) | Alarmweg | Alarm path |
   | `home_assistant_cloud` | Home Assistant Cloud | Home Assistant Cloud |
   | `own_address` | Eigene Internetadresse | Own internet address |
   | `ntfy` | ntfy | ntfy |
   | `reason` (Name) | Grund | Reason |
   | `cloud_disconnected` | Home Assistant Cloud ist nicht verbunden | Home Assistant Cloud is not connected |
   | `cloudhook_missing` | Cloud-Adresse gelöscht, bitte neu konfigurieren | Cloud address deleted, please reconfigure |
   | `no_external_address` | Keine Internetadresse eingetragen | No internet address set |
   | `not_verifiable` | Von Home Assistant aus nicht prüfbar | Cannot be checked from Home Assistant |
   | `ntfy_disconnected` | ntfy ist nicht verbunden | ntfy is not connected |
   | `ntfy_entity_missing` | ntfy-Entität fehlt oder ist deaktiviert | ntfy entity is missing or disabled |

9. **Doku (`doku`):** README de und en: Zeile in „Entitäten“, die Anzahl 15 durch 16 ersetzen (je
   zwei Stellen, in der englischen Aufzählung drei Binary-Sensoren), kurzer Abschnitt mit der
   Verhaltenstabelle, dem Satz aus „Was der Sensor nie prüft“ und dem Beispiel mit `for:`; Verweis
   in „Fehlerbehebung“. CHANGELOG `[Unreleased]`. `docs/architektur.md`: Struktur, Entitätentabelle,
   Sichtbarkeitsregel, Zustand „Cloud-Adresse verloren“, Falle beim Trennen. `docs/quality-scale.md`.
10. **CI:** `tests/test_cloud_contract.py` auch im Job `pytest-min` ausführen. Der Test liest nur
    Quelltext und belegt die Cloud-Namen damit für 2026.3.1.

## Testfälle

`tests/common.py`: `patch_cloud` um `CloudConnectionState`, `async_listen_connection_change` und
`async_listen_cloudhook_change` erweitern, mit Helfern zum Auslösen. Neu `tests/test_alarm_path.py`:

1. Cloud verbunden: an. Trennen: aus, **während `async_is_connected` noch `True` liefert**.
   Wiederverbinden: an.
2. Cloud beim Setup getrennt oder nicht geladen: aus, `cloud_disconnected`, Setup gelingt.
3. Cloud-Adresse gelöscht, und Variante durch andere ersetzt: aus, `cloudhook_missing`; bleibt nach
   Reload und bei verbundener Cloud aus. „Neu konfigurieren“ ohne weitere Änderung legt eine neue an
   und schaltet auf an.
4. „Neu konfigurieren“ mit neuer Adresse sowie Wechsel zu ntfy: Das Löschen der alten Adresse
   verändert die neuen Daten nicht. Änderung an einer fremden Webhook-ID: keine Wirkung.
5. Eigene Adresse: unbekannt, `not_verifiable`; auch nach einem angenommenen Aufruf. Adresse
   entfernen: aus und weiter sichtbar. Wieder eintragen: unbekannt. Beides ohne Reload.
6. ntfy: Zeitstempel und `unknown` ergeben an; `unavailable`, Platzhalter mit `restored: true` und
   fehlender Zustand ergeben aus. Der Wechsel löst keinen Alarm aus.
7. ntfy-Entität fehlt beim Setup, wird entfernt, deaktiviert, wieder aktiviert, umbenannt; neues Abo
   desselben Themas: Zustand und Grund stimmen, das bestehende Repair-Issue bleibt unverändert.
8. Wechsel Cloud zu ntfy und zurück: gleiche Entity-ID, richtiger Weg, alte Quelle wirkt nicht mehr.
9. Sichtbarkeit: ohne Alarmweg versteckt; nach dem Einrichten sichtbar (Neu konfigurieren und externe
   Adresse ohne Reload); `hidden_by: user` bleibt; bestehender Eintrag nach dem Update sichtbar.
10. Entladen: nicht verfügbar, alle Listener abgemeldet. Zwei Einträge beeinflussen sich nicht.
11. Datenschutz: Attribute exakt `alarm_path`, `reason`, `device_class`, `friendly_name`; keine
    Geheimnisse in Zustand, Diagnose und Log, auch nicht beim Verlust der Cloud-Adresse.

Anpassen: `test_cloud_contract.py` (zwei Funktionen, beide Enum-Werte), `test_entities.py` (16),
`test_diagnostics.py`, `test_metadata.py` (Icon, Name, Übersetzung für jeden Wert beider Enums).

## Risiken

- **Missverständnis „alles in Ordnung“:** Hauptrisiko. Gegenmaßnahmen: „unbekannt“ statt „an“ bei der
  eigenen Adresse, Kategorie Diagnose, klarer Satz in der Doku.
- **ntfy meldet verzögert oder zu optimistisch.** Der Sensor spiegelt nur, die Doku sagt es.
- **Cloud-Adresse serverseitig weg oder verloren, während der Eintrag nicht geladen war:** nicht
  erkennbar, der Sensor zeigt „an“. Die Doku nennt es.
- **Kurzes „aus“** nach Neustart und bei Verbindungsabbrüchen: `for:` in Automationen.

## Definition of Done

- [ ] Verhalten je Alarmweg wie in der Tabelle; alle Testfälle vorhanden.
- [ ] Kein Netzwerkaufruf durch den Sensor; kein Geheimnis in Attributen, Diagnose oder Logs.
- [ ] README und CHANGELOG (de, en) sagen, dass die Einrichtung in FF Agent nicht geprüft wird, und
      nennen die nicht prüfbaren Fälle.
- [ ] Übersetzungen de und en vollständig; kein Herstellername, kein Link zur FF-Agent-Website.
- [ ] Beide pytest-Jobs, ruff, hassfest und HACS grün; Abdeckung mindestens 95 %.
- [ ] `docs/architektur.md` und `docs/quality-scale.md` aktualisiert.
- [ ] `tester` PASS, `reviewer` „freigegeben“. Kein Versionssprung.
