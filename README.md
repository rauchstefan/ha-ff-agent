# FF Agent für Home Assistant / FF Agent for Home Assistant

<img src="https://raw.githubusercontent.com/rauchstefan/ha-ff-agent/main/custom_components/ff_agent/brand/icon.png" width="128" alt="ha-ff-agent">

**Deutsch: FF Agent in Home Assistant, mit dem Feuerwehr-Alarm als Auslöser und Zusage oder
Absage per Knopfdruck.** Custom-Integration für [Home Assistant](https://www.home-assistant.io/),
gelistet im Standard-Store von [HACS](https://hacs.xyz/) (Suche nach „FF Agent“). FF Agent ist
eine Alarmierungs- und Einsatzsoftware für Feuerwehren und Hilfsorganisationen. Der Alarm kommt
über Home Assistant Cloud, eine eigene Adresse oder kostenlos über ntfy.

**English: FF Agent in Home Assistant, with fire brigade alarms as automation triggers and
accept or decline at the tap of a button.** Custom integration for
[Home Assistant](https://www.home-assistant.io/), listed in the
[HACS](https://hacs.xyz/) default store (search for "FF Agent"). FF Agent is alerting and
mission software for fire brigades and emergency services. Alarms arrive through Home Assistant
Cloud, your own address, or free through ntfy.

[![GitHub Release][releases-shield]][releases-url]
[![Contributors][contributors-shield]][contributors-url]
[![Issues][issues-shield]][issues-url]
[![Discussions][discussions-shield]][discussions-url]
[![HACS Default][hacs-shield]][hacs-url]
[![Installations][installs-shield]][installs-url]
[![Tests][ci-shield]][ci-url]

[![License: AGPL-3.0-or-later][license-shield]][license-url]
![Made with Python][python-shield]

[![In HACS öffnen / Open in HACS][my-hacs-badge]][my-hacs-url]

> [!NOTE]
> **Inoffizielles Community-Projekt, nicht mit dem Hersteller von FF Agent verbunden.**
> **Unofficial community project, not affiliated with the vendor of FF Agent.**
>
> **Live getestet:** Alarmsensor, Zusage und Absage funktionieren mit einem echten
> FF Agent. / **Tested live:** The alarm sensor, accepting and declining work with a real
> FF Agent.

**Sprache / Language:** [Deutsch](#deutsch) · [English](#english)

**Projektseite / Project page:** [rauchstefan.github.io/ha-ff-agent](https://rauchstefan.github.io/ha-ff-agent/)

---

# Deutsch

Inhalt: [Haftungsausschluss](#haftungsausschluss) · [Was die Integration tut](#was-die-integration-tut-und-was-nicht) ·
[Voraussetzungen](#voraussetzungen) · [Installation](#installation) ·
[Wie kommt der Alarm an?](#wie-kommt-der-alarm-an) ·
[Einrichtung](#einrichtung-schritt-für-schritt) ·
[Token-Absicherung](#optionale-token-absicherung) · [Optionen](#optionen) ·
[Neu konfigurieren](#neu-konfigurieren) · [Geplante Probealarme](#geplante-probealarme) ·
[Was löst was aus?](#was-löst-was-aus) ·
[Entitäten](#entitäten) · [Actions](#actions) ·
[Blueprints](#blueprints) · [Beispiele](#beispiel-automationen) · [Dashboard](#beispiel-dashboard) ·
[Automationen testen](#automationen-testen) ·
[Datenschutz](#datenschutz) ·
[Einschränkungen](#bekannte-einschränkungen) · [Einsatzkalender](#einsatzkalender) ·
[Entfernen](#entfernen) · [Fehlerbehebung](#fehlerbehebung) ·
[Probleme melden](#probleme-melden-und-fragen) · [Mitmachen](#mitmachen) ·
[Unterstützen](#unterstützen) · [Links](#weiterführende-links)

## Haftungsausschluss

> [!WARNING]
> Dies ist ein inoffizielles, unabhängiges Community-Projekt und nicht mit dem Anbieter von
> FF Agent verbunden. Marken- und Produktnamen gehören ihren jeweiligen Inhabern. Die
> Nutzung erfolgt auf eigenes Risiko. Die Integration ist **kein Ersatz** für die offizielle
> Alarmierung (Meldeempfänger/App). Es gibt keine Gewähr für Zustellung, Vollständigkeit
> oder Rechtzeitigkeit von Alarmen.

## Was die Integration tut und was nicht

<!-- docs-high-level-description -->
<!-- docs-data-update -->
<!-- docs-use-cases -->

Die Integration richtet sich an **Einsatzkräfte ohne Admin-Rechte in FF Agent**. Eine
Einrichtung gehört zu genau einer Person. Mehrere Personen in einem Haushalt legen mehrere
Einträge an.

**Sie tut:**

- Sie meldet jeden neuen Alarm (nach der Deduplizierung von 30 s) als **Event** an Home
  Assistant, getrennt nach „Alarm“ und „Probealarm“. Damit starten Automationen (Licht an,
  Benachrichtigung, Tor öffnen). Die Übersicht steht unter
  [Was löst was aus?](#was-löst-was-aus)
- Sie zeigt „Einsatz aktiv“ (mit Rücksetzzeit) und den Zeitpunkt des letzten Alarms.
- Sie erkennt **geplante Probealarme** in Zeitfenstern, die du einrichtest. Details unter
  [Geplante Probealarme](#geplante-probealarme).
- Sie sendet **Zusage und Absage** an FF Agent, per Button oder Action. Das gilt auch beim
  geplanten Probealarm.
- Sie zeigt auf Wunsch, **wann du zuletzt einem Einsatz zugesagt** hast, auch wenn du das in der
  FF-Agent-App getan hast. Dafür liest sie deinen persönlichen Kalender. Details unter
  [Einsatzkalender](#einsatzkalender).
- Sie schaltet „Einsatz aktiv“ auf Wunsch von Hand aus („Alarm zurücksetzen“), ohne FF Agent
  zu kontaktieren.
- Sie kann in Home Assistant allein einen Einsatz oder einen Probealarm **testen** („Einsatz
  testen“, „Probealarm testen“ oder die Action `ff_agent.simulate_alarm`), damit du deine
  Automationen prüfen kannst. Details unter [Automationen testen](#automationen-testen).

**Sie tut nicht:**

- Sie löst **in FF Agent** keine Alarme aus. Es gibt keinen Code für die WebAPI von FF Agent.
- Sie liefert **keine Einsatzdetails** (Stichwort, Ort, Alarmart). Der Alarm-Aufruf von FF
  Agent wird nur als „es gab einen Alarm“ gewertet.
- Sie unterscheidet nicht zwischen Testalarm, stillem Einsatz und echtem Alarm. Ein geplanter
  Probealarm wird nur an Uhrzeit und Anzahl erkannt. Dabei gilt auch ein echter Einsatz im
  Zeitfenster als Probealarm.

So funktioniert es: FF Agent ruft bei einem Alarm einen **persönlichen Webhook** auf. Er
zeigt entweder direkt auf Home Assistant (über Home Assistant Cloud oder eine eigene
Internetadresse) oder auf den kostenlosen Dienst **ntfy**, bei dem Home Assistant den Alarm
abholt. Für Zusage und Absage ruft Home Assistant deine **persönliche Rückmelde-URL** von FF
Agent auf. Der Alarm kommt immer per Push, abgefragt wird dafür nichts. Nur wenn du den
[Einsatzkalender](#einsatzkalender) einrichtest, ruft Home Assistant ihn regelmäßig ab.

## Voraussetzungen

<!-- docs-installation-instructions -->

- ein FF-Agent-Konto mit Zugriff auf „Automatisierung“ in der Web-UI
- Home Assistant 2026.3.0 oder neuer
- für den Alarm **eins von beiden** (siehe [Wie kommt der Alarm an?](#wie-kommt-der-alarm-an)):
  - Home Assistant ist **aus dem Internet erreichbar**: Home Assistant Cloud (Nabu Casa)
    oder eine eigene Internetadresse mit HTTPS, oder
  - die Core-Integration **ntfy** (kostenlos, Home Assistant muss dafür nicht von außen
    erreichbar sein)
- Zusage und Absage funktionieren auch ohne beides.

## Installation

<!-- docs-installation-instructions -->

**Über die HACS-Suche (empfohlen):** Die Integration ist im HACS-Standard-Store gelistet.
Du brauchst dafür kein Custom Repository.

1. In Home Assistant *HACS* öffnen, zu *Integrationen* wechseln und oben nach „FF Agent“
   suchen.
2. „FF Agent“ öffnen, die neueste Version (aktuell 1.2.4) wählen, herunterladen und
   Home Assistant neu starten.
3. Unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* „FF Agent“ wählen.

**Oder mit einem Klick:** Dieser Button öffnet die Repository-Seite in HACS auf deiner
eigenen Home-Assistant-Instanz.

[![In HACS öffnen][my-hacs-badge]][my-hacs-url]

**Alternative: als Custom Repository.** Nötig nur, wenn „FF Agent“ bei dir noch nicht in
der HACS-Suche erscheint, oder wenn du eine andere Version willst, etwa eine Vorabversion.

1. In HACS oben rechts das Menü (⋮) öffnen, *Benutzerdefinierte Repositories* wählen, die
   URL `https://github.com/rauchstefan/ha-ff-agent` eintragen und als Typ „Integration“
   hinzufügen.
2. „FF Agent“ öffnen, die gewünschte Version wählen, herunterladen und Home Assistant neu
   starten.
3. Unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* „FF Agent“ wählen.

**Manuell (dritte Option, ohne HACS):**

1. Den Ordner `custom_components/ff_agent` in das Verzeichnis `custom_components` deiner
   Home-Assistant-Konfiguration kopieren.
2. Home Assistant neu starten.
3. Die Integration wie oben hinzufügen.

> [!NOTE]
> **Nach jedem Update** (HACS und manuell): Home Assistant neu starten und die Seite im
> Browser hart neu laden (Strg+F5, am Mac Cmd+Umschalt+R). In der Companion-App die App neu
> starten bzw. den Frontend-Cache in den App-Einstellungen leeren. Sonst zeigen Dialoge der
> Integration unter Umständen keinen oder alten Text.
>
> **Neue Funktion zum Einrichten?** Bringt ein Update eine Funktion mit, die du erst einrichten
> musst, steht danach unter *Einstellungen → System → Reparaturen* ein Hinweis mit dem Weg dorthin,
> zum Beispiel für den Einsatzkalender. Er verschwindet, sobald die Funktion eingerichtet ist.
> Brauchst du sie nicht, wähle „Ignorieren“. Nach einer Neueinrichtung kommt kein solcher Hinweis.

## Wie kommt der Alarm an?

<!-- docs-high-level-description -->

Bei einem Alarm muss FF Agent deinem Home Assistant Bescheid geben. Dafür gibt es zwei
Wege; die Einrichtung fragt dich danach („Nutzt du Home Assistant Cloud?“) und führt dich
Schritt für Schritt durch den gewählten Weg. Wechseln kannst du später jederzeit unter
*Neu konfigurieren*.

- **Empfohlen: Home Assistant Cloud**, wenn du sie hast. Der Alarm kommt direkt, ohne
  weiteren Dienst, und du kannst das Zusatz-Token nutzen. Eine eigene Internetadresse geht
  genauso.
- **Kostenlose Alternative: ntfy.** FF Agent schickt den Alarm an den Dienst ntfy.sh, die
  Integration ntfy in Home Assistant holt ihn ab.

| Weg | Kosten | Von außen erreichbar | Zusatz-Token | Dritter sieht Alarmzeitpunkte |
|---|---|---|---|---|
| Direkt (Webhook) | Home Assistant Cloud: Abo; eigene Adresse: eigener Aufwand | ja | ja | Home Assistant Cloud (bei Cloud-Nutzung) |
| ntfy | kostenlos | nein | nein | ntfy.sh |

## Einrichtung Schritt für Schritt

<!-- docs-installation-parameters -->

1. **Rückmelde-URL kopieren.** In der FF-Agent-Web-UI unter *Personen → (dein Name) →
   Bereich „Übung/Einsatz“ → „Weblinks für Einsatzmeldung“* (die Seite heißt „URLs für
   Einsatzmeldung“) die Zusage-URL kopieren. Sie sieht so aus:
   `https://www.ff-agent.com/app2/missionreplies/<REPLY_ID>/accept?transport=CAR`.
   Akzeptiert werden auch die Absage-URL oder die blanke UUID. Die URLs gelten nur für diese
   Person und beziehen sich auf den jeweils aktiven Einsatz.
2. **Integration hinzufügen.** In Home Assistant *Integration hinzufügen → FF Agent*. Felder:
   - **Name:** Bezeichnung dieser Einrichtung, zum Beispiel dein Name. Der Name wird zum
     Gerätenamen und damit Teil der Entity-IDs.
   - **Rückmelde-URL (Zusage):** die kopierte URL.

   Danach fragt der Dialog „Rückmelde-URL prüfen?“. Die Prüfung ist freiwillig; ohne deine
   Auswahl sendet die Integration **nichts** an FF Agent.
   - **Ohne Prüfung fortfahren:** Es geht direkt weiter.
   - **Jetzt prüfen:** Home Assistant ruft einmal deine Absage-URL auf. **Wähle das nur, wenn für
     dich gerade kein Einsatz offen ist. Sonst sendet die Prüfung eine echte Absage in deinem
     Namen.** Ein Einsatz bleibt offen, bis er in FF Agent abgeschlossen ist. Bestanden ist die
     Prüfung, wenn FF Agent mit „kein passender Einsatz aktiv“ antwortet. Ob die URL wirklich zu
     dir gehört, zeigt sie nicht sicher. Ist in Home Assistant gerade ein Einsatz oder Probealarm
     aktiv, ist die Prüfung gesperrt.
3. **Zusage-Einstellungen wählen.** Der Schritt „Zusage: Verkehrsmittel und Standort“ fragt:
   - **Standard-Verkehrsmittel:** „Auto“, „Zu Fuß“ oder „Fahrrad“. Es ist der
     Ausgangswert der Entität „Verkehrsmittel“, mit der du es später umstellst.
   - **Standortquelle:** woher der Standort kommt, der bei jeder Zusage mitgesendet wird.
     Zur Auswahl stehen:
     - **Kein Standort** (Standard): Es wird kein Standort gesendet.
     - **Zuhause-Position von Home Assistant:** Die Position wird erst beim Zusagen gelesen,
       Änderungen gelten also sofort. Ist in Home Assistant keine Position gesetzt (0/0),
       wird ohne Standort zugesagt.
     - **Koordinaten manuell eingeben:** Im Folgeschritt „Zusage: Koordinaten“ trägst du
       Breitengrad (-90 bis 90) und Längengrad (-180 bis 180) in Dezimalgrad ein. Vorgeschlagen
       wird die Zuhause-Position von Home Assistant; gespeichert wird dann eine feste Kopie.
     - **Person oder Geräte-Tracker (Live-Standort):** Im Folgeschritt wählst du die Entität.
       Ihr aktueller Standort wird bei jeder Zusage mitgesendet. Hat sie gerade keinen
       Standort, wird ohne Standort zugesagt.

   Die Rückmelde-URL bleibt dabei unverändert; gespeichert werden nur UUID und Host.
   Verkehrsmittel und Standortquelle hängt die Integration bei jeder Zusage an. Jetzt wird
   nichts gesendet. Beide Angaben änderst du später unter *Konfigurieren*. Ein Wechsel der
   Quelle löscht die Werte der alten Quelle; andere Optionen bleiben. Bestehende Einträge
   mit einer Standort-Entität laufen unverändert weiter (sie gelten als Live-Standort).
4. **Alarmweg wählen.** Auf die Frage „Nutzt du Home Assistant Cloud?“ antwortest du mit
   „Ja (empfohlen)“ (weiter mit [Weg A](#weg-a-home-assistant-cloud-oder-eigene-adresse))
   oder „Nein“ (Hinweis auf ntfy, weiter mit [Weg B](#weg-b-ntfy-kostenlos)). Ist Home
   Assistant Cloud schon aktiv, sagt die Frage das, entscheidet aber nicht für dich.

### Weg A: Home Assistant Cloud oder eigene Adresse

1. **Erreichbarkeit.** Mit „Ja“ prüft die Einrichtung, wie Home Assistant erreichbar ist:
   - Home Assistant Cloud verbunden: Es entsteht eine Cloudhook-URL, zum Beispiel
     `https://hooks.nabu.casa/<...>`.
   - eigene Internetadresse (unter *Einstellungen → System → Netzwerk*):
     `https://<deine-externe-url>/api/webhook/<WEBHOOK_ID>`. Ist zugleich ein
     Home-Assistant-Cloud-Abo aktiv, verwendet die Einrichtung die Cloud-Adresse, auch
     über die Option „Ich habe eine eigene Internetadresse“.
   - Home Assistant Cloud eingerichtet, aber nicht verbunden: Der Dialog zeigt, was zu
     prüfen ist, mit „Erneut versuchen“ und „Stattdessen ntfy nutzen (kostenlos)“.
   - Nichts davon: Der Einrichtungsdialog „Home Assistant Cloud einrichten“ führt in
     nummerierten Schritten zur Cloud-Seite deines Home Assistant (Link im Dialog), zur
     Anmeldung und zurück zu „Erneut prüfen“. Die Cloud ist ein kostenpflichtiges Abo, das
     du zunächst kostenlos testen kannst. Ab Dezember 2026 heißt sie „Home Assistant
     Link“. Statt der Cloud kannst du auch eine eigene Internetadresse eintragen.
   - Keine Sackgasse: „Stattdessen ntfy nutzen (kostenlos)“ wechselt zu Weg B. „Trotzdem fortfahren (nur Zusagen und Absagen, Alarm später nachrüsten)“
     speichert die Einrichtung ohne Alarm; Zusagen und Absagen funktionieren, den Alarm
     rüstest du später unter *Neu konfigurieren* nach.

   Hinweis zu DS-Lite-Anschlüssen (viele Kabel- und Glasfaseranschlüsse): Dort ist eine
   Portfreigabe aus dem Internet meist nicht möglich. Nimm dann Home Assistant Cloud oder
   ntfy.
2. **Webhook in FF Agent anlegen.** In der FF-Agent-Web-UI *Automatisierung → Persönliche
   Webhooks → Webhook hinzufügen* und **jedes Feld** nach dieser Tabelle ausfüllen:

   | Feld in FF Agent | Wert | Begründung |
   |---|---|---|
   | Type | Alarm | einzige Auswahl |
   | Webhooktyp | Generischer Webhook | frei konfigurierbar, passt zu Home Assistant |
   | Name | frei, z. B. „Home Assistant“ | nur zur Anzeige in FF Agent |
   | Aktiv | an | sonst wird nichts aufgerufen |
   | auch für Testalarme | an (zum Testen) | Du kannst die ganze Kette prüfen. **Automationen laufen dann auch bei Testalarmen.** |
   | auch für Infoalarme | aus | Infoalarme sind keine Einsätze (Annahme, ungeprüft) |
   | auch für stille Einsätze | nach Wunsch, Vorschlag an | Du bist beteiligt. Wer nachts keine Durchsage will, filtert in der Automation. |
   | Zeitplan aktiviert | aus | Home Assistant soll jeden Alarm sehen. Zeitfenster lassen sich in Automationen genauer abbilden. |
   | Methode | POST | Home-Assistant-Standard für Webhooks, keine Daten in der URL. Home Assistant nimmt auch GET an. |
   | URL | die angezeigte Webhook-URL, mit `https://` | FF Agent muss sie von außen erreichen |
   | Basis-Authentifizierung | leer | wird nicht genutzt |
   | Header | optional, nur für die Token-Absicherung: `X-FF-Agent-Token` = angezeigtes Token | Erst eintragen und in der Diagnose prüfen, dann die Pflicht einschalten (siehe [Token-Absicherung](#optionale-token-absicherung)). |
   | Inhalt / Query-Parameter | leer | Platzhalter mit Einsatzdaten sind nicht belegt |

   FF Agent bricht Aufrufe nach 5 Sekunden ab. Home Assistant antwortet sofort.
3. **Testen.** Einen Testalarm auslösen lassen (Testalarme sind an). Danach muss in Home
   Assistant die Event-Entität „Alarm“ einen neuen Zeitstempel zeigen und „Einsatz aktiv“
   einschalten.

Ein Hinweis zu Mehrfachaufrufen: Mehrere Aufrufe innerhalb von 30 Sekunden nach dem
letzten anerkannten Alarm zählen als ein Alarm. Du darfst bis zu drei Webhooks in FF Agent
auf dieselbe Adresse zeigen lassen.

### Weg B: ntfy (kostenlos)

Der Einrichtungsdialog „Alarm über ntfy einrichten“ zeigt ein zufälliges, geheimes
**Thema** (32 Zeichen) und die fertige Adresse für FF Agent. Öffne die Links im Dialog am
besten in einem neuen Tab und lass den Dialog offen.

1. **Integration ntfy hinzufügen** (Link im Dialog). Die Dienst-URL `https://ntfy.sh`
   lässt du unverändert, Benutzername und Passwort bleiben leer. Ist ntfy schon
   eingerichtet, öffne die Integration ntfy und wähle „Thema hinzufügen“.
2. **Thema abonnieren:** „Thema eingeben“, das angezeigte Thema einfügen, als Anzeigename
   „FF Agent Alarm“. Ohne Anzeigenamen erscheint das geheime Thema als Name der Entität.
3. **In FF Agent einen Generischen Webhook anlegen** (*Automatisierung → Persönliche
   Webhooks → Webhook hinzufügen*): Type Alarm, Methode **GET**, URL
   `https://ntfy.sh/<thema>/trigger` (genau wie im Dialog angezeigt), Aktiv an, auch für
   Testalarme an (zum Testen), auch für Infoalarme aus, Zeitplan aus. Basis-Authentifizierung,
   Header, Inhalt und Query-Parameter bleiben **leer**.
4. **In der FF-Agent-Einrichtung „Erledigt, Entität suchen“ wählen.** Die Integration sucht
   die Entität des Themas selbst. Nur wenn sie nichts findet, wählst du sie aus (oder ein
   Thema, das du schon abonniert hast). Der Abschlussdialog wiederholt die Werte nur, wenn
   die gewählte Entität eine andere Adresse hat als angezeigt.
5. **Mit einem Testalarm prüfen:** „Einsatz aktiv“ springt an.

Die Reihenfolge ist wichtig: Erst abonnieren, dann in FF Agent eintragen. ntfy liefert
keine Meldung nach, die vor dem Abo kam. Auch „Doch Home Assistant Cloud nutzen“ ist im
Dialog jederzeit möglich.

## Optionale Token-Absicherung

<!-- docs-installation-parameters -->

Nur bei Weg A. Bei ntfy kommen eigene Header nicht beim Abonnenten an, dort ist das Thema
der einzige Schutz.

Die Webhook-URL allein ist das Geheimnis. Wer sie kennt, kann **ohne Token-Pflicht** einen
falschen „Einsatz aktiv“ auslösen. Hängst du sicherheitsrelevante Aktionen an den Alarm (Tor
öffnen, Tür entriegeln), schalte die Token-Pflicht ein. Die Integration erzeugt dafür bei
der Einrichtung immer ein Token.

1. Öffne beim Eintrag *Konfigurieren*. Dort stehen Header-Name `X-FF-Agent-Token` und das
   Token.
2. Trage in FF Agent im Webhook einen Header mit diesem Namen und Wert ein.
3. Löse einen Testalarm aus und lade die Diagnose herunter. Unter `stats` →
   `last_call` → `header_names` muss `x-ff-agent-token` stehen.
4. Schalte erst dann in den Optionen „Zusatz-Token verlangen“ ein.

Aufrufe ohne gültiges Token beantwortet Home Assistant mit 401 und verwirft sie. Dazu
erscheint eine Reparatur-Meldung („FF-Agent-Webhook-Aufruf abgelehnt“), die beim nächsten
angenommenen Aufruf verschwindet. Ein abgelehnter Alarm soll nicht unbemerkt bleiben.

Die Option ist standardmäßig **aus**, weil nicht belegt ist, dass Nabu Casa eigene Header
durchreicht. Kommt der Header dort nicht an, würde jeder Alarm verworfen. Zeigt die
Diagnose den Header nicht, lass die Option aus.

## Optionen

<!-- docs-configuration-parameters -->

*Einstellungen → Geräte & Dienste → FF Agent → Konfigurieren.* Der Dialog ist ein Menü mit
drei Punkten: **Allgemeine Einstellungen** (dieser Abschnitt), **Regelmäßige Probealarme**
(siehe [Geplante Probealarme](#geplante-probealarme)) und **Einsatzkalender** (siehe
[Einsatzkalender](#einsatzkalender)). Unter „Allgemeine Einstellungen“ zeigt der
Dialog die
aktuelle Webhook-URL, die Art der Adresse, den Header-Namen und das Token. Bei ntfy zeigt
er stattdessen die ntfy-Entität und die Adresse für FF Agent; den Schalter
„Zusatz-Token verlangen“ gibt es dort nicht (ein gesetzter Wert bleibt für einen Wechsel
zurück erhalten).

| Option | Bedeutung |
|---|---|
| Zusatz-Token verlangen | Wie oben. Standard: aus. |
| Rücksetzzeit „Einsatz aktiv“ | Minuten ohne neuen Alarm, nach denen „Einsatz aktiv“ ausgeht (1 bis 1440, Standard 30). Ein neuer Alarm startet die Zeit neu. Für „Probealarm aktiv“ gilt sie nicht. |
| Standard-Verkehrsmittel | Ausgangswert der Entität „Verkehrsmittel“: „Auto“, „Zu Fuß“ oder „Fahrrad“. Ein anderer Standard gilt sofort und ersetzt die Auswahl dort. Siehe [Verkehrsmittel wählen](#verkehrsmittel-wählen). |
| Standortquelle | „Kein Standort“ (Standard), „Zuhause-Position von Home Assistant“ (wird beim Zusagen gelesen), „Koordinaten manuell eingeben“ (Breiten- und Längengrad in Dezimalgrad) oder „Person oder Geräte-Tracker (Live-Standort)“. Ein Wechsel der Quelle löscht die Werte der alten Quelle. Bestehende Einträge mit Standort-Entität laufen unverändert weiter. |

> [!IMPORTANT]
> Das Speichern der Optionen lädt die Integration neu. Ein gerade aktiver Alarm
> wird dabei **zurückgesetzt** („Einsatz aktiv“ geht aus, das Zeitfenster gegen Doppelalarme
> ist wieder offen; „Probealarm aktiv“ geht ebenfalls aus, die Zähler der Termine bleiben).
> Ändere Optionen deshalb nicht mitten in einem Einsatz oder in einem Zeitfenster.

## Neu konfigurieren

<!-- docs-configuration-parameters -->

*Einstellungen → Geräte & Dienste → FF Agent → Drei-Punkte-Menü → Neu konfigurieren.*

- **Neue Rückmelde-URL (Zusage):** Nur ausfüllen, wenn sich die URL geändert hat, zum
  Beispiel nach dem Neuerzeugen der UUID in FF Agent. Leer bedeutet unverändert. Die
  bisherige URL wird nicht angezeigt. Gehört die neue URL zu einer anderen vorhandenen
  Einrichtung, bricht der Dialog ab. Eine neue URL kannst du wie bei der Einrichtung prüfen
  lassen. **Bei offenem Einsatz sendet die Prüfung eine echte Absage.**
- **Wie bekommt Home Assistant den Alarm?** Über Home Assistant Cloud oder eine eigene
  Internetadresse (empfohlen; Voraussetzung: ein Cloud-Abo oder eine aus dem Internet
  erreichbare Adresse, also IP-Adresse oder Domain) oder kostenlos über ntfy (kein Abo,
  Home Assistant muss nicht aus dem Internet erreichbar sein). Beim Wechsel führt dich
  derselbe Einrichtungsdialog wie bei der Einrichtung durch die Schritte. Danach den alten
  Webhook in FF Agent löschen. Ein Cloudhook wird beim Wechsel zu ntfy gelöscht. Bleibst
  du bei ntfy und änderst nur die Rückmelde-URL, speichert der Dialog direkt, ohne den
  ntfy-Dialog.
- **Neue geheime Adresse erzeugen:** Beim direkten Weg eine neue Webhook-Adresse und ein
  neues Token, bei ntfy ein neues Thema (die ruhende Webhook-Adresse und das Token werden
  dabei ebenfalls erneuert). Die alte Adresse funktioniert danach nicht mehr. Der Dialog
  zeigt die neuen Werte; trage sie in FF Agent ein. Ist die Token-Pflicht an, lehnt Home
  Assistant Alarme ab, bis der neue Header in FF Agent steht. Sinnvoll, wenn die Adresse
  bekannt geworden ist.
- Wurde die Einrichtung mit „Trotzdem fortfahren“ gespeichert (nur interne Adresse), und
  du hast inzwischen Home Assistant Cloud oder eine eigene Adresse: einfach *Neu
  konfigurieren* öffnen und speichern. Die Einrichtung erzeugt dann die erreichbare Adresse.

Auch ein Reconfigure mit Änderung **lädt die Integration neu und setzt einen laufenden
Alarm zurück.**

## Geplante Probealarme

Manche Probealarme kommen regelmäßig, zum Beispiel jeden Mittwoch um 19:00 oder am letzten
Samstag im Monat um 11:00. Dafür richtest du bis zu **drei Termine** ein. Kommt in einem
Zeitfenster eines Termins ein Alarm von FF Agent an, gilt er als **geplanter Probealarm**:
„Probealarm aktiv“ geht an und das Ereignis „Probealarm“ meldet sich. „Einsatz aktiv“ und das
Ereignis „Alarm“ bleiben still.

**Einrichten, ändern, löschen:** *Einstellungen → Geräte & Dienste → FF Agent → Konfigurieren →
Regelmäßige Probealarme.* Dort stehen *Termin hinzufügen*, *Termin ändern* und *Termin löschen*.
Gibt es mehrere Termine, fragt der Dialog zuerst, welcher gemeint ist. Die Übersicht zeigt je
Termin eine Zeile, zum Beispiel „Termin 1: jede Woche, Mittwoch, 19:00, 5 min, bis 4 Eingänge“.
Ohne Termin steht dort „Noch kein Termin eingerichtet“. Mit drei Terminen fehlt „Termin
hinzufügen“. Jeder Dialog speichert einen Termin. Speichern lädt die Integration neu (siehe
unten).

### Die Angaben je Termin

| Angabe | Bedeutung |
|---|---|
| Häufigkeit | jede Woche, oder der erste, zweite, dritte, vierte oder letzte Wochentag im Monat |
| Wochentag | Montag bis Sonntag |
| Beginn | Uhrzeit in der Zeitzone von Home Assistant |
| Länge des Zeitfensters | 1 bis 60 Minuten ab dem Beginn, Standard 5 |
| Weitere Alarme im Zeitfenster als echten Einsatz werten | Schalter. Aus: alle Alarme im Zeitfenster sind Probealarme. An: die Zahl x gilt |
| Eingänge, die als Probealarm gelten | die Zahl x, 1 bis 50. Nur mit eingeschaltetem Schalter |

Der Termin 19:00 mit 5 Minuten umfasst die Alarme von 19:00:00 bis vor 19:05:00.

### Die Zahl x

- **Ohne Zahl** (Schalter aus): Jeder Alarm im ganzen Zeitfenster gilt als Probealarm. „Einsatz
  aktiv“ geht im Zeitfenster nie an.
- **Mit Zahl x:** Die ersten x Eingänge im Zeitfenster sind Probealarm. Ab dem Eingang x+1 ist
  jeder weitere Alarm im Fenster ein echter Einsatz, und „Einsatz aktiv“ geht an. Bei x = 4 ist
  der 5. Eingang echt.

Ein Eingang ist ein angenommener Aufruf von FF Agent. Lösen zum Beispiel vier Gruppen bei einem
Probealarm je einen Eingang aus, trägst du x = 4 ein. Kommt ein fünfter Eingang im selben
Zeitfenster, gilt er als echter Einsatz.

**Die Zahl musst du selbst ermitteln.** Sie hängt von der Konfiguration in FF Agent und von
deiner Leitstelle ab. Lass den Schalter zuerst aus, warte den nächsten Probealarm deiner
Leitstelle ab und lies danach den Sensor „Eingänge beim letzten Probealarm (Termin 1)“ ab, bei anderen Terminen den passenden Sensor. Er zeigt alle Eingänge im
letzten Zeitfenster des Termins, auch die über x. Trage diese Zahl als x ein. Die Tests „Einsatz
testen“ und „Probealarm testen“ zählen dafür nicht mit.

> [!WARNING]
> **Ein echter Einsatz im Zeitfenster wird als Probealarm gewertet.** Home Assistant bekommt von
> FF Agent keine Einsatzdaten und kann einen Probealarm nicht von einem echten Einsatz
> unterscheiden. Das ist eine technische Grenze. Bis zur Zahl x gilt jeder Alarm im Zeitfenster
> als Probealarm, auch ein echter. Ohne Zahl gilt das ganze Fenster so. Im Zweifel prüfst du in
> FF Agent oder auf deinem Meldeempfänger. Zusagen und Absagen gehen auch beim geplanten
> Probealarm an FF Agent, wie bei jedem Alarm.

### So wird gezählt

- Jeder angenommene Eingang im Zeitfenster zählt, auch eine Wiederholung innerhalb von
  30 Sekunden. Zwei Webhooks in FF Agent auf dieselbe Adresse zählen doppelt. Abgelehnte Aufrufe
  (falsches Token) zählen nicht.
- Ein Eingang nach dem Ende des Zeitfensters ist ein echter Einsatz, auch wenn er nur Sekunden
  später kommt.
- „Probealarm aktiv“ endet mit dem Zeitfenster. Mit „Geplanten Probealarm zurücksetzen“ endet er
  früher; die Zählung läuft weiter.
- Ein Probealarm verlängert keinen laufenden Einsatz. Läuft schon ein Einsatz, bleibt „Einsatz
  aktiv“ bis zu seiner Rücksetzzeit an.
- Der Zähler übersteht Neustart und Reload. Das nächste Zeitfenster beginnt wieder bei 1.
- Die Zeitzone von Home Assistant wird bei jedem Eingang neu gelesen. Fällt der Beginn in die
  ausgelassene Stunde der Sommerzeit, startet das Fenster eine Stunde später. Ein Fenster über
  Mitternacht gehört zum Tag seines Beginns.

### Wenn du etwas änderst

| Änderung | Wirkung |
|---|---|
| Termin neu angelegt, sein Zeitfenster läuft gerade | gilt ab dem nächsten Eingang, frühere Eingänge zählen nicht nachträglich |
| Länge oder Zahl x geändert | der Zähler läuft weiter, die neue Zahl gilt ab dem nächsten Eingang |
| Wochentag, Uhrzeit oder Häufigkeit geändert | neues Zeitfenster, neuer Zähler |
| Termin gelöscht | Eingänge gelten ab sofort als echter Einsatz, sein Zähler ist weg |

Speichern lädt die Integration neu. Dabei gehen „Einsatz aktiv“ und „Probealarm aktiv“ aus, die
Zähler bleiben erhalten.

**Nach einem neuen Termin lädt Home Assistant die Integration etwa 30 Sekunden später noch einmal**,
weil dabei Entitäten aktiviert wurden. Ein Alarm oder Test, der in diesen 30 Sekunden beginnt, wird
dann zurückgesetzt. Teste also erst danach. Beim Ändern und Löschen gibt es kein zweites Neuladen.

Die Probealarm-Entitäten folgen den Terminen: Der erste Termin aktiviert sie, das Löschen des letzten
deaktiviert sie wieder (siehe [Entitäten](#entitäten)). „Letzter Probealarm“ zeigt seinen alten Wert
wieder, wenn du innerhalb von 7 Tagen einen neuen Termin anlegst, sonst „Unbekannt“ bis zum nächsten
Probealarm.

### Hinweise

- **Zeitfenster etwas länger wählen.** Ein Nachzügler nach dem Ende gilt als echter Einsatz.
- **Termine nicht überlappen lassen.** Überlappende Termine zählen
  getrennt, ein Eingang in der Überlappung zählt bei beiden. Überschreitet einer seine Zahl, gilt
  der Alarm als echt. „Probealarm aktiv“ endet mit dem spätesten beteiligten Zeitfenster.
- **Automationen auf „Einsatz aktiv“** starten im Zeitfenster nicht. Sie starten erst beim
  Eingang x+1, wenn „Einsatz aktiv“ angeht.
- **Automationen auf das Ereignis „Alarm“** starten im Zeitfenster ebenfalls erst beim Eingang
  x+1, ohne Zahl x gar nicht. **Das gilt auch, wenn der Eingang ein echter Einsatz ist.** Soll eine
  Automation auch dann laufen, wähle „Alarm“ **und** „Probealarm“ (Auslöser ab Version
  1.1.0):

```yaml
automation:
  - alias: "Alarm: Licht an (auch beim geplanten Probealarm)"
    mode: restart
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id:
            - event.ff_agent_alarm  # Ereignis "Alarm" des Eintrags
            - event.ff_agent_probealarm  # Ereignis "Probealarm" des Eintrags
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

- **`mode: restart`:** Eine Automation im Modus `single` startet nicht neu, solange ihr Lauf vom
  Probealarm noch wartet. Dann fehlt der Eingang x+1. Nimm `mode: restart`, wie es die Blueprints
  tun.
- **Blueprints:** Auch hier entscheidet die Auswahl der Ereignisse. Ohne „Probealarm“ bleibt es bei
  einem echten Einsatz im Zeitfenster still, bis die Zahl x überschritten ist. Der Eingang x+1
  läuft immer. Die Knöpfe der Handy-Meldung senden beim geplanten Probealarm wirklich an FF Agent.
  Details unter [Blueprints](#blueprints).

### Beispiel

Termin „jede Woche, Mittwoch, 19:00, 5 Minuten, bis 4 Eingänge“:

| Eingang | Wertung |
|---|---|
| 1. bis 4. im Zeitfenster (19:00:00 bis 19:04:59) | Probealarm, „Probealarm aktiv“ geht an, Ereignis „Probealarm“ |
| 5. im selben Zeitfenster | echter Einsatz, „Einsatz aktiv“ geht zusätzlich an, Ereignis „Alarm“ |
| ab 19:05:00 | echter Einsatz, außerhalb des Zeitfensters, Ereignis „Alarm“ |

## Was löst was aus?

Jeder neue Alarm meldet sich über **genau eines** von zwei Ereignissen (Event-Entitäten): „Alarm“
oder „Probealarm“. Das Attribut `simulated` sagt dazu, ob du ihn selbst in Home Assistant
ausgelöst hast.

### Was bei welchem Vorfall passiert

| Vorfall | Ereignis | Schaltet an | Zähler und „Letzter …“ | Geht etwas an FF Agent? |
|---|---|---|---|---|
| **Alarm von FF Agent außerhalb eines Zeitfensters** (echter Einsatz, auch Testalarm oder stiller Einsatz) | „Alarm“, `simulated: false` | „Einsatz aktiv“, bis zur Rücksetzzeit | Alarmzähler +1, „Letzter Alarm“ neu. Eine Zusage zählt bei „Zugesagte Einsätze“ | Ja, Zusage und Absage werden gesendet |
| **Geplanter Probealarm:** Eingang im Zeitfenster, höchstens die Zahl x oder ohne Zahl. **Auch ein echter Einsatz zählt hier so** | „Probealarm“, `simulated: false` | „Probealarm aktiv“, bis zum Ende des Zeitfensters | Alarmzähler und „Letzter Alarm“ bleiben. „Letzter Probealarm“ neu, „Eingänge beim letzten Probealarm“ +1. Eine Zusage zählt nicht als zugesagter Einsatz, außer es läuft gleichzeitig noch ein echter Einsatz („Einsatz aktiv“ ist an): Dann zählt sie für diesen | Ja, Zusage und Absage werden **wirklich** gesendet |
| **Eingang über der Zahl x** im Zeitfenster | „Alarm“, `simulated: false` | „Einsatz aktiv“, zusätzlich zu „Probealarm aktiv“ | wie beim Einsatz, dazu „Eingänge beim letzten Probealarm“ +1 | Ja |
| **„Einsatz testen“** oder `ff_agent.simulate_alarm` mit `kind: mission` (Standard) | „Alarm“, `simulated: true` | „Einsatz aktiv“, bis zur Rücksetzzeit | nichts ändert sich | Nein, Zusage und Absage sind bis zum Ende gesperrt |
| **„Probealarm testen“** oder `ff_agent.simulate_alarm` mit `kind: scheduled_test` (braucht einen Termin) | „Probealarm“, `simulated: true` | „Probealarm aktiv“, 5 Minuten | nichts ändert sich | Nein, Zusage und Absage sind bis zum Ende gesperrt |

Dazu gilt:

- **Wiederholungen melden sich nicht.** Ein weiterer Eingang derselben Art innerhalb von
  30 Sekunden löst kein Ereignis aus. Im Zeitfenster zählt er trotzdem bei „Eingänge beim letzten
  Probealarm“ mit. Folgt auf einen Probealarm ein echter Alarm, meldet er sich immer.
- **Ein Eingang von FF Agent beendet einen laufenden Test** und löst sein eigenes Ereignis aus. Läuft
  dagegen schon ein Alarm von FF Agent, wird ein Test abgelehnt, und es gibt kein Ereignis.
- **Neustart, Neuladen, Zurücksetzen, Zusagen und Absagen** lösen kein Ereignis aus. Auch das
  Anlegen und Löschen eines Termins nicht.
- **Ohne Probealarm-Termin** gibt es keine geplanten Probealarme: Jeder Alarm von FF Agent löst
  „Alarm“ aus. Das Ereignis „Probealarm“ ist deaktiviert, und „Probealarm testen“ wird mit einem
  Fehler abgelehnt.

### Wann der Auslöser „Alarm eingegangen“ startet

Er hört genau auf die Ereignisse, die du als Ziel wählst, und startet je Alarm einmal.

| Ziel | Einsatz und Eingang über x | Geplanter Probealarm | „Einsatz testen“ | „Probealarm testen“ |
|---|---|---|---|---|
| nur „Alarm“ | startet | **startet nicht** | startet | startet nicht |
| nur „Probealarm“ | startet nicht | startet | startet nicht | startet |
| „Alarm“ und „Probealarm“ | startet | startet | startet | startet |
| Gerät, Bereich oder Label | startet | startet | startet | startet (siehe unten) |

- **Nur „Alarm“ kann einen echten Einsatz auslassen:** Im Zeitfenster gilt er als Probealarm, bis die
  Zahl x überschritten ist. Wähle im Zweifel beide Ereignisse.
- **Gerät, Bereich und Label** umfassen nur aktive und sichtbare Entitäten. Ohne Probealarm-Termin ist
  „Probealarm“ deaktiviert, und es gibt keine geplanten Probealarme. Mit dem ersten Termin ist es
  dabei, ohne dass du die Automation änderst. Versteckst du ein Ereignis selbst, startet die
  Automation nur noch, wenn du es direkt wählst. Bei Bereich und Label müssen beide Ereignisse
  dazugehören, über ihr Gerät oder selbst.
- **Tests auslassen:** Die Bedingung `{{ not trigger.simulated }}` überspringt „Einsatz testen“ und
  „Probealarm testen“.

### Was die Blueprints tun

Auch hier wählst du die Ereignisse im Feld „Ereignisse“ (bei der Handy-Meldung „Ereignisse der
Person“).

| Vorfall | Licht und Durchsage | Handy-Meldung |
|---|---|---|
| Einsatz und Eingang über x | laufen, wenn „Alarm“ gewählt ist | kommt, wenn „Alarm“ gewählt ist; die Knöpfe senden an FF Agent |
| Geplanter Probealarm | laufen nur, wenn „Probealarm“ gewählt ist; Durchsage mit eigenem Vorspann | kommt nur, wenn „Probealarm“ gewählt ist, mit eigenem Vorspann; die Knöpfe senden **wirklich** an FF Agent |
| „Einsatz testen“ | laufen, wenn „Alarm“ gewählt und der Schalter „Auch bei „Einsatz testen““ an ist | kommt, wenn „Alarm“ gewählt ist; die Knöpfe senden nichts |
| „Probealarm testen“ | laufen, wenn „Probealarm“ gewählt ist; der Schalter gilt hier nicht | kommt, wenn „Probealarm“ gewählt ist; die Knöpfe senden nichts |
| „Ausführen“ in der Oberfläche | laufen immer, ohne Prüfung der Bedingungen, wie bei „Einsatz testen“ | kommt immer, wie bei „Einsatz testen“; die Knöpfe senden nichts |

## Entitäten

<!-- docs-supported-functions -->

Alle Entitäten gehören zu einem Gerät je Eintrag (Typ Dienst).

| Entität | Art | Verhalten |
|---|---|---|
| Alarm | Event | Event-Typ `alarm` bei jedem neuen Einsatz, beim Eingang über der Zahl x und bei „Einsatz testen“. Bei einem geplanten Probealarm bleibt es still. Ziel des empfohlenen [Auslösers „Alarm eingegangen“](#auslöser-alarm-eingegangen) für Automationen. Attribut `simulated`: `true` bei „Einsatz testen“, sonst `false`. Siehe [Was löst was aus?](#was-löst-was-aus) |
| Probealarm | Event | Event-Typ `scheduled_test` bei jedem geplanten Probealarm und bei „Probealarm testen“. **Auch ein echter Einsatz im Zeitfenster meldet sich hier**, bis die Zahl x überschritten ist. Attribut `simulated`: `true` bei „Probealarm testen“, sonst `false`. Deaktiviert, solange kein Termin eingerichtet ist. |
| Einsatz aktiv (früher „Alarm aktiv“) | Binary-Sensor | An beim echten Einsatz und bei „Einsatz testen“. Aus nach der Rücksetzzeit, mit „Alarm zurücksetzen“, nach Neustart oder Reload. Ein geplanter Probealarm schaltet sie nicht ein, erst der Eingang nach der Zahl x. Bei neuen Installationen heißt die Entität `binary_sensor.ff_agent_einsatz_aktiv`; bestehende behalten `binary_sensor.ff_agent_alarm_aktiv`. |
| Probealarm aktiv | Binary-Sensor | An beim geplanten Probealarm und bei „Probealarm testen“. Aus am Ende des Zeitfensters, bei „Probealarm testen“ nach 5 Minuten, mit „Geplanten Probealarm zurücksetzen“, nach Neustart oder Reload. Deaktiviert, solange kein Termin eingerichtet ist. |
| Letzter Alarm | Sensor (Zeitstempel) | Zeitpunkt des letzten als echt gewerteten Alarms. Geplante Probealarme und Tests zählen nicht. Bleibt nach einem Neustart erhalten. |
| Alarme gesamt | Sensor (Zähler) | Zahl aller als echt gewerteten Alarme, beginnend bei 0. Siehe [Alarme zählen](#alarme-zählen). |
| Alarme heute, Alarme diesen Monat, Alarme dieses Jahr | Sensor (Zähler) | Dieselbe Zählung für den laufenden Tag, Monat und das laufende Jahr. Springt um Mitternacht zum Beginn des nächsten Zeitraums auf 0. |
| Zugesagte Einsätze gesamt | Sensor (Zähler) | Zahl der gezählten Alarme, die du über Home Assistant zugesagt hast, solange „Einsatz aktiv“ an war; mit [Einsatzkalender](#einsatzkalender) auch Zusagen in der FF-Agent-App. Siehe [Zugesagte Einsätze zählen](#zugesagte-einsätze-zählen). |
| Zugesagte Einsätze heute, diesen Monat, dieses Jahr | Sensor (Zähler) | Drei Sensoren mit derselben Zählung für den laufenden Tag, Monat und das laufende Jahr. Maßgeblich ist der Zeitpunkt des Alarms, nicht der Zusage. |
| Letzter Probealarm | Sensor (Zeitstempel) | Zeitpunkt des letzten geplanten Probealarms. Bleibt nach einem Neustart erhalten. „Probealarm testen“ ändert ihn nicht. Deaktiviert, solange kein Termin eingerichtet ist. |
| Eingänge beim letzten Probealarm (Termin 1, 2, 3) | Sensor | Zahl aller Eingänge im letzten Zeitfenster des Termins, auch derer über der Zahl x. Zählt live mit. Kategorie Diagnose, vor dem ersten Eingang unbekannt. Je Termin deaktiviert, solange der Termin fehlt. |
| Letzte Rückmeldung via Home Assistant | Sensor | Ergebnis der letzten Rückmeldung, die Home Assistant gesendet hat: `Zugesagt`, `Abgesagt`, `Fehlgeschlagen` oder `Kein Einsatz offen` (FF Agent hat nichts eingetragen). Rückmeldungen aus der App stehen hier nicht. Hieß bis 1.1.0 „Letzte Rückmeldung“, in 1.2.0 „Letzte Rückmeldung (Home Assistant)“; bestehende Einträge behalten ihre Entity-ID. |
| Letzte Zusage via App und Home Assistant | Sensor (Zeitstempel) | Datum und Uhrzeit deiner letzten Zusage: Beginn des jüngsten Einsatzes in deinem Einsatzkalender oder Zeitpunkt deiner letzten Zusage über Home Assistant, je nachdem, was später ist. Deaktiviert ohne Kalender. Ersetzt den Binary-Sensor „Letzter Einsatz zugesagt (App und Home Assistant)“ aus 1.2.0. Siehe [Einsatzkalender](#einsatzkalender). |
| Verkehrsmittel | Select | „Auto“, „Zu Fuß“ oder „Fahrrad“: was beim Zusagen gesendet wird. Die Auswahl bleibt bis zur nächsten Änderung. Siehe [Verkehrsmittel wählen](#verkehrsmittel-wählen). |
| Zusagen | Button | Sagt mit dem gewählten Verkehrsmittel und optional Standort zu |
| Absagen | Button | Sagt ab |
| Alarm zurücksetzen | Button | Schaltet „Einsatz aktiv“ sofort aus und beendet die Rücksetzzeit. „Letzter Alarm“ bleibt, und das 30-Sekunden-Fenster gegen Doppelalarme läuft weiter: Eine Wiederholung desselben Alarms schaltet „Einsatz aktiv“ nicht wieder ein, ein neuer Alarm danach schon. Beendet „Einsatz testen“ und hebt seine Sperre auf. Ohne aktiven Einsatz passiert nichts, an FF Agent wird nichts gesendet. |
| Geplanten Probealarm zurücksetzen | Button | Schaltet „Probealarm aktiv“ sofort aus, vor dem Ende des Zeitfensters. Weitere Eingänge zählen weiter. Beendet „Probealarm testen“ und hebt seine Sperre auf. Ohne aktiven Probealarm passiert nichts. Deaktiviert, solange kein Termin eingerichtet ist. |
| Einsatz testen | Button | Löst einen Einsatz nur in Home Assistant aus, damit du deine Automationen testen kannst. Zusagen und Absagen sind gesperrt, bis er endet. Kategorie Diagnose. Siehe [Automationen testen](#automationen-testen). |
| Probealarm testen | Button | Löst einen Probealarm nur in Home Assistant aus, 5 Minuten lang. Sonst wie „Einsatz testen“. Kategorie Diagnose. Deaktiviert, solange kein Termin eingerichtet ist. |
| Alarmweg verbunden | Binary-Sensor | An, wenn Home Assistant auf dem eingerichteten Alarmweg empfangen kann, aus bei einem Ausfall, unbekannt bei einer eigenen Adresse. Prüft nicht die Einrichtung in FF Agent. Kategorie Diagnose. Versteckt, solange kein Alarmweg eingerichtet ist. Siehe [Alarmweg verbunden](#alarmweg-verbunden). |

Das sind 27 Entitäten. Ohne Probealarm-Termin sind acht davon **deaktiviert**: das Ereignis
„Probealarm“, „Probealarm aktiv“, „Letzter Probealarm“, die drei Eingangs-Sensoren, „Geplanten
Probealarm zurücksetzen“ und „Probealarm testen“. „Einsatz testen“ ist immer aktiv.
Ohne Einsatzkalender ist außerdem „Letzte Zusage via App und Home Assistant“ deaktiviert.
Die Regeln für Termine gelten für den Kalender genauso.

- **Automatisch:** Der erste Termin aktiviert die Probealarm-Entitäten, und jeder Termin seinen
  Eingangs-Sensor. Löschst du den letzten Termin, werden sie wieder deaktiviert.
- **Was du selbst deaktiviert oder ausgeblendet hast, bleibt so**, auch mit einem neuen Termin.
- **Von Hand aktivieren** geht auch ohne Termin, und es bleibt nach einem Neustart so. Legst du
  danach einen Termin an und löschst ihn wieder, werden auch diese Entitäten deaktiviert.
- **Finden:** *Einstellungen → Geräte & Dienste → Entitäten*, dort im Filter die deaktivierten
  Entitäten anzeigen lassen.

> **Deaktiviere das Ereignis „Probealarm“ nicht, solange ein Termin eingerichtet ist.** Im
> Zeitfenster meldet sich sonst gar kein Ereignis, **auch nicht bei einem echten Einsatz**, bis die
> Zahl x überschritten ist.

Die Entity-IDs beginnen mit dem Namen des Eintrags, zum Beispiel
`event.ff_agent_alarm` und `binary_sensor.ff_agent_einsatz_aktiv` (bei bestehenden Einträgen
bleibt `binary_sensor.ff_agent_alarm_aktiv`). Der Rest hängt von Name
und Sprache ab. Suche sie unter *Einstellungen → Geräte & Dienste → FF Agent → Gerät* und
wähle Entitäten in Automationen über die Oberfläche aus, statt IDs abzutippen.

### Alarme zählen

„Alarme gesamt“, „Alarme heute“, „Alarme diesen Monat“ und „Alarme dieses Jahr“ zählen jeden neuen
Alarm, der als echter Einsatz gewertet wird.

| Eingang | Zählt? |
|---|---|
| Alarm von FF Agent | Ja |
| **Testalarm von FF Agent** und stiller Einsatz | **Ja.** Home Assistant kann sie nicht von einem echten Alarm unterscheiden |
| Wiederholung innerhalb von 30 Sekunden | Nein |
| Geplanter Probealarm | Nein, erst der Eingang nach der Zahl x |
| „Einsatz testen“, „Probealarm testen“ und `ff_agent.simulate_alarm` | Nein |

- **Start bei 0:** Gezählt wird ab der Installation dieser Funktion. Frühere Alarme fehlen.
- **Tag, Monat und Jahr** richten sich nach der Zeitzone von Home Assistant. Es zählt der Zeitpunkt,
  zu dem der Alarm ankommt. Lief Home Assistant um Mitternacht nicht, stimmt der Wert nach dem Start.
- **Neustart und Neuladen** ändern die Zahlen nicht. Stürzt Home Assistant in der ersten Sekunde
  nach einem Alarm ab, kann dieser eine fehlen. Eine Wiederholung innerhalb von 30 Sekunden zählt
  noch einmal, wenn dazwischen ein Neustart oder Neuladen lag.
- **Zurücksetzen** kannst du die Zähler nicht. Wer den Eintrag löscht, löscht auch die Zähler.
- **Langzeitstatistik:** Alle vier eignen sich für die Karte „Statistikdiagramm“. Für „Einsätze je
  Monat“ genügt „Alarme gesamt“ mit dem Zeitraum *Monat* und dem Wert *Änderung*.

### Zugesagte Einsätze zählen

„Zugesagte Einsätze gesamt“, „… heute“, „… diesen Monat“ und „… dieses Jahr“ zeigen, wie viele der
[gezählten Alarme](#alarme-zählen) du zugesagt hast.

> [!IMPORTANT]
> **Ohne [Einsatzkalender](#einsatzkalender)** zählen nur Zusagen über Home Assistant: mit dem Button
> „Zusagen“, der Action `ff_agent.accept` oder dem Knopf in der Handy-Benachrichtigung. Sie zählen sofort,
> aber **nur, solange „Einsatz aktiv“ an ist**, also bis zum Ende der Rücksetzzeit (Standard 30 Minuten)
> oder bis zu „Alarm zurücksetzen“, einem Neustart oder Neuladen.
>
> **Mit Einsatzkalender** zählt zusätzlich jeder Alarm, dessen Einsatz in deinem Kalender erscheint, also
> auch eine Zusage in der FF-Agent-App. Details unter
> [Zusagen aus dem Kalender zählen](#zusagen-aus-dem-kalender-zählen).

- **Höchstens eins je Alarm:** Eine zweite Zusage, auch mit anderem Verkehrsmittel, zählt nicht
  noch einmal.
- **Die letzte Rückmeldung zählt:** Sagst du noch während desselben aktiven Einsatzes ab, wird die
  Zählung zurückgenommen. Sagst du danach wieder zu, zählt er wieder. Ohne Einsatzkalender ändert
  eine Absage nach dem Ende nichts mehr.
- **Nur erfolgreich gesendete Rückmeldungen:** Schlägt eine Zusage oder Absage fehl, bleibt die
  Zählung, wie sie war. Kam keine Antwort, ist offen, ob FF Agent die Rückmeldung erhalten hat.
  Sende sie dann noch einmal.
- **Zwei Alarme kurz nacheinander:** Die Rückmeldung gilt für den neuesten Alarm.
- **Tag, Monat und Jahr des Alarms:** Kommt der Alarm vor Mitternacht und deine Zusage danach, zählt
  sie zum Vortag.
- Tests aus Home Assistant und geplante Probealarme zählen nicht. Für Start bei 0, Neustart und
  Langzeitstatistik gilt dasselbe wie bei „Alarme zählen“.

#### Zusagen aus dem Kalender zählen

Mit eingerichtetem [Einsatzkalender](#einsatzkalender) vergleicht die Integration jeden Abruf mit den
Alarmen der letzten 14 Tage, mindestens mit dem letzten:

- **Der Einsatz erscheint im Kalender:** Der Alarm zählt als zugesagt, höchstens einmal, auch wenn du
  zusätzlich über Home Assistant zugesagt hast. Der Einsatz muss höchstens 30 Minuten vor und 5 Minuten
  nach dem Alarm beginnen.
- **Der Einsatz fehlt im Kalender:** Solange er nie darin stand, ändert sich nichts.
- **Der Einsatz verschwindet aus dem Kalender:** Fehlt er bei zwei Abrufen nacheinander, wird die Zählung
  zurückgenommen, auch wenn du über Home Assistant zugesagt hast. Das passiert, wenn du in der App wieder
  absagst. Ist der Kalender auf einmal ganz leer und standen vorher mehrere Einsätze darin, ändert sich nichts.
- **Absage über Home Assistant:** Sie nimmt die Zählung zurück, auch nach dem Ende von „Einsatz aktiv“, und
  gilt dann dem letzten Alarm, wenn er höchstens 24 Stunden her ist. Zu älteren Alarmen ändert sie nichts.
  Steht der Einsatz weiter im Kalender, zählt er erst wieder, wenn er einmal gefehlt hat oder du erneut
  zusagst.
- **Nur Alarme, die Home Assistant empfangen hat:** Ältere Einsätze im Kalender werden nicht nachgezählt.
- Eine Zusage in der App erscheint erst nach einem [Abruf](#einsatzkalender), manchmal erst Stunden später.

### Verkehrsmittel wählen

Die Entität „Verkehrsmittel“ bestimmt, was „Zusagen“ an FF Agent sendet. Ohne Auswahl steht sie auf
dem Standard-Verkehrsmittel aus den Optionen.

- **Die Auswahl fällt nicht zurück.** Sie bleibt, bis du sie änderst, auch nach einem Neustart, und
  gilt damit **auch beim nächsten Einsatz**. Wer heute „Fahrrad“ wählt, sagt in drei Wochen
  noch mit „Fahrrad“ zu. Stelle sie bei Bedarf wieder um.
- **Sie gilt überall:** für den Button „Zusagen“, für den Knopf „Zusagen“ in der Handy-Meldung
  (Blueprint) und für die Action `ff_agent.accept` ohne `transport`. Am Handy siehst du die
  Auswahl beim Zusagen nicht.
- **Die Auswahl allein sendet nichts.** Hast du schon zugesagt, drücke danach erneut „Zusagen“. Die
  Integration sendet dann noch einmal; prüfe in FF Agent, ob das neue Verkehrsmittel dort steht.
- **Ein anderes Standard-Verkehrsmittel in den Optionen** gilt sofort und ersetzt die Auswahl.
  Andere Optionen ändern sie nicht.

Soll nach jedem Einsatz wieder ein festes Verkehrsmittel gelten, stelle die Entität mit einer
Automation zurück (Aktion `select.select_option`, Werte `car`, `feet`, `bicycle`).

### Alarmweg verbunden

Der Sensor zeigt, ob Home Assistant auf dem eingerichteten Alarmweg gerade empfangen kann.

**Der Sensor prüft nicht die Einrichtung in FF Agent.** Ob der Webhook dort existiert und aktiv
ist, ob Adresse und Header stimmen und ob du alarmiert wirst, weiß Home Assistant nicht.
„Verbunden“ heißt nur: Die Seite von Home Assistant ist bereit. Die ganze Kette prüft nur ein
Testalarm von FF Agent.

| Alarmweg | Verbunden | Getrennt | Unbekannt | Nicht erkennbar |
|---|---|---|---|---|
| Home Assistant Cloud | Die Cloud ist verbunden | Die Cloud ist getrennt oder abgemeldet, das Abo ist abgelaufen, oder die Cloud-Adresse wurde gelöscht | nie | Die Cloud-Adresse ging verloren, während FF Agent in Home Assistant nicht geladen war |
| Eigene Adresse | nie | In Home Assistant ist keine externe Adresse eingetragen | Eine Adresse ist eingetragen. Ob sie aus dem Internet erreichbar ist, kann Home Assistant nicht prüfen | Fehler bei DNS, Router, Zertifikat oder Tunnel |
| ntfy | Die ntfy-Entität ist verfügbar | Die ntfy-Entität ist nicht verfügbar, fehlt oder ist deaktiviert | nie | FF Agent nutzt ein anderes Thema. Einen Ausfall meldet ntfy verzögert, nach einem Start erst nach rund 70 Sekunden |

**Eigene Adresse: „Unbekannt“ ist der erwartete Wert und kein Fehler.** Er ändert sich nicht, auch
nicht, wenn Alarme ankommen. Nur wenn du die externe Adresse in Home Assistant entfernst, wechselt
der Sensor auf „Getrennt“.

Das Attribut `reason` nennt den Grund, `alarm_path` den Weg:

| `reason` | Bedeutung |
|---|---|
| `cloud_disconnected` | Home Assistant Cloud ist nicht verbunden |
| `cloudhook_missing` | Die Cloud-Adresse wurde gelöscht oder ersetzt. *Neu konfigurieren* speichern und die neue Adresse in FF Agent eintragen |
| `no_external_address` | In Home Assistant ist keine Internetadresse eingetragen |
| `not_verifiable` | Von Home Assistant aus nicht prüfbar (eigene Adresse) |
| `ntfy_disconnected` | Die Integration ntfy hat keine Verbindung |
| `ntfy_entity_missing` | Die ntfy-Entität fehlt oder ist deaktiviert |

Nach einem Neustart und bei kurzen Abbrüchen steht der Sensor für einen Moment auf „Getrennt“.
Nutze in Automationen deshalb `for:`, zum Beispiel mit 10 Minuten. Wähle die Entität über die
Oberfläche aus, die ID hängt von Name und Sprache ab:

```yaml
automation:
  - alias: "FF Agent: Alarmweg ausgefallen"
    triggers:
      - trigger: state
        entity_id: binary_sensor.ff_agent_alarmweg_verbunden
        to: "off"
        for: "00:10:00"
    actions:
      - action: persistent_notification.create
        data:
          title: "FF Agent"
          message: "Home Assistant kann seit 10 Minuten keinen Alarm empfangen."
```

### Auslöser „Alarm eingegangen“

Ab Version 1.1.0 gibt es für Automationen den Auslöser „Alarm eingegangen“
(`ff_agent.alarm_received`). Er ist der **empfohlene Weg**: Er startet bei jedem neuen Alarm der
gewählten Ereignisse und braucht keine Filter. Reload, Neustart, Deaktivieren und Umbenennen lösen ihn nicht aus. Im
Automations-Editor findest du ihn unter „FF Agent“, in YAML sieht er so aus:

```yaml
triggers:
  - trigger: ff_agent.alarm_received
    target:
      entity_id:
        - event.ff_agent_alarm  # Ereignis "Alarm" des Eintrags
        - event.ff_agent_probealarm  # nur wenn er auch beim Probealarm starten soll
```

- **Ziel (Pflicht):** das Ereignis „Alarm“, „Probealarm“ oder beide, auch von mehreren Personen.
  Gerät, Bereich und Label gehen ebenfalls und umfassen beide, solange sie nicht versteckt oder deaktiviert sind. Je
  Alarm startet er einmal, bei mehreren Personen je Person einmal.
- **Die Auswahl entscheidet über die Art des Alarms.** „Alarm“ steht für Einsätze, „Probealarm“ für
  geplante Probealarme. Eine weitere Einstellung gibt es nicht. Die Tabelle steht unter
  [Was löst was aus?](#wann-der-auslöser-alarm-eingegangen-startet)
- **Nur „Alarm“ kann einen echten Einsatz auslassen:** Im Zeitfenster eines geplanten
  Probealarms gilt auch ein echter Einsatz als Probealarm, bis die Zahl x überschritten ist (siehe
  [Geplante Probealarme](#geplante-probealarme)).
- **Tests starten ihn auch**, damit du deine Automation prüfen kannst. Soll ein Tor oder eine
  Sirene dabei nicht anlaufen, ergänze die Bedingung `{{ not trigger.simulated }}`.
- **Daten für Vorlagen:** `trigger.entity_id` (welche Entität, also welche Person),
  `trigger.simulated` und `trigger.scheduled_test` (`true`, wenn das Ereignis „Probealarm“
  auslöste, sonst `false`) sowie `trigger.from_state` und `trigger.to_state`. Bei „Ausführen“ in der Oberfläche fehlen sie.
  Prüfe die Art des Alarms mit diesen Daten und nicht mit „Einsatz aktiv“: Die Entität schaltet
  erst kurz nach dem Auslöser um.

### Beispiel mit `state`-Trigger

Statt des Auslösers „Alarm eingegangen“ geht auch ein `state`-Trigger auf die Event-Entität. Er
braucht die folgenden Filter. „Alarm“ bleibt im Zeitfenster eines Probealarm-Termins still, bis die
Zahl x überschritten ist. Soll die Automation auch dann laufen, trage zusätzlich
`event.ff_agent_probealarm` ein:

```yaml
automation:
  - alias: "Alarm: Licht an (state-Trigger)"
    triggers:
      - trigger: state
        entity_id: event.ff_agent_alarm  # Event-Entität "Alarm" des Eintrags
        not_from: unavailable
        not_to: [unavailable, unknown]
    conditions:
      - "{{ trigger.from_state is not none and trigger.to_state is not none }}"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

> [!IMPORTANT]
> **Pflichtfilter für `state`-Trigger auf die Event-Entität:** Ein `state`-Trigger braucht
> `not_from: unavailable` und `not_to: [unavailable, unknown]` sowie die Bedingung
> `{{ trigger.from_state is not none and trigger.to_state is not none }}`.
> Bei jedem Reload und jedem Neustart wird die Event-Entität kurz `unavailable` und stellt
> danach den alten Zeitstempel wieder her. Ohne
> die Filter hielte die Automation das für einen neuen Alarm und würde auslösen, etwa nach
> dem Speichern der Optionen. `unknown` darf nicht in `not_from` stehen: Eine frisch
> eingerichtete Event-Entität steht auf `unknown`, und der erste Alarm wechselt genau von dort
> auf den Zeitstempel. Die Bedingung fängt das Deaktivieren oder Umbenennen ab, bei dem kein
> neuer Zustand entsteht, und das Wiedereinschalten, bei dem es keinen alten gibt.

## Actions

<!-- docs-actions -->

Alle Actions brauchen die ID des Eintrags (`config_entry_id`). Wähle ihn in der
Oberfläche über die Auswahl „Eintrag“.

- **`ff_agent.accept`** (Zusagen)
  - `config_entry_id` (Pflicht): der Eintrag der Person, die zusagt
  - `transport` (optional): Verkehrsmittel `car` (Auto), `feet` (zu Fuß) oder `bicycle`
    (Fahrrad). Ohne Angabe gilt die Auswahl der Entität „Verkehrsmittel“. Eine Angabe hat
    Vorrang und ändert die Entität nicht.
    Home Assistant speichert die Werte klein geschrieben, an FF Agent gehen `CAR`, `FEET`
    und `BICYCLE`.
  - `latitude` und `longitude` (optional): Standort, nur beide zusammen. Er hat Vorrang vor
    der Standortquelle aus den Optionen. Ohne Angabe gilt die Standortquelle aus den
    Optionen; ist keine gewählt, wird kein Standort gesendet.
- **`ff_agent.reject`** (Absagen)
  - `config_entry_id` (Pflicht)
- **`ff_agent.reset_alarm`** (Alarm zurücksetzen)
  - `config_entry_id` (Pflicht): der Eintrag der Person, deren „Einsatz aktiv“ ausgehen soll.
    Wirkt wie der Button: kein Aufruf an FF Agent, ohne aktiven Alarm passiert nichts.
- **`ff_agent.reset_scheduled_test`** (Geplanten Probealarm zurücksetzen)
  - `config_entry_id` (Pflicht): der Eintrag der Person, deren „Probealarm aktiv“ ausgehen soll.
    Ohne aktiven Probealarm passiert nichts. An FF Agent wird nichts gesendet, und weitere
    Eingänge zählen weiter.
- **`ff_agent.simulate_alarm`** (Alarm testen)
  - `config_entry_id` (Pflicht): der Eintrag der Person, für die der Test gilt. Wirkt wie der
    Button: Er löst nur in Home Assistant aus, an FF Agent geht nichts. Details unter
    [Automationen testen](#automationen-testen).
  - `kind` (optional): `mission` (Einsatz, Standard) schaltet „Einsatz aktiv“ und löst das Ereignis
    „Alarm“ aus. `scheduled_test` (Probealarm) schaltet für 5 Minuten „Probealarm aktiv“ und löst
    das Ereignis „Probealarm“ aus. Ohne eingerichteten
    Termin ist dieses Ereignis deaktiviert: Dann kommt ein Fehler, und es ändert sich nichts.

Die Rückmeldung bezieht sich auf den **aktuellen Einsatz** in FF Agent. Zu- und Absage
funktionieren nur, wenn die Person für diesen Einsatz alarmiert wurde (wie in der
FF-Agent-App). Schlägt sie fehl, melden die Buttons und Actions einen Fehler („FF Agent
war nicht erreichbar …“ bzw. „FF Agent hat mit dem HTTP-Status … geantwortet“). Die
Wartezeit auf FF Agent beträgt 10 Sekunden. Eine gleiche Rückmeldung innerhalb von
10 Sekunden nach einem Erfolg wird ohne zweiten Aufruf übersprungen. Eine Zusage mit einem
anderen Verkehrsmittel ist keine gleiche Rückmeldung und wird gesendet. Ist seit dem Erfolg
eine andere Rückmeldung fehlgeschlagen oder ein neuer Alarm eingegangen, wird ebenfalls neu
gesendet.

**Kein Einsatz offen:** Antwortet FF Agent „kein passender Einsatz aktiv“, melden Buttons und
Actions einen Fehler („In FF Agent ist gerade kein passender Einsatz offen …“), und „Letzte
Rückmeldung via Home Assistant“ zeigt `Kein Einsatz offen`. Das zählt nicht als Zusage oder Absage, und ein neuer
Versuch wird sofort gesendet.

**Jede andere Antwort 2xx von FF Agent heißt nur „gesendet“, nicht sicher „verbucht“.** Wie FF
Agent auf eine ungültige UUID antwortet, ist ungeprüft. Kontrolliere wichtige Rückmeldungen in
FF Agent.

## Blueprints

Blueprints sind fertige Vorlagen für Automationen. Du importierst sie per Knopf in Home
Assistant und stellst danach über die Felder ein, was passieren soll. Je Vorlage gibt es eine
Datei auf Deutsch und eine auf Englisch, denn Home Assistant kann die Texte eines Blueprints
nicht übersetzen. Die englischen Knöpfe stehen weiter unten im englischen Teil.

Die Blueprints liegen im Repository unter `blueprints/automation/ff_agent/`. HACS liefert sie
**nicht** mit. Sie kommen nur über den Import-Knopf (oder die Import-URL) in Home Assistant.

### Licht bei Alarm

Schaltet bei jedem neuen Alarm Lichter ein, mit einstellbarer Helligkeit (Standard 100 %).
Ausgeschaltet werden sie nicht. Datei: `alarm_light_de.yaml`

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_light_de.yaml)

Felder: Ereignisse, Lichter, Helligkeit, Auch bei „Einsatz testen“ (an), Zusätzliche
Bedingungen (zum Beispiel nur nachts).

### Durchsage bei Alarm

Spricht einen Text über Lautsprecher, über eine Sprachausgabe (`tts.speak`). Datei:
`alarm_announcement_de.yaml`

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_announcement_de.yaml)

Felder: Ereignisse, Sprachausgabe, Lautsprecher, Text (Standard „Achtung, Alarm!“),
Vorspann bei „Einsatz testen“ (Standard „Test.“), Vorspann beim geplanten Probealarm (Standard „Geplanter Probealarm.“), Auch bei „Einsatz testen“ (an), Zusätzliche
Bedingungen (zum Beispiel nicht nachts).

### Handy-Meldung mit Zusagen und Absagen

Schickt eine Meldung mit den Knöpfen „Zusagen“ und „Absagen“ an ein Handy mit der
Home-Assistant-App und sendet die Antwort an FF Agent. Datei: `alarm_notification_de.yaml`

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_notification_de.yaml)

Felder: Ereignisse der Person, Handy der Person, Antwort möglich für (Standard 30 Minuten),
Nur bei entsperrtem Handy (aus). Alle Meldungstexte und die Vorspänne des Titels stehen im eingeklappten Abschnitt „Texte“.

Bei der Handy-Meldung gilt:

- **Eine Automation je Person und Handy.** Hat eine Person zwei Handys, legst du zwei
  Automationen an.
- **Jede gesendete Antwort wird bestätigt. Ohne Bestätigung ist unklar, ob die Antwort
  angekommen ist.** Prüfe es in FF Agent und antworte dort.
- Die Knöpfe wirken nur innerhalb der Antwortzeit. Nach einem neuen Alarm, einem Neustart
  von Home Assistant oder dem Neuladen der Automationen sind ältere Knöpfe wirkungslos. Nach
  der Antwortzeit verschwindet die Meldung.
- Bei „Einsatz testen“ und „Probealarm testen“ sendet die Meldung **nie** etwas an FF Agent.
  Beim geplanten Probealarm von FF Agent sendet sie dagegen **wirklich**. Jeder neue Alarm und
  jeder Test ersetzt eine noch offene Meldung; dann antworte in FF Agent.
- Die Meldung **durchbricht den Lautlos-Modus nicht.** Auf iOS ist sie als zeitkritisch
  markiert und kann in einem Fokus erscheinen, wenn du das erlaubst.

Für alle drei Vorlagen gilt:

- Eine Automation genügt für mehrere Personen (bei Licht und Durchsage). Werden zwei Personen
  kurz nacheinander alarmiert, beginnt die Durchsage von vorn.
- Ein Alarm, der während des Starts von Home Assistant eintrifft, löst keine Automation aus.
- **Du wählst, wann sie laufen.** Wähle „Alarm“ jeder Person. Soll die Automation auch beim
  geplanten Probealarm laufen, wähle zusätzlich „Probealarm“. **Ohne „Probealarm“ bleibt es auch
  bei einem echten Einsatz im Zeitfenster still**, bis die Zahl x überschritten ist. Die Tabelle
  steht unter [Was die Blueprints tun](#was-die-blueprints-tun).
- **Schalter „Auch bei „Einsatz testen““** (nur Licht und Durchsage, standardmäßig an): Er gilt nur
  für den Test in Home Assistant. Ein Start über „Ausführen“ prüft keine Bedingungen.
- **Eigene Vorspänne.** Bei „Einsatz testen“ und beim geplanten Probealarm steht ein eigener
  Vorspann vor dem Text der Durchsage und vor dem Titel der Handy-Meldung.
- Die Vorlagen verwenden denselben Filter wie die Beispiele unten (siehe
  [Entitäten](#entitäten)).

**Aktualisieren:** Die Blueprints kommen nicht über HACS. Öffne das Blueprint in Home Assistant
und wähle „Erneut importieren“.

## Beispiel-Automationen

<!-- docs-examples -->

Ersetze die Entity-IDs durch deine Werte. Wähle sie am besten in der
Automations-Oberfläche aus.

### 1. Bei Alarm Licht einschalten

Der Auslöser `ff_agent.alarm_received` gilt ab Version 1.1.0. Es geht auch mit einem
[`state`-Trigger](#beispiel-mit-state-trigger). Dieses Beispiel startet bei Einsätzen und
„Einsatz testen“, nicht beim geplanten Probealarm. **Auch ein echter Einsatz im
Zeitfenster eines Termins bleibt hier still, bis die Zahl x überschritten ist**, ohne Zahl x im
ganzen Zeitfenster. Soll das Licht auch dann angehen, ergänze `event.ff_agent_probealarm` (siehe
[Was löst was aus?](#was-löst-was-aus)).

```yaml
automation:
  - alias: "Alarm: Licht an"
    description: "Schaltet bei jedem neuen FF-Agent-Alarm das Licht ein."
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id: event.ff_agent_alarm  # Event-Entität "Alarm" des Eintrags
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
        data:
          brightness_pct: 100
```

Alternative ohne den Auslöser: `trigger: state` auf den Binary-Sensor „Einsatz aktiv“ mit
`to: "on"`. Löst nur beim Wechsel von aus nach an aus, also nicht bei einem zweiten
Alarm, solange der erste noch aktiv ist. Im Zeitfenster eines geplanten Probealarms geht „Einsatz aktiv“
erst beim Eingang nach der Zahl x an (siehe [Geplante Probealarme](#geplante-probealarme)).
Lief „Einsatz aktiv“ schon vor dem Fenster, ändert sich beim Eingang x+1 nichts und die Automation startet nicht. Empfohlen ist deshalb der Auslöser „Alarm eingegangen“.

### 2. Benachrichtigung mit „Zusagen“ und „Absagen“ (Companion-App)

Dafür gibt es den Blueprint
[Handy-Meldung mit Zusagen und Absagen](#handy-meldung-mit-zusagen-und-absagen). Er ersetzt ein
eigenes YAML-Beispiel: Die Knöpfe gehören zum jeweiligen Alarm, alte Meldungen senden nichts,
und bei „Einsatz testen“ sowie „Probealarm testen“ geht nichts an FF Agent.

Für eigene Automationen mit `ff_agent.accept` und `ff_agent.reject` gilt:

- Optionale Felder bei `ff_agent.accept`: `transport` (`car`, `feet` oder `bicycle`) sowie
  `latitude` und `longitude`, nur beide zusammen.
- Ist in FF Agent „auch für Testalarme“ an, lösen Testalarme Automationen ebenfalls aus.
- Der Standort wird nur gesendet, wenn er angegeben ist oder in den Optionen eine
  Standortquelle gewählt ist (nicht „Kein Standort“). Die Absage sendet nie einen Standort.

## Beispiel-Dashboard

Eine Karte zum Kopieren, nur mit Bordmitteln von Home Assistant (keine Custom Cards): Status,
Verkehrsmittel, Zusagen und Absagen mit Rückfrage, Zähler, Probealarm und getrennt davon die Tests.
Das Beispiel gilt ab Version 1.1.0.

**Einfügen:** Dashboard öffnen, *Bearbeiten* (Stift), *Karte hinzufügen*, ganz unten *Manuell*
wählen, den Inhalt durch das YAML ersetzen und speichern.

**Entity-IDs anpassen:** Das Beispiel gilt für den Eintragsnamen „FF Agent“ und Home Assistant auf
Deutsch.

- Heißt dein Eintrag anders, ersetze überall `ff_agent_` durch deinen Namen in Kleinbuchstaben mit
  Unterstrichen (aus „Erika Muster“ wird `erika_muster_`, Umlaute werden zu Grundbuchstaben).
- Der Rest der ID folgt der Sprache, die bei der Einrichtung in Home Assistant eingestellt war. Für
  Englisch steht das Beispiel im [englischen Teil](#example-dashboard).
- Ältere Einträge behalten ihre alten IDs, zum Beispiel `binary_sensor.ff_agent_alarm_aktiv`,
  `sensor.ff_agent_letzte_ruckmeldung` oder `sensor.ff_agent_letzte_ruckmeldung_home_assistant`.
- Deine IDs findest du unter *Einstellungen → Geräte & Dienste → FF Agent → Gerät*.

**Ohne Probealarm-Termin** sind die Probealarm-Entitäten deaktiviert. Die Karte „Probealarm“ und der
Knopf „Probealarm testen“ blenden sich dann über `visibility` aus und erscheinen mit dem ersten
Termin. Siehst du sie trotzdem oder steht dort „Entität nicht gefunden“, lösche beide Teile. Ohne eingerichteten Alarmweg entfernst du die Zeile „Alarmweg verbunden“.

```yaml
type: vertical-stack
cards:
  - type: entities
    title: FF Agent
    show_header_toggle: false
    entities:
      - entity: binary_sensor.ff_agent_einsatz_aktiv
        name: Einsatz aktiv
      - entity: binary_sensor.ff_agent_alarmweg_verbunden
        name: Alarmweg verbunden
      - entity: sensor.ff_agent_letzter_alarm
        name: Letzter Alarm
      - entity: sensor.ff_agent_letzte_ruckmeldung_via_home_assistant
        name: Letzte Rückmeldung via Home Assistant
      - entity: select.ff_agent_verkehrsmittel
        name: Verkehrsmittel
  - type: horizontal-stack
    cards:
      - type: button
        entity: button.ff_agent_zusagen
        name: Zusagen
        icon: mdi:check-circle
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_zusagen
          confirmation:
            text: Wirklich zusagen? Das geht an FF Agent.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_absagen
        name: Absagen
        icon: mdi:close-circle
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_absagen
          confirmation:
            text: Wirklich absagen? Das geht an FF Agent.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_alarm_zurucksetzen
        name: Alarm zurücksetzen
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_alarm_zurucksetzen
          confirmation:
            text: Alarm in Home Assistant zurücksetzen?
        hold_action:
          action: none
  - type: glance
    title: Alarme
    columns: 4
    entities:
      - entity: sensor.ff_agent_alarme_gesamt
        name: Gesamt
      - entity: sensor.ff_agent_alarme_dieses_jahr
        name: Jahr
      - entity: sensor.ff_agent_alarme_diesen_monat
        name: Monat
      - entity: sensor.ff_agent_alarme_heute
        name: Heute
  - type: glance
    title: Zugesagte Einsätze
    columns: 4
    entities:
      - entity: sensor.ff_agent_zugesagte_einsatze_gesamt
        name: Gesamt
      - entity: sensor.ff_agent_zugesagte_einsatze_dieses_jahr
        name: Jahr
      - entity: sensor.ff_agent_zugesagte_einsatze_diesen_monat
        name: Monat
      - entity: sensor.ff_agent_zugesagte_einsatze_heute
        name: Heute
  - type: entities
    title: Probealarm
    show_header_toggle: false
    entities:
      - entity: binary_sensor.ff_agent_probealarm_aktiv
        name: Probealarm aktiv
      - entity: sensor.ff_agent_letzter_probealarm
        name: Letzter Probealarm
      - entity: button.ff_agent_geplanten_probealarm_zurucksetzen
        name: Probealarm zurücksetzen
    visibility:
      - condition: state
        entity: binary_sensor.ff_agent_probealarm_aktiv
        state: ["on", "off"]
  - type: markdown
    content: >-
      **Tests, nur in Home Assistant.** An FF Agent geht nichts, deine Automationen laufen aber
      wirklich.
  - type: horizontal-stack
    cards:
      - type: button
        entity: button.ff_agent_einsatz_testen
        name: Einsatz testen
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_einsatz_testen
          confirmation:
            text: Test starten? Deine Automationen laufen wirklich.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_probealarm_testen
        name: Probealarm testen
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_probealarm_testen
          confirmation:
            text: Test starten? Deine Automationen laufen wirklich.
        hold_action:
          action: none
        visibility:
          - condition: state
            entity: binary_sensor.ff_agent_probealarm_aktiv
            state: ["on", "off"]
```

Die Rückfrage gilt nur für diese Knöpfe im Dashboard. Auf der Geräteseite und in Automationen wird
ohne Rückfrage gesendet.

## Automationen testen

Mit **Einsatz testen** und **Probealarm testen** löst du in Home Assistant einen Alarm aus, ohne
dass FF Agent etwas erfährt. So prüfst du deine Automationen, ohne auf einen echten Einsatz zu
warten. Die Testalarme aus FF Agent sind davon getrennt: Sie kommen über den echten Weg an und
zählen in Home Assistant wie jeder andere Eingang von FF Agent.

| Test | Schaltet | Endet |
|---|---|---|
| **Einsatz testen** | „Einsatz aktiv“ | nach der Rücksetzzeit, mit „Alarm zurücksetzen“ |
| **Probealarm testen** | „Probealarm aktiv“ | nach 5 Minuten, mit „Geplanten Probealarm zurücksetzen“ |

- **Auslösen:** Button „Einsatz testen“ oder „Probealarm testen“ (Kategorie Diagnose, auf der
  Geräteseite) oder die Action `ff_agent.simulate_alarm` mit dem Eintrag der Person. Mit dem Feld
  `kind` wählst du Einsatz (Standard) oder Probealarm.
- **„Probealarm testen“ braucht einen Termin.** Ohne Termin sind der Button und das Ereignis
  „Probealarm“ deaktiviert, und keine Automation würde starten. Die Action meldet dann „Es ist kein
  Probealarm-Termin eingerichtet …“; es ändert sich nichts, und Zusagen bleiben möglich. Nach einem
  neuen Termin warte 30 Sekunden, bevor du testest. „Einsatz testen“ geht immer.
- **Was passiert:** „Einsatz testen“ löst das Ereignis „Alarm“ aus, „Probealarm testen“ das Ereignis
  „Probealarm“, beide mit dem Attribut `simulated: true`. Die Rücksetzzeit gilt nicht für
  „Probealarm testen“. Den Vergleich mit echten Alarmen zeigt
  [Was löst was aus?](#was-löst-was-aus)
- **Automationen laufen wirklich.** Tore, Sirenen und Durchsagen starten, wenn sie auf den Alarm
  hören. Lass beim Test weg, was du nicht willst (siehe unten).
- **Nichts an FF Agent.** Zusage und Absage sind während eines Tests gesperrt. Button und Action
  melden dann „Gerade läuft ein Test aus Home Assistant, deshalb wurde nichts an FF Agent
  gesendet …“ und senden nichts.
- **Ein Test wechselt.** Drückst du den anderen Test-Button, endet der laufende Test und der
  andere startet. Ein zweiter Druck auf denselben Button startet die Zeit neu.
- **Ein Eingang von FF Agent gewinnt.** Kommt während eines Tests ein Alarm von FF Agent, endet der
  Test samt Sperre. Das Event trägt dann `simulated: false`.
- **Test während eines echten Alarms** wird abgelehnt: „Gerade ist ein echter Alarm aktiv. Ein
  eigener Test ist erst möglich, wenn „Einsatz aktiv“ aus ist.“ Test während eines geplanten
  Probealarms von FF Agent wird abgelehnt: „Gerade läuft ein geplanter Probealarm von FF Agent.“
  Dabei ändert sich nichts.
- **Neustart und Reload** beenden alle Tests und heben die Sperre auf. Das Attribut `simulated`
  beschreibt das letzte Event, nicht „ein Test läuft gerade“.

### Echten Alarm von Tests und geplanten Probealarmen unterscheiden

Eine Automation, die nur beim echten Alarm läuft, wählt im Auslöser nur das Ereignis „Alarm“ und
lässt Tests mit `trigger.simulated` aus (ab Version 1.1.0). Ein echter Einsatz im
Zeitfenster eines Probealarm-Termins startet sie erst, wenn die Zahl x überschritten ist:

```yaml
automation:
  - alias: "Alarm: Licht an (nur echter Alarm)"
    mode: restart
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id: event.ff_agent_alarm  # Event-Entität "Alarm" des Eintrags
    conditions:
      - "{{ not trigger.simulated }}"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

### Kurzes Aus und Wieder-an bei einem echten Alarm

Gewinnt ein echter Alarm einen Test mit „Einsatz testen“, geht „Einsatz aktiv“ kurz aus und sofort wieder an.
Dabei starten auch Automationen mit `to: "off"` auf diesen Sensor, zum Beispiel „Alarm vorbei:
Licht aus“. Das willst du meist nicht. Setze deshalb am off-Auslöser `for:` (etwa einige
Sekunden). Die Automation startet dann erst, wenn „Einsatz aktiv“ wirklich aus bleibt. Mit
`from: "on"` zählt außerdem ein Wechsel über „unavailable“, etwa bei Reload oder Neustart, nicht
als Ende des Alarms.

```yaml
automation:
  - alias: "Einsatz vorbei: Licht aus"
    triggers:
      - trigger: state
        entity_id: binary_sensor.ff_agent_einsatz_aktiv  # bei bestehenden Einträgen: binary_sensor.ff_agent_alarm_aktiv
        from: "on"
        to: "off"
        for:
          seconds: 10  # Beispielwert: einige Sekunden
    actions:
      - action: light.turn_off
        target:
          entity_id: light.flur
```

### Weitere Hinweise

- **Laufende Automation blockiert.** Im Modus `single` startet eine Automation nicht neu, solange
  ihr Lauf vom Test noch wartet. Dann fehlt der echte Alarm. Nimm `mode: restart`, wie im
  Beispiel oben.
- **Zusage in einer Automation bricht ab.** Ruft eine Automation `ff_agent.accept` auf, endet sie
  bei einem Test dort mit der Fehlermeldung. Das ist gewollt.
- **Alte Handy-Meldung in eigenen Automationen.** Baust du die Meldung selbst, also ohne den
  Blueprint, und tippt jemand nach dem Ende des Tests in dessen Benachrichtigung auf
  „Zusagen“, geht eine echte Rückmeldung an FF Agent. Lösche die Meldung nach dem Test.
- **Lange Rücksetzzeit.** Die Rücksetzzeit reicht bis 1440 Minuten (24 Stunden). Erreicht ein
  echter Alarm Home Assistant nicht, bleibt die Sperre dann lange. „Alarm zurücksetzen“ hebt sie
  auf.

## Datenschutz

**Geheimnisse.** Webhook-URL, Token, Rückmelde-URL und (bei ntfy) das Thema sind
Geheimnisse.

- Wer die **Webhook-URL** kennt, kann ohne Token-Pflicht „Einsatz aktiv“ auslösen und damit
  deine Automationen starten.
- Wer die **Rückmelde-URL** kennt, kann in deinem Namen zu- oder absagen.
- Abhilfe: *Neu konfigurieren → Neue geheime Adresse erzeugen* (neue URL und neues Token,
  Token-Pflicht einschalten) bzw. in FF Agent eine neue Rückmelde-URL erzeugen und sie
  unter *Neu konfigurieren* eintragen.
- Teile keine Screenshots der Optionen oder des Abschlussdialogs.
- Wer die **Adresse des Einsatzkalenders** mit Zugangsdaten kennt, kann deine Einsätze lesen.
  Abhilfe: in FF Agent „Zugangsdaten neu generieren“.
- Die Dialoge des Einsatzkalenders zeigen ein Bild, das dein Browser von GitHub lädt. GitHub sieht
  dabei deine IP-Adresse, aber keine Daten aus der Integration.

**Was gespeichert wird.** Rückmelde-UUID, Host, Webhook-ID, Cloudhook-URL, Token und die
Zugangsdaten des Einsatzkalenders stehen nur im Config-Eintrag. Von eingehenden Aufrufen wird nur die **Form** erfasst (Methode,
Header-Namen, Schlüssel, Typen, Längen), nie Werte. Kein Geheimnis erscheint in
Entitätsattributen, Entity-Unique-IDs oder den Logs der Integration. Die Diagnose ist
redigiert.

Eine eigene Datei unter `.storage` enthält zusätzlich die Zähler, damit sie einen Neustart
überstehen: die Zahl der Alarme und der zugesagten Einsätze insgesamt sowie für Tag, Monat und Jahr,
jeweils mit dem Datum des Periodenbeginns. Beim Tageszähler ist das der Tag des letzten Alarms
beziehungsweise des letzten zugesagten Einsatzes. Uhrzeiten einzelner Alarme
stehen dort nur mit eingerichtetem [Einsatzkalender](#einsatzkalender): die Alarme der letzten
14 Tage, mindestens der letzte, jeweils mit dem Stand der Zusage und der Startzeit des Einsatzes, dazu
der Beginn des jüngsten Einsatzes und die Zeitpunkte deiner letzten beiden Zusagen über Home Assistant.
Stichwort, Ort und andere Inhalte des Kalenders werden nie gespeichert. „Kalender entfernen“
löscht Zugangsdaten und diese Zeiten. Dazu kommen je Probealarm-Termin der Beginn des letzten Zeitfensters mit einem
Eingang und die Zahl der Eingänge sowie das gewählte Verkehrsmittel.

**Home-Assistant-Logs.**

> [!WARNING]
> Teile Home-Assistant-Logs nie ungeprüft. Die Webhook-ID kann auch
> in normalen Warn- und Fehlermeldungen von Home Assistant stehen, z. B. bei einem Aufruf
> an eine alte Webhook-Adresse nach „Neue geheime Adresse erzeugen“. Debug-Logs von
> `homeassistant.components.webhook`, `.http`, `.websocket_api` und `homeassistant.core`
> enthalten zusätzlich Dialoginhalte und Standortdaten. Das liegt in Home Assistant selbst.

**Datenschutz bei ntfy.** Jeder Alarm läuft über den Dienst ntfy.sh. Dessen Betreiber
sieht, wann ein Alarm kommt, und speichert die Meldung bis zu 12 Stunden. Einsatzdaten
werden nicht übertragen, solange in FF Agent unter „Inhalt“ und „Query-Parameter“ nichts
eingetragen ist. Das Thema wirkt wie ein Passwort: Wer es kennt, sieht deine
Alarmzeitpunkte und kann falsche Alarme auslösen. Halte es geheim und teile keine
Screenshots der Einrichtung. Die Integration ntfy speichert Thema und Meldung im Verlauf
von Home Assistant und damit auch in Backups. Wer das nicht möchte, schließt ihre Entität
vom Recorder aus:

```yaml
recorder:
  exclude:
    entities:
      - event.<deine_ntfy_entität>  # Event-Entität deines ntfy-Abos, ID unter Einstellungen > Entitäten nachsehen
```

Die Integration FF Agent selbst nennt Thema und Entität nie in Logs, Entitätsattributen oder
der Diagnose.

**Recorder.** Der Recorder speichert Alarmzeitpunkte, den Zeitpunkt deiner letzten Zusage (mit Einsatzkalender), die Zahl der Alarme und der zugesagten Einsätze (auch in der
Langzeitstatistik), Rückmeldungen und die Auswahl des Verkehrsmittels, aus deren Verlauf sich
Gewohnheiten ablesen lassen. Auch das sind personenbezogene Daten. Willst du sie nicht in der
Datenbank haben, schließe die Entitäten aus. Beispiel für `configuration.yaml`:

```yaml
recorder:
  exclude:
    entity_globs:
      - "*<name_des_eintrags>*"  # beim Standardnamen "FF Agent": "*ff_agent*"
```

Der Glob muss zum Namen deines Eintrags passen (siehe Einrichtung, Schritt 2), denn die
Entity-IDs beginnen mit dem Namen des Eintrags in Kleinbuchstaben und mit Unterstrichen.
Beim Standardnamen „FF Agent“ ist das `*ff_agent*`; heißt dein Eintrag anders, setze den
passenden Namen ein oder liste die IDs einzeln unter `entities:` auf. So findest du sie:
*Einstellungen → Geräte & Dienste → FF Agent → Gerät → Entitäten*, oder *Einstellungen →
Entitäten* mit der Suche nach dem Namen des Eintrags. Es sind 27 Entitäten
(drei Binary-Sensoren, zwei Events, ein Select, 15 Sensoren, sechs Buttons; acht davon sind ohne
Probealarm-Termin deaktiviert, eine ohne Einsatzkalender).

## Bekannte Einschränkungen

<!-- docs-known-limitations -->

- Der Webhook trägt keinen Inhalt. Testalarm, stiller Einsatz und echter Alarm sind in
  Home Assistant nicht unterscheidbar.
- Auslöse-Filter und Zeitplan liegen in FF Agent. Was dort abgewählt ist, sieht Home
  Assistant nicht.
- Die Token-Prüfung über Nabu Casa funktioniert erst, wenn der Header nachweislich
  ankommt (siehe Diagnose).
- Ein Neustart, ein Reload, das Speichern der Optionen und ein Reconfigure setzen „Einsatz
  aktiv“ und „Probealarm aktiv“ zurück. Wiederhergestellt werden nur „Letzter Alarm“, „Letzter
  Probealarm“ und die Zähler der Probealarm-Termine. Das Speichern der Optionen oder eines Termins
  schaltet beide Zustände aus; die Zähler bleiben. Nach einem neuen Termin geschieht das etwa
  30 Sekunden später noch einmal.
- Geplante Probealarme: Ein echter Einsatz im Zeitfenster wird bis zur Zahl x als Probealarm
  gewertet. Das ist eine technische Grenze, weil FF Agent keine Einsatzdaten liefert. Automationen
  nur auf „Alarm“ oder „Einsatz aktiv“ starten dann nicht.
- Die Rückmeldung gilt für den aktiven Einsatz. Zu- und Absage funktionieren nur, wenn die
  Person für diesen Einsatz alarmiert wurde. Ist kein Einsatz offen, meldet die Integration das;
  wie FF Agent in anderen Fällen antwortet, ist noch nicht geprüft (Annahme A7).
- Erfolg heißt sonst „HTTP 2xx“, nicht unbedingt „von FF Agent verbucht“.
- Eine erneute Anmeldung fordert Home Assistant nur für den Einsatzkalender an. Eine ungültige Rückmelde-UUID erkennt die Integration erst an einem
  Fehler beim Zusagen, oder gar nicht, falls FF Agent auch dann mit 2xx antwortet
  (ungeprüft, Annahme A7).
- Einige Annahmen zum Verhalten von FF Agent (etwa Wiederholungen bei Fehlern) sind noch
  nicht in einem echten Test bestätigt.

**Grenzen von ntfy:**

- Ein Alarm während einer Unterbrechung (Internet weg, Neustart von Home Assistant) geht
  verloren. ntfy liefert nichts nach.
- ntfy.sh ist ein zusätzlicher Ausfallpunkt.
- Bei sehr vielen gleichzeitigen Alarmen ist ein Ratenlimit von ntfy.sh möglich
  (ungeprüft).
- Zwei Meldungen mit demselben Zeitstempel zählen als eine. Die Zahl der Eingänge kann dann zu
  niedrig sein, und ein echter Einsatz wird erst einen Eingang später erkannt.
- Kein Zusatz-Token: Wer Tore oder Türen an den Alarm hängt, nimmt Weg A mit Token.
- Rest-Risiko Doppelalarm: Wird FF Agent in Home Assistant neu geladen (Optionen, Neu
  konfigurieren), während die ntfy-Verbindung gerade unterbrochen ist, kann ein Alarm aus
  den letzten 60 Sekunden ein zweites Mal als Alarm zählen.
- Rest-Risiko Verlust: Kommt eine Meldung genau in dem Moment an, in dem FF Agent startet
  oder neu lädt (bevor die Integration der ntfy-Entität zuhört), kann ein Alarm verloren
  gehen. Das Zeitfenster ist sehr klein.

## Einsatzkalender

<!-- docs-data-update -->
<!-- docs-configuration-parameters -->

Optional. Mit deinem persönlichen Kalender aus FF Agent zeigt Home Assistant, wann du zuletzt einem
Einsatz zugesagt hast, **egal ob in der App oder über Home Assistant**, und zählt auch Zusagen aus der App
bei [„Zugesagte Einsätze“](#zusagen-aus-dem-kalender-zählen) mit. Ohne Kalender ändert sich
nichts. Der Alarm selbst hängt nie vom Kalender ab.

Bei einem echten Alarm stand ein in der App zugesagter Einsatz nach wenigen Minuten im Kalender. Es kann
aber auch Stunden dauern. Bis dahin zeigt der Sensor noch die Zusage davor.

**Einrichten**

1. FF-Agent-Web-UI öffnen, in deinem Profil zu „Kalenderabonnements“ > „Persönlicher Kalender“ gehen
   und „Zugriff aktiviert“ einschalten.
2. **„nur meine Einsätze anzeigen (Teilnehmer)“ einschalten.** Sonst gelten Einsätze anderer als deine.
3. **„nur anstehende/aktive Einsätze anzeigen“ ausgeschaltet lassen.** Sonst fehlen abgeschlossene
   Einsätze im Kalender, und der Sensor kennt sie nicht.
4. **„Integrierte Authentifizierung“ verwenden, nicht „Basis Authentifizierung“:** Dort neben der URL auf
   das Kopieren-Symbol klicken (Pfeil im Bild).

   ![Einstellungen „Persönlicher Kalender“ in FF Agent: Haken wie beschrieben, ein Pfeil zeigt auf das Kopieren-Symbol bei „Integrierte Authentifizierung“](https://raw.githubusercontent.com/rauchstefan/ha-ff-agent/main/docs/assets/calendar-settings.png)

5. In Home Assistant *Einstellungen → Geräte & Dienste → FF Agent → Konfigurieren → Einsatzkalender*
   öffnen und die URL einfügen. Danach zeigt der Dialog Anzahl und Datum des letzten Einsatzes. Speichere
   nur, wenn du allen zugesagt hast.

Speichern lädt die Integration neu. Beim ersten Einrichten geschieht das etwa 30 Sekunden später noch
einmal. Unter demselben Menüpunkt ersetzt du die Adresse oder entfernst den Kalender.

**Was „Letzte Zusage via App und Home Assistant“ bedeutet**

Der Sensor zeigt Datum und Uhrzeit, und zwar **den späteren von zwei Zeitpunkten**:

1. **Beginn des jüngsten Einsatzes in deinem Kalender.** Das ist die Einsatzzeit, nicht der Moment, in
   dem du in der App zugesagt hast; den nennt FF Agent nicht. Es zählt auch ein Einsatz, den Home
   Assistant nie als Alarm gesehen hat. Deshalb stimmt der Wert gleich nach dem Einrichten.
2. **Zeitpunkt deiner letzten Zusage über Home Assistant.** Sie erscheint sofort, auch wenn der Kalender
   den Einsatz noch nicht enthält. Es zählt nur, was FF Agent angenommen hat: kein Fehler, kein „Kein
   Einsatz offen“, kein Test und keine Zusage während eines geplanten Probealarms.

Beispiel: Am 18.12. hast du in der App zugesagt, beim Alarm am 28.12. nicht. Der Sensor steht auf dem
18.12. mit der Uhrzeit des Einsatzes.

| Zustand | Bedeutung |
|---|---|
| Datum und Uhrzeit | Deine letzte bekannte Zusage |
| Unbekannt | Es ist keine Zusage bekannt, oder der Kalender enthält vermutlich fremde Einsätze |
| Nicht verfügbar | Der letzte Abruf ist fehlgeschlagen |

- Ist der Abruf fehlgeschlagen oder enthält der Kalender vermutlich fremde Einsätze, zeigt der Sensor
  trotzdem eine Zusage über Home Assistant, wenn sie später ist als der letzte bekannte Einsatz im Kalender.
- FF Agent liefert keinen Status, nur den Kalendereintrag. Trägt deine Wehr die Teilnehmer erst nach dem
  Einsatz ein, erscheint er auch erst dann. Einträge, die mehr als 5 Minuten in der Zukunft liegen, zählen nicht.
- **Absage:** Sagst du denselben Alarm über Home Assistant wieder ab (nach dem Ende von „Einsatz aktiv“ bis
  24 Stunden nach dem Alarm), zählt die Zusage nicht mehr, und der
  Sensor springt auf die davor. Steht der Einsatz weiter im Kalender, gilt der Kalender. Sagst du in
  der App ab, verschwindet der Einsatz aus dem Kalender, und der Sensor springt beim nächsten Abruf
  zurück. Hast du diesem Einsatz auch über Home Assistant zugesagt, entfällt diese Zusage erst, wenn der
  Einsatz im Kalender stand und danach bei zwei Abrufen nacheinander fehlt.
- **Leerer Kalender:** War nur ein Einsatz im Kalender, verschwindet der Wert erst nach zwei leeren Abrufen
  nacheinander. Sind mehrere Einsätze auf einmal weg, bleibt er stehen, bis wieder einer erscheint: Dann
  wurde vermutlich eine Einstellung in FF Agent geändert.
- Nach einem Neustart bleibt der Wert erhalten. Zusagen über Home Assistant merkt sich die Integration nur
  mit eingerichtetem Kalender.
- „Letzte Rückmeldung via Home Assistant“ zeigt dagegen nur, was Home Assistant selbst gesendet hat.

**Wann abgerufen wird**

| Zeit nach dem Alarm | Abruf |
|---|---|
| nach 2 bis 2,5 Minuten | einmal |
| bis 15 Minuten | alle 5 Minuten |
| bis 4 Stunden | alle 15 Minuten |
| bis 24 Stunden | stündlich |
| sonst | alle 6 Stunden |

Dazu kommt ein Abruf 30 Sekunden nach jeder Zusage oder Absage, die FF Agent von Home Assistant
angenommen hat. Sofort abrufen kannst du mit der Action `homeassistant.update_entity`,
außer FF Agent hat um eine Pause gebeten oder den Zugriff abgelehnt.

**Alternative: Remote Calendar.** Willst du deine Einsätze als Kalender in Home Assistant sehen, binde
die Adresse zusätzlich über die Core-Integration **Remote Calendar** ein (Aktualisierung alle 24 Stunden).
Für den Sensor oben brauchst du das nicht.

> [!WARNING]
> **Recorder-Warnung:** Die Kalender-Entität von Remote Calendar kann Ort und Beschreibung des Einsatzes
> enthalten, und das landet im Recorder. Schließe sie bei Bedarf aus, wie oben gezeigt.

## Entfernen

<!-- docs-removal-instructions -->

1. *Einstellungen → Geräte & Dienste → FF Agent → Drei-Punkte-Menü → Löschen.* Ein
   Nabu-Casa-Cloudhook wird dabei mitgelöscht. Bei ntfy das Thema in der Integration ntfy
   entfernen, falls du es nicht mehr brauchst.
2. In FF Agent den persönlichen Webhook löschen (*Automatisierung → Persönliche
   Webhooks*).
3. Bei Bedarf in FF Agent die Rückmelde-URL neu erzeugen, damit die alte ungültig wird.
4. HACS: Integration in HACS entfernen und Home Assistant neu starten.

## Fehlerbehebung

<!-- docs-troubleshooting -->

**Diagnose herunterladen:** *Einstellungen → Geräte & Dienste → FF Agent → Drei-Punkte-Menü
→ Diagnose herunterladen.* Sie enthält keine Geheimnisse und zeigt unter anderem
`url_kind`, `calls_total`, `rejected_total`, `alarm_path` (Zustand des Alarmwegs), die Form des letzten Aufrufs und das Ergebnis
der letzten Rückmeldung (ohne Adresse).

**Dialoge ohne Text oder mit alten Texten:** Die Ursache ist meist der Browser-Cache. Ein
Neustart von Home Assistant allein reicht nicht: Lade die Seite hart neu (Strg+F5, am Mac
Cmd+Umschalt+R). In der Companion-App die App neu starten bzw. den Frontend-Cache in den
App-Einstellungen leeren.

**HACS zeigt statt einer Versionsnummer eine Zeichenfolge wie `7192103`:** Die Installation
stammt vom Branch `main` (aus der Zeit, als es nur Vorabversionen gab). Lösung: In HACS bei
„FF Agent“ das Menü (⋮) → *Erneut herunterladen* wählen, Version v0.4.0 (oder neuer) auswählen
und Home Assistant neu starten.

**„Alarm kommt nicht an“**

- Sensor [„Alarmweg verbunden“](#alarmweg-verbunden): Steht er auf „Getrennt“, nennt das Attribut
  `reason` den Grund. „Verbunden“ schließt einen Fehler in FF Agent nicht aus.
- Art der Adresse (`url_kind`): `internal` oder `path_only` erreicht FF Agent nicht. Home
  Assistant Cloud oder eine eigene Adresse einrichten und *Neu konfigurieren* speichern,
  oder dort zu ntfy wechseln.
- In FF Agent: Webhook auf „Aktiv“, URL mit `https://`, Methode GET oder POST,
  Auslöse-Filter (Testalarme, Infoalarme, stille Einsätze) und Zeitplan prüfen.
- `calls_total` in der Diagnose: Zählt er nicht hoch, wurde kein Aufruf angenommen.
  Abgelehnte Aufrufe zählen nur in `rejected_total`. Steigt weder `calls_total` noch
  `rejected_total`, kommt der Aufruf nicht bei Home Assistant an.
- `rejected_total` und Reparatur-Meldung: Ist die Token-Pflicht an und der Header fehlt
  oder ist falsch, wird der Alarm abgelehnt. Header in FF Agent prüfen oder die Pflicht
  ausschalten, besonders bei Nabu Casa.
- Mehrfach-Alarme innerhalb von 30 Sekunden zählen als einer (`deduplicated_total`).

**Alarm über ntfy kommt nicht an**

- Reparatur-Meldung „FF Agent: ntfy-Abo für den Alarm fehlt“: Die ntfy-Entität ist gelöscht oder
  deaktiviert. Dasselbe Thema in der Integration ntfy erneut abonnieren; die Einrichtung
  findet das neue Abo über das Thema selbst, lädt neu, und die Meldung verschwindet. Falls
  der Hinweis bleibt (etwa bei einem anderen Thema): unter *Neu konfigurieren* die neue
  Entität wählen.
- Die ntfy-Entität steht auf „nicht verfügbar“: Die Integration ntfy hat keine Verbindung.
  Das zeigt die Integration ntfy selbst.
- Diagnose, Block `ntfy`: `entity_found`, `entity_available`, `events_total` und
  `accepted_total`. `ignored_stale_total` zählt alte Werte, die nach einer Unterbrechung
  wiederhergestellt wurden. `last_event` zeigt nur die Form der letzten Meldung
  (`message_length` sollte 9 sein, „triggered“); ein längerer Text heißt, dass FF Agent
  Inhalte mitschickt.
- In FF Agent: Methode GET und die Adresse aus dem Dialog, Thema exakt gleich.
- Wechsel des Wegs über *Neu konfigurieren*; danach den alten Webhook in FF Agent löschen.

**Automation löst nach Reload oder Neustart aus:** Die Filter `not_from`/`not_to` fehlen
(siehe [Entitäten](#entitäten)). Das betrifft nur `state`-Trigger; der Auslöser
„Alarm eingegangen“ braucht diese Filter nicht.

**Automation startet im Zeitfenster eines Probealarm-Termins nicht:** Sie hört nur auf „Alarm“ oder
„Einsatz aktiv“. Wähle zusätzlich das Ereignis „Probealarm“ (siehe
[Was löst was aus?](#was-löst-was-aus)).

**Automation mit „Alarm eingegangen“ ist nicht verfügbar:** Vermutlich ist eine Version vor
1.1.0 installiert, die den Auslöser nicht kennt.

**„Einsatz aktiv“ ging unerwartet aus:** Ein Neustart, Reload, Speichern der Optionen oder
ein Reconfigure setzt den Zustand zurück. Auch der Button oder die Action „Alarm
zurücksetzen“ schaltet ihn aus, wenn jemand sie ausgelöst hat (zum Beispiel eine
Automation).

**„Gerade läuft ein Test aus Home Assistant, deshalb wurde nichts an FF Agent gesendet.“:** Das ist gewollt, solange der Test läuft. Beende ihn mit „Alarm zurücksetzen“ (bei „Einsatz testen“) oder mit „Geplanten Probealarm zurücksetzen“ (bei „Probealarm testen“), dann kannst du wieder zu- oder absagen.

**„Gerade ist ein echter Alarm aktiv.“:** Ein eigener Test ist erst möglich, wenn „Einsatz aktiv“ aus ist.

**„Es ist kein Probealarm-Termin eingerichtet …“:** „Probealarm testen“ braucht einen Termin, sonst würde keine Automation starten. Lege unter *Konfigurieren → Regelmäßige Probealarme* einen an, warte 30 Sekunden und teste dann. Alternativ aktivierst du das Ereignis „Probealarm“ von Hand und wartest ebenfalls rund 30 Sekunden, bis Home Assistant es geladen hat.

**„Gerade läuft ein geplanter Probealarm von FF Agent.“:** Ein eigener Test ist erst nach dem Ende des Zeitfensters möglich.

**Ein echter Einsatz wird als Probealarm gewertet:** Das ist die technische Grenze aus [Geplante Probealarme](#geplante-probealarme). Trage eine Zahl x ein, wenn der Schalter noch aus ist, und wähle sie nicht höher als die Eingänge, die ein Probealarm bei dir auslöst. Mit jedem Eingang mehr wird ein echter Einsatz später erkannt.

**Ein Probealarm wird als Einsatz gewertet:** Entweder ist die Zahl x zu niedrig: Vergleiche sie mit dem Sensor „Eingänge beim letzten Probealarm“ und erhöhe sie. Oder der Eingang kam außerhalb des Zeitfensters: Prüfe Beginn und Länge.

**„Letzte Zusage via App und Home Assistant“ zeigt einen Einsatz nicht:** Prüfe in FF Agent, ob der
Einsatz in deinem Kalender steht und ob die beiden Schalter wie unter
[Einsatzkalender](#einsatzkalender) gesetzt sind. In der Diagnose zeigt der Block `calendar` die
Zahl der Einsätze, den letzten Fehler und je Alarm, ob sein Einsatz gefunden wurde.

**Reparatur-Meldung „Fremde Einsätze im Einsatzkalender“:** Im Kalender sind mehrere ältere Einsätze neu
dazugekommen. Schalte in FF Agent „nur meine Einsätze anzeigen (Teilnehmer)“ wieder ein. Sind es
wirklich deine Einsätze, richte den Kalender noch einmal ein und bestätige sie. Das kann vorkommen, wenn
„nur anstehende/aktive Einsätze anzeigen“ kurz eingeschaltet war und deine älteren Einsätze danach
zurückkommen.

**Home Assistant verlangt eine neue Anmeldung für den Einsatzkalender:** FF Agent hat den Zugriff
abgelehnt. Kopiere die URL der „Integrierten Authentifizierung“ neu und füge sie ein. Alarme und
Rückmeldungen laufen weiter.

**Zusage meldet einen Fehler:** Prüfe die Internetverbindung und, ob in FF Agent für den
aktuellen Einsatz eine Rückmeldung möglich ist (die Person muss dafür alarmiert worden
sein). Prüfe außerdem, ob die Rückmelde-URL noch gilt (*Neu konfigurieren*).

**„Das ist keine gültige Rückmelde-URL“:** Die URL muss `/app2/missionreplies/` enthalten
und auf `/accept` oder `/reject` enden, oder eine blanke UUID sein.

**Fehler melden:** Öffne ein Issue im Repository. Hänge nur die Diagnose an, **keine
Logs** (siehe [Datenschutz](#datenschutz)).

## Probleme melden und Fragen

- **Fehler gefunden?** Öffne ein [Issue][issues-url]. Beschreibe, was du getan hast, was du
  erwartet hast und was passiert ist, und hänge die Diagnose an (siehe
  [Fehlerbehebung](#fehlerbehebung)).
- **Fragen, Ideen, Erfahrungen?** Nutze die [Diskussionen][discussions-url].
- **Debug-Log:** *Einstellungen → Geräte & Dienste → FF Agent → Debug-Protokollierung
  aktivieren*. Problem nachstellen, die Protokollierung beenden; Home Assistant bietet das
  Log dann zum Download an.

> [!WARNING]
> Schwärze vor dem Posten von Logs, Screenshots oder Konfiguration Tokens, Webhook-URLs,
> ntfy-Themen, Namen, Adressen und echte Einsatzdaten. Wer eine Webhook-URL oder ein Thema
> kennt, kann falsche Alarme auslösen (siehe [Datenschutz](#datenschutz)).

## Mitmachen

Beiträge sind willkommen:

- Übersetzungen (Dateien unter `custom_components/ff_agent/translations/`)
- Rückmeldungen aus Tests mit einem echten FF Agent, besonders zu Zusage und Absage
- Pull Requests

## Unterstützen

Wenn dir die Integration nützt, freue ich mich über einen Stern auf GitHub. Wer das Projekt
darüber hinaus unterstützen möchte, kann mir einen Kaffee spendieren. Beides ist völlig
freiwillig.

[![Buy me a coffee][bmc-badge]][bmc-url]

## Weiterführende Links

- [Home Assistant](https://www.home-assistant.io/)
- [HACS-Dokumentation zu Custom Repositories](https://hacs.xyz/docs/faq/custom_repositories/)
- [CHANGELOG.md](CHANGELOG.md)
- [Diskussionen][discussions-url]

---

# English

Contents: [Disclaimer](#disclaimer) · [What it does](#what-the-integration-does-and-does-not-do) ·
[Requirements](#requirements) · [Installing](#installing) ·
[How does the alarm arrive?](#how-does-the-alarm-arrive) ·
[Setup](#setup-step-by-step) · [Token protection](#optional-token-protection) ·
[Options](#options) · [Reconfigure](#reconfigure) · [Scheduled tests](#scheduled-tests) ·
[What triggers what?](#what-triggers-what) ·
[Entities](#entities) ·
[Actions](#actions-services) · [Blueprints](#blueprints-for-automations) ·
[Examples](#example-automations) · [Dashboard](#example-dashboard) ·
[Testing automations](#testing-automations) ·
[Privacy](#privacy) ·
[Limitations](#known-limitations) · [Mission calendar](#mission-calendar) ·
[Removal](#removal) · [Troubleshooting](#troubleshooting) ·
[Issues and questions](#issues-and-questions) · [Contributing](#contributing) ·
[Support](#support-the-project) · [Resources](#further-resources)

The integration's user interface is available in German and English. Names of buttons,
options and entities below are the English texts of the interface. The names of the
FF Agent web UI are German and are quoted as they appear there, with an English
explanation where needed.

## Disclaimer

> [!WARNING]
> This is an unofficial, independent community project and is not affiliated with the
> provider of FF Agent. Trademarks and product names belong to their respective owners. Use
> at your own risk. The integration is **not a replacement** for the official alerting
> (pager/app). There is no guarantee that alarms are delivered, complete or on time.

## What the integration does and does not do

The integration is meant for **responders without admin rights in FF Agent**. One entry
belongs to exactly one person. Several people in one household create several entries.

**It does:**

- It reports every new alarm (after de-duplication of 30 s) to Home Assistant as an
  **event**, separately as "Alarm" and "Scheduled test". Automations start from it (light on,
  notification, open a gate). See the overview under [What triggers what?](#what-triggers-what)
- It shows "Mission active" (with a reset time) and the time of the last alarm.
- It can recognise **scheduled tests** in time windows that you set up (see
  [Scheduled tests](#scheduled-tests)).
- It sends **accept and decline** to FF Agent, through a button or an action. This also applies
  during a scheduled test.
- It can show **when you last accepted a mission**, even if you did that in the FF Agent app.
  For this it reads your personal calendar (see [Mission calendar](#mission-calendar)).
- It can switch "Mission active" off by hand ("Reset alarm") without contacting FF Agent.
- It can trigger a **simulated mission or scheduled test** inside Home Assistant only, through
  buttons or an action, so you can test your automations (see
  [Testing automations](#testing-automations)).

**It does not:**

- It does **not trigger alarms in FF Agent**. There is no code for the web API of FF Agent.
- It provides **no mission details** (keyword, place, type of alarm). The alarm call from
  FF Agent only counts as "there was an alarm".
- It does not tell a test alarm, a silent mission and a real alarm apart. A scheduled test is
  recognised only by its time, not by its content. A real mission in the time window counts as a
  scheduled test, too.

How it works: on an alarm, FF Agent calls a **personal webhook**. It points either directly
at Home Assistant (through Home Assistant Cloud or your own internet address) or at the free
service **ntfy**, from which Home Assistant picks up the alarm. For accept and decline, Home
Assistant calls your **personal mission reply URL** at FF Agent. The alarm always
arrives as a push; nothing is polled for it. Only if you set up the
[mission calendar](#mission-calendar) does Home Assistant retrieve it regularly.

## Requirements

- an FF Agent account with access to "Automatisierung" (automation) in the web UI
- Home Assistant 2026.3.0 or newer
- for the alarm **one of the two** (see
  [How does the alarm arrive?](#how-does-the-alarm-arrive)):
  - Home Assistant is **reachable from the internet**: Home Assistant Cloud (Nabu Casa) or
    your own internet address with HTTPS, or
  - the core integration **ntfy** (free; Home Assistant does not have to be reachable from
    outside)
- Accept and decline also work without either.

## Installing

**Through the HACS search (recommended):** The integration is listed in the HACS default
store. You do not need a custom repository.

1. In Home Assistant open *HACS*, go to *Integrations* and search for "FF Agent" at the top.
2. Open "FF Agent", choose the latest version (currently 1.2.4), download it and restart
   Home Assistant.
3. Under *Settings → Devices & services → Add integration* choose "FF Agent".

**Or with one click:** this button opens the repository page in HACS on your own Home
Assistant instance.

[![Open in HACS][my-hacs-badge]][my-hacs-url]

**Alternative: as a custom repository.** Only needed if "FF Agent" does not yet appear in the
HACS search for you, or if you want a different version, such as a pre-release.

1. In HACS open the menu (⋮) at the top right, choose *Custom repositories*, enter the URL
   `https://github.com/rauchstefan/ha-ff-agent` and add it with type "Integration".
2. Open "FF Agent", choose the wanted version, download it and restart Home Assistant.
3. Under *Settings → Devices & services → Add integration* choose "FF Agent".

**Manually (third option, without HACS):**

1. Copy the folder `custom_components/ff_agent` into the `custom_components` directory of
   your Home Assistant configuration.
2. Restart Home Assistant.
3. Add the integration as above.

> [!NOTE]
> **After every update** (HACS and manual): restart Home Assistant and hard-reload the page in
> the browser (Ctrl+F5, on a Mac Cmd+Shift+R). In the companion app, restart the app or clear
> the frontend cache in the app settings. Otherwise the dialogs of the integration may show
> no text or old text.
>
> **A new function to set up?** If an update brings a function that you have to set up first, a hint
> under *Settings → System → Repairs* shows you the way, for example for the mission calendar. It
> disappears as soon as the function is set up. If you do not need it, choose "Ignore". There is no
> such hint after a new setup.

## How does the alarm arrive?

On an alarm, FF Agent has to notify your Home Assistant. There are two ways; the setup asks
you ("Do you use Home Assistant Cloud?") and guides you step by step through the chosen
way. You can switch later at any time under *Reconfigure*.

- **Recommended: Home Assistant Cloud**, if you have it. The alarm arrives directly,
  without another service, and you can use the additional token. Your own internet address
  works the same way.
- **Free alternative: ntfy.** FF Agent sends the alarm to the service ntfy.sh, and the ntfy
  integration in Home Assistant picks it up.

| Way | Cost | Reachable from outside | Additional token | Third party sees alarm times |
|---|---|---|---|---|
| Direct (webhook) | Home Assistant Cloud: subscription; own address: your own effort | yes | yes | Home Assistant Cloud (when using the cloud) |
| ntfy | free | no | no | ntfy.sh |

## Setup step by step

1. **Copy the mission reply URL.** In the FF Agent web UI go to *Personen (persons) → (your
   name) → section "Übung/Einsatz" (exercise/operation) → "Weblinks für Einsatzmeldung"
   (web links for mission reply)* (the page is titled "URLs für Einsatzmeldung") and copy
   the accept URL. It looks like this:
   `https://www.ff-agent.com/app2/missionreplies/<REPLY_ID>/accept?transport=CAR`.
   The decline URL or the bare UUID are accepted as well. The URLs only apply to this person
   and to the currently active mission.
2. **Add the integration.** In Home Assistant choose *Add integration → FF Agent*. Fields:
   - **Name:** label of this entry, for example your name. The name becomes the device name
     and thus part of the entity IDs.
   - **Mission reply URL (accept):** the copied URL.

   The dialog then asks "Check the mission reply URL?". The check is voluntary; the integration
   sends **nothing** to FF Agent unless you choose it.
   - **Continue without a check:** The setup goes on directly.
   - **Check now:** Home Assistant calls your decline URL once. **Only choose this while no mission
     is open for you. Otherwise the check sends a real rejection in your name.** A mission stays
     open until it is closed in FF Agent. The check passes if FF Agent answers "kein passender
     Einsatz aktiv" (no matching mission active). It does not prove that the URL belongs to you.
     While a mission or a test alarm is active in Home Assistant, the check is locked.
3. **Choose the accept settings.** The step "Accepting: transport and location" asks for:
   - **Default transport:** "Car", "On foot" or "Bicycle". It is the starting value
     of the entity "Mode of transport", which you use to change it later.
   - **Location source:** where the location comes from that is sent with every acceptance.
     The choices are:
     - **No location** (default): no location is sent.
     - **Home position from Home Assistant:** The position is only read when accepting, so
       changes take effect immediately. If Home Assistant has no position set (0/0), the
       acceptance is sent without a location.
     - **Enter coordinates manually:** In the next step "Accepting: coordinates" you enter
       latitude (-90 to 90) and longitude (-180 to 180) in decimal degrees. The Home Assistant
       home position is suggested; the value saved is then a fixed copy.
     - **Person or device tracker (live location):** In the next step you choose the entity.
       Its current location is sent with every acceptance. If it has no location at that
       moment, the acceptance is sent without one.

   The mission reply URL stays unchanged; only the UUID and host are stored. The integration
   appends transport and location source to every acceptance. Nothing is sent now. You change
   both later under *Configure*. Changing the source deletes the values of the old source;
   other options stay. Existing entries with a location entity keep working unchanged (they
   count as live location).
4. **Choose the alarm way.** To the question "Do you use Home Assistant Cloud?" you answer
   "Yes (recommended)" (continue with
   [Route A](#route-a-home-assistant-cloud-or-own-address)) or "No" (a pointer to ntfy,
   continue with [Route B](#route-b-ntfy-free)). If Home Assistant Cloud is already active,
   the question says so, but does not decide for you.

### Route A: Home Assistant Cloud or own address

1. **Reachability.** With "Yes" the setup checks how Home Assistant can be reached:
   - Home Assistant Cloud connected: a cloudhook URL is created, for example
     `https://hooks.nabu.casa/<...>`.
   - your own internet address (under *Settings → System → Network*):
     `https://<your-external-url>/api/webhook/<WEBHOOK_ID>`. If a Home Assistant Cloud
     subscription is active at the same time, the setup uses the cloud address, also
     through the option "I have my own internet address".
   - Home Assistant Cloud set up but not connected: the dialog shows what to check, with
     "Try again" and "Use ntfy instead (free)".
   - none of these: the dialog "Set up Home Assistant Cloud" leads you in numbered steps to
     the cloud page of your Home Assistant (link in the dialog), to signing in, and back to
     "Check again". The cloud is a paid subscription that you can try for free first. From
     December 2026 it is called "Home Assistant Link". Instead of the cloud you can also
     enter your own internet address.
   - No dead end: "Use ntfy instead (free)" switches to Route B. "Continue anyway (accept
     and decline only, add the alarm later)" saves the entry without an alarm; accept and
     decline work, and you add the alarm later under *Reconfigure*.

   A note on DS-Lite connections (many cable and fibre connections in Germany): port
   forwarding from the internet is usually not possible there. Use Home Assistant Cloud or
   ntfy then.
2. **Create the webhook in FF Agent.** In the FF Agent web UI go to *Automatisierung
   (automation) → Persönliche Webhooks (personal webhooks) → Webhook hinzufügen (add
   webhook)* and fill in **every field** according to this table:

   | Field in FF Agent | Value | Reason |
   |---|---|---|
   | Type | Alarm | the only choice |
   | Webhooktyp (webhook type) | Generischer Webhook (generic webhook) | freely configurable, fits Home Assistant |
   | Name | free, e.g. "Home Assistant" | only shown in FF Agent |
   | Aktiv (active) | on | otherwise nothing is called |
   | auch für Testalarme (also for test alarms) | on (for testing) | You can check the whole chain. **Automations then also run for test alarms.** |
   | auch für Infoalarme (also for info alarms) | off | Info alarms are not missions (assumption, unverified) |
   | auch für stille Einsätze (also for silent missions) | as you like, suggestion: on | You are involved. If you do not want an announcement at night, filter in the automation. |
   | Zeitplan aktiviert (schedule enabled) | off | Home Assistant should see every alarm. Time windows can be modelled more precisely in automations. |
   | Methode (method) | POST | Home Assistant default for webhooks, no data in the URL. Home Assistant accepts GET as well. |
   | URL | the displayed webhook URL, with `https://` | FF Agent must be able to reach it from outside |
   | Basis-Authentifizierung (basic authentication) | empty | not used |
   | Header | optional, only for the token protection: `X-FF-Agent-Token` = displayed token | Enter it first and check it in the diagnostics, then switch the requirement on (see [Token protection](#optional-token-protection)). |
   | Inhalt / Query-Parameter (content / query parameters) | empty | placeholders with mission data are not documented |

   FF Agent aborts calls after 5 seconds. Home Assistant answers immediately.
3. **Test.** Have a test alarm triggered (test alarms are on). Afterwards the event entity
   "Alarm" in Home Assistant must show a new timestamp and "Mission active" must turn on.

A note on repeated calls: several calls within 30 seconds after the last recognised alarm
count as one alarm. You may point up to three webhooks in FF Agent at the same address.

### Route B: ntfy (free)

The setup dialog "Set up the alarm through ntfy" shows a random, secret **topic** (32
characters) and the finished address for FF Agent. Best open the links in the dialog in a
new tab and keep the dialog open.

1. **Add the ntfy integration** (link in the dialog). Keep the service URL
   `https://ntfy.sh`, leave username and password empty. If ntfy is already set up, open the
   ntfy integration and choose "Add topic".
2. **Subscribe to the topic:** "Enter topic", paste the displayed topic, display name
   "FF Agent Alarm". Without a display name the secret topic appears as the name of the
   entity.
3. **Create a generic webhook in FF Agent** (*Automatisierung → Persönliche Webhooks →
   Webhook hinzufügen*): Type Alarm, method **GET**, URL `https://ntfy.sh/<topic>/trigger`
   (exactly as shown in the dialog), active on, also for test alarms on (for testing), also
   for info alarms off, schedule off. Basic authentication, headers, content and query
   parameters stay **empty**.
4. **Choose "Done, find the entity" in the FF Agent setup.** The integration looks for the
   entity of the topic itself. Only if it finds nothing do you choose it yourself (or a
   topic you have already subscribed to). The final dialog only repeats the values if the
   chosen entity has another address than the one shown.
5. **Check with a test alarm:** "Mission active" turns on.

The order matters: subscribe first, then enter it in FF Agent. ntfy does not deliver a
message that arrived before the subscription. "Use Home Assistant Cloud after all" is also
possible in the dialog at any time.

## Optional token protection

Route A only. With ntfy, custom headers do not reach the subscriber; there the topic is the
only protection.

The webhook URL alone is the secret. Anyone who knows it can trigger a false "Mission active"
**without the token requirement**. If you attach security-relevant actions to the alarm
(open a gate, unlock a door), switch the token requirement on. The integration always
generates a token during setup.

1. Open *Configure* on the entry. It shows the header name `X-FF-Agent-Token` and the
   token.
2. In FF Agent, add a header with this name and value to the webhook.
3. Trigger a test alarm and download the diagnostics. Under `stats` → `last_call` →
   `header_names` there must be `x-ff-agent-token`.
4. Only then switch on "Require additional token" in the options.

Home Assistant answers calls without a valid token with 401 and discards them. A repair
notice ("FF Agent webhook call rejected") appears and disappears with the next accepted
call. A rejected alarm should not go unnoticed.

The option is **off** by default because it is not proven that Nabu Casa passes custom
headers through. If the header does not arrive there, every alarm would be discarded. If the
diagnostics do not show the header, leave the option off.

## Options

*Settings → Devices & services → FF Agent → Configure.* The dialog is a menu with three items:
**General settings** (this section), **Regular tests** (see [Scheduled tests](#scheduled-tests)) and
**Mission calendar** (see [Mission calendar](#mission-calendar)).
Under "General settings" the dialog shows the
current webhook URL, the kind of address, the header name and the token. With ntfy it shows
the ntfy entity and the address for FF Agent instead; the switch "Require additional token"
does not exist there (a value that was set is kept for a later switch back).

| Option | Meaning |
|---|---|
| Require additional token | As above. Default: off. |
| Reset time of "Mission active" | Minutes without a new alarm after which "Mission active" turns off (1 to 1440, default 30). A new alarm restarts the time. It does not apply to "Scheduled test active". |
| Default transport | Starting value of the entity "Mode of transport": "Car", "On foot" or "Bicycle". Another default applies right away and replaces the choice there. See [Choosing the mode of transport](#choosing-the-mode-of-transport). |
| Location source | "No location" (default), "Home position from Home Assistant" (read when accepting), "Enter coordinates manually" (latitude and longitude in decimal degrees) or "Person or device tracker (live location)". Changing the source deletes the values of the old source. Existing entries with a location entity keep working unchanged. |

> [!IMPORTANT]
> Saving the options reloads the integration. An alarm that is active at that
> moment is **reset** ("Mission active" turns off, the window against duplicate alarms is open
> again; "Scheduled test active" turns off too, the counters stay). So do not change options in
> the middle of a mission or a time window.

## Reconfigure

*Settings → Devices & services → FF Agent → three-dot menu → Reconfigure.*

- **New mission reply URL (accept):** Only fill in if the URL has changed, for example after
  regenerating the UUID in FF Agent. Empty means unchanged. The current URL is not shown.
  If the new URL belongs to another existing entry, the dialog aborts. You can have a new URL
  checked as during setup. **With an open mission the check sends a real rejection.**
- **How does Home Assistant receive the alarm?** Through Home Assistant Cloud or your own
  internet address (recommended; requires a cloud subscription or an address reachable from
  the internet, i.e. IP address or domain) or free through ntfy (no subscription, Home
  Assistant does not have to be reachable from the internet). When you switch, the same
  setup dialogs as during setup guide you through the steps. Afterwards delete the old
  webhook in FF Agent. A cloudhook is deleted when you switch to ntfy. If you stay with
  ntfy and only change the mission reply URL, the dialog saves directly without the ntfy
  dialog.
- **Create a new secret address:** For the direct way a new webhook address and a new
  token, for ntfy a new topic (the dormant webhook address and token are renewed as well).
  The old address stops working afterwards. The dialog shows the new values; enter them in
  FF Agent. If the token requirement is on, Home Assistant rejects alarms until the new
  header is entered in FF Agent. Useful if the address has become known.
- If the entry was saved with "Continue anyway" (internal address only) and you have since
  got Home Assistant Cloud or your own address: just open *Reconfigure* and save. The setup
  then creates the reachable address.

A reconfigure with a change also **reloads the integration and resets a running alarm.**

## Scheduled tests

Some tests come back regularly, for example every Wednesday at 19:00 or on the last Saturday of
the month at 11:00. You can set up up to **three times**. If an alarm from FF Agent arrives in the
time window of a time, it counts as a **scheduled test**: "Scheduled test active" turns on and the
event "Scheduled test" fires. "Mission active" and the event "Alarm" stay silent.

**Set up, change, delete:** *Settings → Devices & services → FF Agent → Configure → Regular tests.*
There are *Add a time*, *Change a time* and *Delete a time*. If there is more than one time, the
dialog first asks which one you mean. The overview shows one line per time, for example "Time 1:
every week, Wednesday, 19:00, 5 min, up to 4 calls". Without a time it says "No time set up yet".
With three times, "Add a time" is missing. Each dialog saves one time. Saving reloads the
integration (see below).

### The settings of a time

| Setting | Meaning |
|---|---|
| Frequency | every week, or the first, second, third, fourth or last weekday of the month |
| Weekday | Monday to Sunday |
| Start | time of day in the time zone of Home Assistant |
| Length of the time window | 1 to 60 minutes from the start, default 5 |
| Treat further alarms in the time window as a real mission | switch. Off: all alarms in the time window are scheduled tests. On: the number x applies |
| Calls that count as a test | the number x, 1 to 50. Only with the switch on |

A time 19:00 with 5 minutes covers the alarms from 19:00:00 up to 19:04:59.

### The number x

- **Without a number** (switch off): every alarm in the whole time window counts as a scheduled
  test. "Mission active" never turns on in the window.
- **With the number x:** the first x calls in the window are scheduled tests. From call x+1 on,
  every further alarm in the window is a real mission, and "Mission active" turns on. With x = 4
  the 5th call is real.

A call is an accepted request from FF Agent. If, for example, four groups each cause one call in a
scheduled test, you enter x = 4. A fifth call in the same time window counts as a real mission.

**You have to find the number yourself.** It depends on the configuration in FF Agent and on your
dispatch centre. Leave the switch off at first, wait for the next test of your dispatch centre and
then read the sensor "Calls during the last test (time 1)"
(or the matching one for another time). It shows all calls in the last time window of that time,
including those above x. Enter this number as x. The tests "Simulate mission" and "Simulate
scheduled test" are not counted.

> [!WARNING]
> **A real mission in the time window counts as a scheduled test.** Home Assistant gets no mission
> data from FF Agent and cannot tell a scheduled test from a real mission. This is a technical
> limit. Up to the number x every alarm in the window counts as a scheduled test, including a real
> one; without a number the whole window does. If in doubt, check FF Agent or your pager. Accepting
> and declining are still sent to FF Agent during a scheduled test, as with every alarm.

### How the calls are counted

- Every accepted call in the window counts, including a repeat within 30 seconds. Two webhooks in
  FF Agent pointing at the same address count twice. Rejected calls (wrong token) do not count.
- A call after the end of the time window is a real mission, even if it comes only seconds later.
- "Scheduled test active" ends with the time window. "Reset scheduled test" ends it earlier; the
  counting goes on.
- A scheduled test does not extend a running mission. If a mission is already running, "Mission
  active" stays on until its reset time.
- The counter survives a restart and a reload. The next time window starts again at 1.
- The time zone of Home Assistant is read again with every call. If the start falls into the skipped
  hour of the daylight saving change, the window starts one hour later. A window over midnight
  belongs to the day on which it starts.

### If you change something

| Change | Effect |
|---|---|
| Time added while its window is running | applies from the next call; earlier calls are not counted afterwards |
| Length or number x changed | the counter goes on; the new number applies from the next call |
| Weekday, start or frequency changed | new window, new counter |
| Time deleted | calls count as real missions from now on; its counter is gone |

Saving reloads the integration. "Mission active" and "Scheduled test active" turn off; the counters
stay.

**After a new time Home Assistant reloads the integration once more, about 30 seconds later**, because
entities were enabled. An alarm or a simulation that begins in these 30 seconds is reset then. So wait
for that before you test. Changing and deleting a time cause no second reload.

The scheduled-test entities follow the times: the first time enables them, deleting the last one
disables them again (see [Entities](#entities)). "Last scheduled test" shows its old value again if you
add a new time within 7 days, otherwise "Unknown" until the next scheduled test.

### Notes

- **Choose the window a bit longer.** A late call after the end counts as a real mission.
- **Do not let times overlap.** Overlapping times count separately;
  a call in the overlap counts for both. If one of them exceeds its number, the alarm counts as
  real. "Scheduled test active" ends with the latest window involved.
- **Automations on "Mission active"** do not start in the time window. They start only at call x+1,
  when "Mission active" turns on.
- **Automations on the event "Alarm"** also start only at call x+1 in the time window, and without a
  number x not at all. **This also applies if the call is a real mission.** If an automation should
  run then as well, choose "Alarm" **and** "Scheduled test" (trigger from version 1.1.0
  on):

```yaml
automation:
  - alias: "Alarm: light on (also for a scheduled test)"
    mode: restart
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id:
            - event.ff_agent_alarm  # event "Alarm" of the entry
            - event.ff_agent_scheduled_test  # event "Scheduled test"; German: event.ff_agent_probealarm
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

- **`mode: restart`:** In mode `single` an automation does not restart while its run from the
  scheduled test is still waiting. Then call x+1 is missing. Use `mode: restart`, as the
  blueprints do.
- **Blueprints:** here, too, the selected events decide. Without "Scheduled test", a real mission in
  the time window stays silent until the number x is exceeded. Call x+1 always runs. The buttons of
  the phone notification really send to FF Agent during a scheduled test. Details under
  [Blueprints](#blueprints-for-automations).

### Example

A time "every week, Wednesday, 19:00, 5 minutes, up to 4 calls":

| Call | Result |
|---|---|
| 1st to 4th in the window (19:00:00 to 19:04:59) | scheduled test, "Scheduled test active" turns on, event "Scheduled test" |
| 5th in the same window | real mission, "Mission active" turns on in addition, event "Alarm" |
| from 19:05:00 on | real mission, outside the time window, event "Alarm" |

## What triggers what?

Every new alarm is reported by **exactly one** of two events (event entities): "Alarm" or "Scheduled
test". The attribute `simulated` tells whether you triggered it yourself in Home Assistant.

### What happens in which case

| Case | Event | Turns on | Counters and "Last …" | Does anything go to FF Agent? |
|---|---|---|---|---|
| **Alarm from FF Agent outside a time window** (real mission, also a test alarm or a silent mission) | "Alarm", `simulated: false` | "Mission active", until the reset time | alarm counters +1, new "Last alarm". Accepting counts for "Accepted missions" | Yes, accepting and declining are sent |
| **Scheduled test:** call in the time window, up to the number x or without a number. **A real mission counts as one here, too** | "Scheduled test", `simulated: false` | "Scheduled test active", until the end of the time window | alarm counters and "Last alarm" stay. New "Last scheduled test", "Calls during the last test" +1. Accepting does not count as an accepted mission, unless a real mission is still running at the same time ("Mission active" is on): then it counts for that one | Yes, accepting and declining are **really** sent |
| **Call above the number x** in the time window | "Alarm", `simulated: false` | "Mission active", in addition to "Scheduled test active" | as for a mission, plus "Calls during the last test" +1 | Yes |
| **"Simulate mission"** or `ff_agent.simulate_alarm` with `kind: mission` (default) | "Alarm", `simulated: true` | "Mission active", until the reset time | nothing changes | No, accepting and declining are blocked until it ends |
| **"Simulate scheduled test"** or `ff_agent.simulate_alarm` with `kind: scheduled_test` (needs a time) | "Scheduled test", `simulated: true` | "Scheduled test active", 5 minutes | nothing changes | No, accepting and declining are blocked until it ends |

In addition:

- **Repetitions are not reported.** Another call of the same kind within 30 seconds fires no event. In
  the time window it still counts for "Calls during the last test". A real alarm after a scheduled
  test is always reported.
- **A call from FF Agent ends a running simulation** and fires its own event. If an alarm from FF
  Agent is already active, a simulation is rejected and there is no event.
- **A restart, a reload, a reset, accepting and declining** fire no event. Neither does adding or
  deleting a time.
- **Without a scheduled test time** there are no scheduled tests: every alarm from FF Agent fires
  "Alarm". The event "Scheduled test" is disabled, and "Simulate scheduled test" is rejected with an
  error.

### When the trigger "Alarm received" fires

It listens to exactly the events you choose as the target and fires once per alarm.

| Target | Mission and call above x | Scheduled test | "Simulate mission" | "Simulate scheduled test" |
|---|---|---|---|---|
| "Alarm" only | fires | **does not fire** | fires | does not fire |
| "Scheduled test" only | does not fire | fires | does not fire | fires |
| "Alarm" and "Scheduled test" | fires | fires | fires | fires |
| device, area or label | fires | fires | fires | fires (see below) |

- **"Alarm" only can leave out a real mission:** in the time window it counts as a scheduled test
  until the number x is exceeded. If in doubt, choose both events.
- **Device, area and label** only cover enabled and visible entities. Without a scheduled test time the
  event "Scheduled test" is disabled, and there are no scheduled tests. The first time brings it in
  without a change of the automation. If you hide an event yourself, the automation only starts if you
  choose it directly. With an area or a label, both events must belong to
  it, through their device or on their own.
- **Leaving out simulations:** the condition `{{ not trigger.simulated }}` skips "Simulate mission" and
  "Simulate scheduled test".

### What the blueprints do

Here, too, you choose the events, in the field "Events" ("Events of the person" for the phone
notification).

| Case | Light and announcement | Phone notification |
|---|---|---|
| Mission and call above x | run if "Alarm" is selected | sent if "Alarm" is selected; the buttons send to FF Agent |
| Scheduled test | only run if "Scheduled test" is selected; announcement with its own prefix | only sent if "Scheduled test" is selected, with its own prefix; the buttons **really** send to FF Agent |
| "Simulate mission" | run if "Alarm" is selected and the switch "Also for "Simulate mission"" is on | sent if "Alarm" is selected; the buttons send nothing |
| "Simulate scheduled test" | run if "Scheduled test" is selected; the switch does not apply here | sent if "Scheduled test" is selected; the buttons send nothing |
| "Run actions" in the interface | always run, without checking the conditions, as for "Simulate mission" | always sent, as for "Simulate mission"; the buttons send nothing |

## Entities

All entities belong to one device per entry (type service).

| Entity | Kind | Behaviour |
|---|---|---|
| Alarm | Event | Event type `alarm` on every new mission, on a call above the number x and on "Simulate mission". It stays silent for a scheduled test. Target of the recommended [trigger "Alarm received"](#trigger-alarm-received) for automations. The attribute `simulated` is `true` for "Simulate mission", otherwise `false`. See [What triggers what?](#what-triggers-what) |
| Scheduled test | Event | Event type `scheduled_test` on every scheduled test and on "Simulate scheduled test". **A real mission in the time window is reported here, too**, until the number x is exceeded. The attribute `simulated` is `true` for "Simulate scheduled test", otherwise `false`. Disabled while no time is set up. |
| Mission active (earlier "Alarm active") | Binary sensor | On at a real mission and at "Simulate mission". Off after the reset time, with "Reset alarm", after a restart or reload. A scheduled test does not switch it on; only the call after the number x does. With the German interface the entity is `binary_sensor.ff_agent_einsatz_aktiv`; existing entries keep `binary_sensor.ff_agent_alarm_aktiv`. |
| Scheduled test active | Binary sensor | On at a scheduled test and at "Simulate scheduled test". Off at the end of the time window, after 5 minutes for "Simulate scheduled test", with "Reset scheduled test", after a restart or reload. Disabled while no time is set up. |
| Last alarm | Sensor (timestamp) | Time of the last alarm counted as real. Scheduled tests and simulations do not count. Survives a restart. |
| Total alarms | Sensor (counter) | Number of all alarms counted as real, starting at 0. See [Counting alarms](#counting-alarms). |
| Alarms today, Alarms this month, Alarms this year | Sensor (counter) | The same count for the current day, month and year. Goes to 0 at midnight when the next period starts. |
| Total accepted missions | Sensor (counter) | Number of counted alarms that you accepted through Home Assistant while "Mission active" was on; with a [mission calendar](#mission-calendar) also acceptances in the FF Agent app. See [Counting accepted missions](#counting-accepted-missions). |
| Accepted missions today, this month, this year | Sensor (counter) | Three sensors with the same count for the current day, month and year. What counts is the time of the alarm, not of the reply. |
| Last scheduled test | Sensor (timestamp) | Time of the last scheduled test. Survives a restart. "Simulate scheduled test" does not change it. Disabled while no time is set up. |
| Calls during the last test (time 1, 2, 3) | Sensor | Number of all calls in the last time window of the time, including those above the number x. Counts live. Category diagnostic; unknown before the first call. Disabled while its time is missing. |
| Last reply via Home Assistant | Sensor | Result of the last reply that Home Assistant sent: `Accepted`, `Declined`, `Failed` or `No open mission` (FF Agent recorded nothing). Replies from the app are not shown here. Called "Last reply" up to 1.1.0 and "Last reply (Home Assistant)" in 1.2.0; existing entries keep their entity ID. |
| Last acceptance via app and Home Assistant | Sensor (timestamp) | Date and time of your last acceptance: the start of the latest mission in your mission calendar or the time of your last acceptance through Home Assistant, whichever is later. Disabled without a calendar. Replaces the binary sensor "Last mission accepted (app and Home Assistant)" of 1.2.0. See [Mission calendar](#mission-calendar). |
| Mode of transport | Select | "Car", "On foot" or "Bicycle": what is sent when you accept. The choice stays until you change it. See [Choosing the mode of transport](#choosing-the-mode-of-transport). |
| Accept | Button | Accepts with the chosen mode of transport and optionally the location |
| Decline | Button | Declines |
| Reset alarm | Button | Turns "Mission active" off right away and stops the reset time. "Last alarm" stays, and the 30-second window against duplicate alarms keeps running: a repeat of the same alarm does not turn "Mission active" on again, a new alarm afterwards does. Ends "Simulate mission" and lifts its lock. Without an active mission nothing happens, and nothing is sent to FF Agent. |
| Reset scheduled test | Button | Turns "Scheduled test active" off right away, before the time window ends. Further calls are still counted. Ends "Simulate scheduled test" and lifts its lock. Without an active scheduled test nothing happens. Disabled while no time is set up. |
| Simulate mission | Button | Triggers a mission in Home Assistant only, so you can test your automations. Accepting and declining are blocked until it ends. Category diagnostic. See [Testing automations](#testing-automations). |
| Simulate scheduled test | Button | Triggers a scheduled test in Home Assistant only, for 5 minutes. Otherwise like "Simulate mission". Category diagnostic. Disabled while no time is set up. |
| Alarm path connected | Binary sensor | On if Home Assistant can receive on the alarm path that is set up, off during an outage, unknown with an own address. Does not check the setup in FF Agent. Category diagnostic. Hidden while no alarm path is set up. See [Alarm path connected](#alarm-path-connected). |

There are 27 entities. Without a scheduled test time, eight of them are **disabled**: the event
"Scheduled test", "Scheduled test active", "Last scheduled test", the three calls sensors, "Reset
scheduled test" and "Simulate scheduled test". "Simulate mission" is always enabled.
Without a mission calendar "Last acceptance via app and Home Assistant" is disabled as well. The
rules for times apply to the calendar, too.

- **Automatic:** the first time enables the scheduled-test entities, and each time its calls sensor.
  Deleting the last time disables them again.
- **What you disabled or hid yourself stays that way**, also with a new time.
- **Enabling by hand** works without a time, too, and survives a restart. If you add a time after that
  and delete it again, these entities are disabled as well.
- **Finding them:** *Settings → Devices & services → Entities*, and let the filter show disabled
  entities.

> **Do not disable the event "Scheduled test" while a time is set up.** Otherwise no event at all
> fires in the time window, **not even for a real mission**, until the number x is exceeded.

Entity IDs start with the name of the entry, for example `event.ff_agent_alarm`. The rest
depends on the name and the language (with the German interface, for example,
`binary_sensor.ff_agent_einsatz_aktiv`; existing entries keep `binary_sensor.ff_agent_alarm_aktiv`). Find them under *Settings → Devices & services → FF
Agent → device* and choose entities in automations through the interface instead of typing
IDs.

### Counting alarms

"Total alarms", "Alarms today", "Alarms this month" and "Alarms this year" count every new alarm that
counts as a real mission.

| Call | Counted? |
|---|---|
| Alarm from FF Agent | Yes |
| **Test alarm from FF Agent** and silent mission | **Yes.** Home Assistant cannot tell them apart from a real alarm |
| Repetition within 30 seconds | No |
| Scheduled test | No, only the call after the number x |
| "Simulate mission", "Simulate scheduled test" and `ff_agent.simulate_alarm` | No |

- **Start at 0:** counting starts with the installation of this function. Earlier alarms are missing.
- **Day, month and year** follow the time zone of Home Assistant. What counts is the time at which the
  alarm arrives. If Home Assistant was not running at midnight, the value is right after the start.
- **A restart or reload** does not change the numbers. If Home Assistant crashes in the first second
  after an alarm, that one can be missing. A repetition within 30 seconds counts once more if there
  was a restart or reload in between.
- **You cannot reset** the counters. Deleting the entry deletes them as well.
- **Long-term statistics:** all four work with the "Statistics graph" card. For "missions per month",
  "Total alarms" with the period *Month* and the value *Change* is enough.

### Counting accepted missions

"Total accepted missions", "Accepted missions today", "Accepted missions this month" and "Accepted
missions this year" show how many of the [counted alarms](#counting-alarms) you accepted.

> [!IMPORTANT]
> **Without a [mission calendar](#mission-calendar)** only acceptances through Home Assistant count: with
> the "Accept" button, the action `ff_agent.accept` or the button in the phone notification. They count at
> once, but **only while "Mission active" is on**, that is until the end of the reset time (30 minutes
> by default) or until "Reset alarm", a restart or a reload.
>
> **With a mission calendar** every alarm whose mission shows up in your calendar counts as well, so an
> acceptance in the FF Agent app does, too. See
> [Counting acceptances from the calendar](#counting-acceptances-from-the-calendar).

- **At most one per alarm:** accepting a second time, also with another mode of transport, does not
  count again.
- **The last reply counts:** if you decline while the same mission is still active, the count is
  taken back. If you accept again after that, it counts again. Without a mission calendar, declining
  after the end changes nothing.
- **Only replies that were sent successfully:** if accepting or declining fails, the count stays as
  it was. Without an answer it is unknown whether FF Agent received the reply. Send it again then.
- **Two alarms shortly after each other:** the reply is for the latest alarm.
- **Day, month and year of the alarm:** if the alarm arrives before midnight and you accept after it,
  it counts for the day before.
- Tests from Home Assistant and scheduled tests do not count. Starting at 0, restarts and long-term
  statistics work as described under "Counting alarms".

#### Counting acceptances from the calendar

With a [mission calendar](#mission-calendar) the integration compares every retrieval with the alarms of the
last 14 days, and at least with the latest one:

- **The mission shows up in the calendar:** the alarm counts as accepted, at most once, even if you also
  accepted through Home Assistant. The mission has to start at most 30 minutes before and 5 minutes after
  the alarm.
- **The mission is missing in the calendar:** as long as it was never in there, nothing changes.
- **The mission disappears from the calendar:** if it is missing in two retrievals in a row, the count is
  taken back, even if you accepted through Home Assistant. This happens when you decline in the app
  afterwards. If the calendar is suddenly completely empty and held several missions before, nothing changes.
- **Declining through Home Assistant:** it takes the count back, also after the end of "Mission active", and
  is then for the latest alarm if that is at most 24 hours old. It changes nothing for older alarms. If the
  mission stays in the calendar, it only counts again after it has been missing once or you accept again.
- **Only alarms that Home Assistant received:** older missions in the calendar are not counted.
- An acceptance in the app only shows up after a [retrieval](#mission-calendar), sometimes hours later.

### Choosing the mode of transport

The entity "Mode of transport" decides what "Accept" sends to FF Agent. Without a choice it shows the
default transport from the options.

- **The choice does not fall back.** It stays until you change it, also after a restart, so it
  **also applies to the next mission**. If you choose "Bicycle" today, you will still accept with
  "Bicycle" in three weeks. Change it back if needed.
- **It applies everywhere:** to the "Accept" button, to "Accept" in the phone notification
  (blueprint) and to the action `ff_agent.accept` without `transport`. The phone does not show
  the choice when you accept.
- **Choosing alone sends nothing.** If you have already accepted, press "Accept" again afterwards. The
  integration then sends once more; check in FF Agent that the new mode of transport is shown there.
- **Another default transport in the options** applies right away and replaces the choice. Other
  options do not change it.

If a fixed mode of transport should apply again after every mission, set the entity back with an
automation (action `select.select_option`, values `car`, `feet`, `bicycle`).

### Alarm path connected

The sensor shows whether Home Assistant can currently receive on the alarm path that is set up.

**The sensor does not check the setup in FF Agent.** Home Assistant does not know whether the
webhook exists there and is active, whether address and header are correct, or whether you are
alerted. "Connected" only means that the side of Home Assistant is ready. Only a test alarm from
FF Agent checks the whole chain.

| Alarm path | Connected | Disconnected | Unknown | Not detectable |
|---|---|---|---|---|
| Home Assistant Cloud | The cloud is connected | The cloud is disconnected or logged out, the subscription has expired, or the cloud address was deleted | never | The cloud address was lost while FF Agent was not loaded in Home Assistant |
| Own address | never | No external address is set in Home Assistant | An address is set. Home Assistant cannot check whether it can be reached from the internet | Errors of DNS, router, certificate or tunnel |
| ntfy | The ntfy entity is available | The ntfy entity is unavailable, missing or disabled | never | FF Agent uses another topic. ntfy reports an outage with a delay, after a start only after about 70 seconds |

**Own address: "Unknown" is the expected value and not an error.** It does not change, not even when
alarms arrive. Only if you remove the external address in Home Assistant does the sensor switch to
"Disconnected".

The attribute `reason` names the reason, `alarm_path` the path:

| `reason` | Meaning |
|---|---|
| `cloud_disconnected` | Home Assistant Cloud is not connected |
| `cloudhook_missing` | The cloud address was deleted or replaced. Save *Reconfigure* and enter the new address in FF Agent |
| `no_external_address` | No internet address is set in Home Assistant |
| `not_verifiable` | Cannot be checked from Home Assistant (own address) |
| `ntfy_disconnected` | The ntfy integration has no connection |
| `ntfy_entity_missing` | The ntfy entity is missing or disabled |

After a restart and during short interruptions the sensor is "Disconnected" for a moment. So use
`for:` in automations, for example with 10 minutes. Choose the entity through the interface; its
ID depends on the name and the language:

```yaml
automation:
  - alias: "FF Agent: alarm path down"
    triggers:
      - trigger: state
        entity_id: binary_sensor.ff_agent_alarm_path_connected
        to: "off"
        for: "00:10:00"
    actions:
      - action: persistent_notification.create
        data:
          title: "FF Agent"
          message: "Home Assistant has not been able to receive an alarm for 10 minutes."
```

### Trigger "Alarm received"

From version 1.1.0 on there is the automation trigger "Alarm received"
(`ff_agent.alarm_received`). It is the **recommended way**: it fires on every new alarm of the
chosen events and needs no filters. A reload, a restart, disabling and renaming do not fire it. In the automation editor
you find it under "FF Agent"; in YAML it looks like this:

```yaml
triggers:
  - trigger: ff_agent.alarm_received
    target:
      entity_id:
        - event.ff_agent_alarm  # event "Alarm" of the entry
        - event.ff_agent_scheduled_test  # only if it should also fire for a scheduled test
```

- **Target (required):** the event "Alarm", "Scheduled test" or both, also of several people. Device,
  area and label work as well and cover both, as long as they are not hidden or disabled. It fires once per
  alarm, with several people once per person.
- **The choice decides about the kind of alarm.** "Alarm" stands for missions, "Scheduled test" for
  scheduled tests. There is no further setting. See the table under
  [What triggers what?](#when-the-trigger-alarm-received-fires)
- **"Alarm" only can leave out a real mission:** in the time window of a scheduled test a real
  mission counts as a test as well, until the number x is exceeded (see
  [Scheduled tests](#scheduled-tests)).
- **Simulations fire it too**, so you can check your automation. If a gate or siren should not
  start then, add the condition `{{ not trigger.simulated }}`.
- **Data for templates:** `trigger.entity_id` (which entity, so which person),
  `trigger.simulated` and `trigger.scheduled_test` (`true` if the event "Scheduled test" fired,
  otherwise `false`), plus `trigger.from_state` and `trigger.to_state`. They are missing with "Run actions" in the
  interface. Check the kind of alarm with these data and not with "Mission active": that entity
  switches shortly after the trigger.

### Example with a `state` trigger

Instead of the trigger "Alarm received" you can use a `state` trigger on the event entity. It needs
the filters below. "Alarm" stays silent in the time window of a scheduled test until the number x is
exceeded. If the automation should run then as well, add `event.ff_agent_scheduled_test`:

```yaml
automation:
  - alias: "Alarm: light on (state trigger)"
    triggers:
      - trigger: state
        entity_id: event.ff_agent_alarm  # event entity "Alarm" of the entry
        not_from: unavailable
        not_to: [unavailable, unknown]
    conditions:
      - "{{ trigger.from_state is not none and trigger.to_state is not none }}"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

> [!IMPORTANT]
> **Mandatory filter for `state` triggers on the event entity:** A `state` trigger needs
> `not_from: unavailable` and `not_to: [unavailable, unknown]`, plus the condition
> `{{ trigger.from_state is not none and trigger.to_state is not none }}`.
> On every reload and every restart the event entity
> briefly becomes `unavailable` and then restores the old timestamp. Without the filters the
> automation would take that for a new alarm and fire, for example after saving the options.
> `unknown` must not be in `not_from`: a freshly set up event entity is `unknown`, and the
> first alarm changes from exactly there to the timestamp. The condition catches disabling or
> renaming the entity, which creates no new state, and enabling it again, where there is no old
> one.

## Actions (services)

All actions need the ID of the entry (`config_entry_id`). Choose it in the interface
through the "Entry" selector.

- **`ff_agent.accept`** (Accept)
  - `config_entry_id` (required): the entry of the person who accepts
  - `transport` (optional): mode of transport `car`, `feet` (on foot) or `bicycle`. Without
    it the choice of the entity "Mode of transport" applies. A given value takes precedence
    and does not change the entity. Home Assistant stores the values in lower case; `CAR`,
    `FEET` and `BICYCLE` are sent to FF Agent.
  - `latitude` and `longitude` (optional): location, only both together. It takes precedence
    over the location source from the options. Without them the location source from the
    options applies; if none is set, no location is sent.
- **`ff_agent.reject`** (Decline)
  - `config_entry_id` (required)
- **`ff_agent.reset_alarm`** (Reset alarm)
  - `config_entry_id` (required): the entry of the person whose "Mission active" should turn
    off. Works like the button: no call to FF Agent, nothing happens without an active
    alarm.
- **`ff_agent.reset_scheduled_test`** (Reset scheduled test)
  - `config_entry_id` (required): the entry of the person whose "Scheduled test active" should
    turn off. Without an active scheduled test nothing happens. Nothing is sent to FF Agent, and
    further calls are still counted.
- **`ff_agent.simulate_alarm`** (Simulate alarm)
  - `config_entry_id` (required): the entry of the person the test is for. It works like the
    button: it triggers in Home Assistant only, nothing goes to FF Agent. Details under
    [Testing automations](#testing-automations).
  - `kind` (optional): `mission` (Mission, default) turns on "Mission active" and fires the event
    "Alarm". `scheduled_test` (Scheduled test) turns on "Scheduled test active" for 5 minutes and
    fires the event "Scheduled test". Without a time set up this event
    is disabled: then you get an error and nothing changes.

The reply refers to the **current mission** in FF Agent. Accept and decline only work if the
person was alerted for this mission (as in the FF Agent app). If it fails, the buttons and
actions report an error ("FF Agent could not be reached …" or "FF Agent answered with HTTP
status …"). The wait for FF Agent is 10 seconds. The same reply within 10 seconds after a
success is skipped without a second call. An acceptance with another mode of transport is not the
same reply and is sent. If a different reply has failed or a new alarm has arrived since that
success, the reply is sent again as well.

**No open mission:** If FF Agent answers "kein passender Einsatz aktiv" (no matching mission
active), the buttons and actions report an error ("No matching mission is open in FF Agent right
now …"), and "Last reply via Home Assistant" shows `No open mission`. This does not count as an acceptance or
rejection, and a new try is sent right away.

**Any other 2xx answer from FF Agent only means "sent", not necessarily "recorded".** How FF Agent
answers an invalid UUID is unverified. Check important replies in FF Agent.

## Blueprints for automations

Blueprints are ready-made templates for automations. You import one with a button into Home
Assistant and then set what should happen through its fields. Each template exists as a file in
German and one in English, because Home Assistant cannot translate the texts of a blueprint.
The German buttons are in the German part above.

The blueprints are in the repository under `blueprints/automation/ff_agent/`. HACS does **not**
deliver them. They only arrive through the import button (or the import URL) in Home Assistant.

### Light on alarm

Turns on lights for every new alarm, with an adjustable brightness (default 100 %). It does not
turn them off again. File: `alarm_light_en.yaml`

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_light_en.yaml)

Fields: events, lights, brightness, also for "Simulate mission" (on), additional
conditions (for example only at night).

### Announcement on alarm

Speaks a text on speakers, through a text-to-speech entity (`tts.speak`). File:
`alarm_announcement_en.yaml`

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_announcement_en.yaml)

Fields: events, text-to-speech entity, speakers, text (default "Attention, alarm!"),
prefix for "Simulate mission" (default "Simulated alarm."), prefix for a scheduled test (default "Scheduled test."), also for "Simulate mission" (on),
additional conditions (for example not at night).

### Phone notification with accept and decline

Sends a notification with the buttons "Accept" and "Decline" to a phone with the Home Assistant
app and sends the answer to FF Agent. File: `alarm_notification_en.yaml`

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frauchstefan%2Fha-ff-agent%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fff_agent%2Falarm_notification_en.yaml)

Fields: events of the person, phone of the person, answer possible for (default 30
minutes), only with an unlocked phone (off). All message texts and the title prefixes are in the
collapsed section "Texts".

For the phone notification:

- **One automation per person and phone.** If one person has two phones, create two
  automations.
- **Every reply that was sent is confirmed. Without a confirmation it is unclear whether the
  reply arrived.** Check in FF Agent and answer there.
- The buttons only work within the answer time. After a new alarm, a restart of Home Assistant
  or a reload of the automations, older buttons have no effect. After the answer time the
  notification disappears.
- "Simulate mission" and "Simulate scheduled test" **never** send anything to FF Agent. A new alarm
  or a test replaces a notification that is still open; then answer in FF Agent.
- A scheduled test from FF Agent is different: its buttons really send to FF Agent, as with every
  alarm.
- The notification does **not** break through silent mode. On iOS it is marked as time
  sensitive and may show up in a Focus if you allow that.

For all three templates:

- One automation is enough for several people (for light and announcement). If two people are
  alerted shortly after each other, the announcement starts over.
- An alarm that arrives while Home Assistant is starting does not start any automation.
- **You choose when they run.** Select "Alarm" of each person. If the automation should also run for
  a scheduled test, select "Scheduled test" as well. **Without it, a real mission in the time window
  stays silent, too**, until the number x is exceeded. See the table under
  [What the blueprints do](#what-the-blueprints-do).
- **Switch "Also for "Simulate mission""** (light and announcement only, on by default): it only
  applies to the test in Home Assistant. A start with "Run actions" skips the conditions.
- **Own prefixes.** For "Simulate mission" and for a scheduled test, a prefix stands in front of
  the announcement text and in front of the notification title.
- The templates use the same filter as the examples below (see [Entities](#entities)).

**Updating:** The blueprints do not come through HACS. Open the blueprint in Home Assistant and
choose "Re-import blueprint".

## Example automations

Replace the entity IDs with your values. Best choose them in the automation
interface.

### 1. Turn on a light on alarm

The trigger `ff_agent.alarm_received` works from version 1.1.0 on. A
[`state` trigger](#example-with-a-state-trigger) works, too. This example runs for missions and
"Simulate mission", not for a scheduled test. **A real mission in the time window of a
regular test stays silent here, too, until the number x is exceeded**, without a number x for the
whole time window. If the light should turn on then as well, add `event.ff_agent_scheduled_test` (see
[What triggers what?](#what-triggers-what)).

```yaml
automation:
  - alias: "Alarm: Licht an"
    description: "Schaltet bei jedem neuen FF-Agent-Alarm das Licht ein."
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id: event.ff_agent_alarm  # event entity "Alarm" of the entry
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
        data:
          brightness_pct: 100
```

Alternative without this trigger: `trigger: state` on the binary sensor "Mission active" with
`to: "on"`. It only fires on a change from off to on, so not on a second alarm while the
first one is still active. In the time window of a scheduled test, "Mission active" turns on only
at call x+1 (see [Scheduled tests](#scheduled-tests)).
If "Mission active" was already on before the window, call x+1 changes nothing and the automation does not start. The trigger "Alarm received" is therefore recommended.

### 2. Notification with "Accept" and "Decline" (companion app)

Use the blueprint
[Phone notification with accept and decline](#phone-notification-with-accept-and-decline) for
this. It replaces a YAML example of its own: the buttons belong to their alarm, old
notifications send nothing, and a test from Home Assistant never reaches FF Agent.

For your own automations with `ff_agent.accept` and `ff_agent.reject`:

- Optional fields of `ff_agent.accept`: `transport` (`car`, `feet` or `bicycle`) as well as
  `latitude` and `longitude`, only both together.
- If "auch für Testalarme" (also for test alarms) is on in FF Agent, test alarms trigger
  automations as well.
- The location is only sent if it is given or a location source other than "No location" is
  set in the options. The rejection never sends a location.
- The text values in the YAML above (alias, description) are the German originals; translate
  them as you like.

## Example dashboard

A card to copy, built only from cards that come with Home Assistant (no custom cards): status, mode
of transport, accept and decline with a confirmation, counters, scheduled test and, separate from
these, the simulations.
The example works from version 1.1.0 on.

**How to add it:** open a dashboard, *Edit* (pencil), *Add card*, choose *Manual* at the bottom,
replace the content with the YAML and save.

**Adjust the entity IDs:** the example fits the entry name "FF Agent" and Home Assistant in English.

- If your entry has another name, replace every `ff_agent_` with your name in lower case with
  underscores ("Jane Doe" becomes `jane_doe_`).
- The rest of the ID follows the language that was set in Home Assistant at setup. For German, use
  the example in the [German part](#beispiel-dashboard).
- Older entries keep their old IDs, for example `binary_sensor.ff_agent_alarm_active`,
  `sensor.ff_agent_last_reply` or `sensor.ff_agent_last_reply_home_assistant`.
- Find your IDs under *Settings → Devices & services → FF Agent → device*.

**Without a scheduled test time** the scheduled-test entities are disabled. The card "Scheduled test"
and the button "Simulate scheduled test" then hide themselves through `visibility` and appear with the
first time. If you still see them, or "Entity not found", delete both parts. Without an alarm path set up, remove the row "Alarm path connected".

```yaml
type: vertical-stack
cards:
  - type: entities
    title: FF Agent
    show_header_toggle: false
    entities:
      - entity: binary_sensor.ff_agent_mission_active
        name: Mission active
      - entity: binary_sensor.ff_agent_alarm_path_connected
        name: Alarm path connected
      - entity: sensor.ff_agent_last_alarm
        name: Last alarm
      - entity: sensor.ff_agent_last_reply_via_home_assistant
        name: Last reply via Home Assistant
      - entity: select.ff_agent_mode_of_transport
        name: Mode of transport
  - type: horizontal-stack
    cards:
      - type: button
        entity: button.ff_agent_accept
        name: Accept
        icon: mdi:check-circle
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_accept
          confirmation:
            text: Really accept? This is sent to FF Agent.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_decline
        name: Decline
        icon: mdi:close-circle
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_decline
          confirmation:
            text: Really decline? This is sent to FF Agent.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_reset_alarm
        name: Reset alarm
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_reset_alarm
          confirmation:
            text: Reset the alarm in Home Assistant?
        hold_action:
          action: none
  - type: glance
    title: Alarms
    columns: 4
    entities:
      - entity: sensor.ff_agent_total_alarms
        name: Total
      - entity: sensor.ff_agent_alarms_this_year
        name: Year
      - entity: sensor.ff_agent_alarms_this_month
        name: Month
      - entity: sensor.ff_agent_alarms_today
        name: Today
  - type: glance
    title: Accepted missions
    columns: 4
    entities:
      - entity: sensor.ff_agent_total_accepted_missions
        name: Total
      - entity: sensor.ff_agent_accepted_missions_this_year
        name: Year
      - entity: sensor.ff_agent_accepted_missions_this_month
        name: Month
      - entity: sensor.ff_agent_accepted_missions_today
        name: Today
  - type: entities
    title: Scheduled test
    show_header_toggle: false
    entities:
      - entity: binary_sensor.ff_agent_scheduled_test_active
        name: Scheduled test active
      - entity: sensor.ff_agent_last_scheduled_test
        name: Last scheduled test
      - entity: button.ff_agent_reset_scheduled_test
        name: Reset scheduled test
    visibility:
      - condition: state
        entity: binary_sensor.ff_agent_scheduled_test_active
        state: ["on", "off"]
  - type: markdown
    content: >-
      **Simulations, in Home Assistant only.** Nothing is sent to FF Agent, but your automations
      really run.
  - type: horizontal-stack
    cards:
      - type: button
        entity: button.ff_agent_simulate_mission
        name: Simulate mission
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_simulate_mission
          confirmation:
            text: Start the simulation? Your automations really run.
        hold_action:
          action: none
      - type: button
        entity: button.ff_agent_simulate_scheduled_test
        name: Simulate scheduled test
        show_state: false
        tap_action:
          action: perform-action
          perform_action: button.press
          target:
            entity_id: button.ff_agent_simulate_scheduled_test
          confirmation:
            text: Start the simulation? Your automations really run.
        hold_action:
          action: none
        visibility:
          - condition: state
            entity: binary_sensor.ff_agent_scheduled_test_active
            state: ["on", "off"]
```

The confirmation only applies to these dashboard buttons. The device page and automations send
without asking.

## Testing automations

With **Simulate mission** and **Simulate scheduled test** you trigger an alarm in Home Assistant
only, and FF Agent learns nothing about it. This lets you check your automations without waiting
for a real mission. The test alarms of FF Agent are separate from this: they arrive through the
real path and count in Home Assistant like every other call from FF Agent.

| Test | Turns on | Ends |
|---|---|---|
| **Simulate mission** | "Mission active" | after the reset time, or with "Reset alarm" |
| **Simulate scheduled test** | "Scheduled test active" | after 5 minutes, or with "Reset scheduled test" |

- **Trigger it:** the buttons "Simulate mission" or "Simulate scheduled test" (category diagnostic,
  on the device page) or the action `ff_agent.simulate_alarm` with the entry of the person. The
  field `kind` chooses mission (default) or scheduled test.
- **"Simulate scheduled test" needs a time.** Without one, the button and the event "Scheduled test"
  are disabled, and no automation would start. The action then reports "No time for a scheduled test is
  set up …"; nothing changes, and you can still accept and decline. After adding a time, wait 30
  seconds before you test. "Simulate mission" always works.
- **What happens:** "Simulate mission" fires the event "Alarm", "Simulate scheduled test" the event
  "Scheduled test", both with the attribute `simulated: true`. The reset time does not apply to
  "Simulate scheduled test". For a comparison with real alarms see
  [What triggers what?](#what-triggers-what)
- **Automations really run.** Gates, sirens and announcements start if they listen to the
  alarm. Leave out what you do not want during a test (see below).
- **Nothing goes to FF Agent.** Accepting and declining are blocked while a test runs. The button
  and the action then report "A test from Home Assistant is running, so nothing was sent to FF
  Agent …" and send nothing.
- **One test replaces the other.** Pressing the other test button ends the running test and starts
  its own. A second press on the same button starts the time again.
- **A call from FF Agent wins.** If an alarm from FF Agent comes in during a test, the test ends
  with its lock. The event then carries `simulated: false`.
- **A test during a real mission** is rejected: "A real alarm is active. You can start your own
  test once "Mission active" is off." A test during a scheduled test from FF Agent is rejected:
  "A scheduled test from FF Agent is running." Nothing changes.
- **Restart and reload** end all tests and lift their locks. The attribute `simulated` describes
  the last event, not "a test is running right now".

### Telling a real alarm apart from tests and scheduled tests

An automation that should only run for a real alarm chooses only the event "Alarm" in the trigger and
leaves out tests with `trigger.simulated` (from version 1.1.0 on). A real mission in the
time window of a scheduled test only starts it once the number x is exceeded:

```yaml
automation:
  - alias: "Alarm: light on (real alarm only)"
    mode: restart
    triggers:
      - trigger: ff_agent.alarm_received
        target:
          entity_id: event.ff_agent_alarm  # event entity "Alarm" of the entry
    conditions:
      - "{{ not trigger.simulated }}"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.flur
```

### Brief off and on again for a real alarm

If a real alarm wins over a test with "Simulate mission", "Mission active" turns off briefly and on
again right away. Automations with `to: "off"` on this sensor then start too, for example "Alarm over: light
off". Usually you do not want that. Therefore set `for:` on the off trigger (a few seconds). The
automation then only starts once "Mission active" stays off. With `from: "on"` a change via
"unavailable", for example on reload or restart, does not count as the end of an alarm either.

```yaml
automation:
  - alias: "Mission over: light off"
    triggers:
      - trigger: state
        entity_id: binary_sensor.ff_agent_einsatz_aktiv  # existing entries: binary_sensor.ff_agent_alarm_aktiv
        from: "on"
        to: "off"
        for:
          seconds: 10  # example value: a few seconds
    actions:
      - action: light.turn_off
        target:
          entity_id: light.flur
```

### Further notes

- **Running automation blocks.** In mode `single` an automation does not restart while its run
  from a test is still waiting. Then the real alarm is missing. Use `mode: restart`,
  as in the example above.
- **Accepting inside an automation stops.** If an automation calls `ff_agent.accept`, it ends
  there with the error message during a test. This is intended.
- **Old phone notification in your own automations.** If you build the notification yourself,
  without the blueprint, and someone taps "Accept" in the notification of a test
  after it has ended, a real reply goes to FF Agent. Delete the notification after the test.
- **Long reset time.** The reset time goes up to 1440 minutes (24 hours). If a real alarm does not
  reach Home Assistant, the lock then stays for a long time. "Reset alarm" lifts it.

## Privacy

**Secrets.** The webhook URL, the token, the mission reply URL and (with ntfy) the topic are
secrets.

- Anyone who knows the **webhook URL** can trigger "Mission active" without the token
  requirement and thereby start your automations.
- Anyone who knows the **mission reply URL** can accept or decline on your behalf.
- Remedy: *Reconfigure → Create a new secret address* (new URL and new token, switch the
  token requirement on), or generate a new mission reply URL in FF Agent and enter it under
  *Reconfigure*.
- Do not share screenshots of the options or of the final dialog.
- Anyone who knows the **address of the mission calendar** with its credentials can read your
  missions. Remedy: "Zugangsdaten neu generieren" (renew the credentials) in FF Agent.
- The mission calendar dialogs show a picture that your browser loads from GitHub. GitHub sees
  your IP address, but no data from the integration.

**What is stored.** The reply UUID, host, webhook ID, cloudhook URL, token and the
credentials of the mission calendar are only in the config entry. Of incoming calls only the **shape** is recorded (method, header names,
keys, types, lengths), never values. No secret appears in entity attributes, entity unique
IDs or the logs of the integration. The diagnostics are redacted.

A separate file under `.storage` also holds the counters, so that they survive a restart: the
number of alarms and of accepted missions in total and for the day, month and year, each with the
date on which the period started. For the daily counter that is the day of the last alarm or of the
last accepted mission. Times of individual alarms are only in it with a
[mission calendar](#mission-calendar): the alarms of the last 14 days, at least the latest one, each
with the state of the acceptance and the start time of the mission, and also the start of the latest
mission and the times of your last two acceptances through Home Assistant. Keyword, place and other contents of
the calendar are never stored. "Remove the calendar" deletes the credentials and these times. For each scheduled test time it also holds the start of the last time window with a call and
the number of calls, and in addition the chosen mode of transport.

**Home Assistant logs.**

> [!WARNING]
> Never share Home Assistant logs unchecked. The webhook ID can also
> appear in normal warnings and errors of Home Assistant, e.g. on a call to an old webhook
> address after "Create a new secret address". Debug logs of
> `homeassistant.components.webhook`, `.http`, `.websocket_api` and `homeassistant.core`
> additionally contain dialog contents and location data. That is inherent to Home Assistant
> itself.

**Privacy with ntfy.** Every alarm runs through the service ntfy.sh. Its operator sees when
an alarm comes in and keeps the message for up to 12 hours. No mission data is transmitted
as long as nothing is entered under "Inhalt" (content) and "Query-Parameter" in FF Agent.
The topic works like a password: anyone who knows it sees your alarm times and can trigger
false alarms. Keep it secret and do not share screenshots of the setup. The ntfy
integration stores the topic and message in the history of Home Assistant and thus also in
backups. If you do not want that, exclude its entity from the recorder:

```yaml
recorder:
  exclude:
    entities:
      - event.<your_ntfy_entity>  # event entity of your ntfy subscription, look up its ID under Settings > Entities
```

The FF Agent integration itself never names the topic or the entity in logs, entity
attributes or the diagnostics.

**Recorder.** The recorder stores alarm times, the time of your last acceptance (with a mission calendar), the number of alarms and of accepted missions (also in the long-term
statistics), replies and the choice of the mode of transport, whose history can reveal habits. These
are personal data as well.
If you do not want them in the database, exclude the entities. Example for
`configuration.yaml`:

```yaml
recorder:
  exclude:
    entity_globs:
      - "*<name_of_the_entry>*"  # with the default name "FF Agent": "*ff_agent*"
```

The glob has to match the name of your entry (see Setup, step 2), because the entity IDs
start with the name of the entry in lower case and with underscores. With the default name
"FF Agent" that is `*ff_agent*`; if your entry has another name, insert the matching name or
list the IDs individually under `entities:`. This is how you find them: *Settings → Devices
& services → FF Agent → device → entities*, or *Settings → Entities* with a search for the
name of the entry. There are 27 entities (three binary sensors, two events, one select, 15
sensors, six buttons; eight of them are disabled without a scheduled test time, one without a mission
calendar).

## Known limitations

- The webhook carries no content. A test alarm, a silent mission and a real alarm cannot
  be told apart in Home Assistant.
- Trigger filters and schedule are in FF Agent. What is deselected there, Home Assistant
  does not see.
- The token check through Nabu Casa only works once the header demonstrably arrives (see
  diagnostics).
- A restart, a reload, saving the options and a reconfigure reset "Mission active" and "Scheduled
  test active". Only "Last alarm", "Last scheduled test" and the counters of the times are
  restored. Saving the options or a time switches both states off; the counters stay. After a new
  time this happens once more about 30 seconds later.
- Scheduled tests: a real mission in the time window counts as a scheduled test up to the number
  x. This is a technical limit, because FF Agent provides no mission data. Automations only on
  "Alarm" or "Mission active" do not start then.
- The reply applies to the active mission. Accept and decline only work if the person was
  alerted for this mission. If no mission is open, the integration reports it; how FF Agent
  answers in other cases has not been verified yet (assumption A7).
- Otherwise success means "HTTP 2xx", not necessarily "recorded by FF Agent".
- Home Assistant asks for new credentials only for the mission calendar. The integration only notices an
  invalid reply UUID through an error on
  accepting, or not at all if FF Agent answers with 2xx even then (unverified, assumption
  A7).
- Some assumptions about the behaviour of FF Agent (such as retries on errors) have not
  been confirmed in a real test yet.

**Limits of ntfy:**

- An alarm during an interruption (internet down, restart of Home Assistant) is lost. ntfy
  does not deliver later.
- ntfy.sh is an additional point of failure.
- With very many simultaneous alarms a rate limit of ntfy.sh is possible (unverified).
- Two messages with the same timestamp count as one. The count can then be too low, and a real
  mission is only recognised one call later.
- No additional token: if you attach gates or doors to the alarm, use Route A with the
  token.
- Residual risk of a duplicate alarm: if FF Agent is reloaded in Home Assistant (options,
  reconfigure) while the ntfy connection is interrupted, an alarm from the last 60 seconds
  can count a second time as an alarm.
- Residual risk of loss: if a message arrives at the very moment FF Agent starts or reloads
  (before the integration listens to the ntfy entity), an alarm can be lost. The time
  window is very small.

## Mission calendar

Optional. With your personal calendar from FF Agent, Home Assistant shows when you last accepted a
mission, **no matter whether in the app or through Home Assistant**, and also counts acceptances in the app in
["Accepted missions"](#counting-acceptances-from-the-calendar). Without a calendar nothing changes.
The alarm itself never depends on the calendar.

With a real alarm, a mission accepted in the app was in the calendar after a few minutes. It can also take
hours. Until then the sensor still shows the acceptance before.

**Setting it up**

1. Open the FF Agent web UI, go to "Kalenderabonnements" > "Persönlicher Kalender" in your profile and
   turn on "Zugriff aktiviert" (access enabled).
2. **Turn on "nur meine Einsätze anzeigen (Teilnehmer)" (only my missions).** Otherwise missions of
   others count as yours.
3. **Leave "nur anstehende/aktive Einsätze anzeigen" (only upcoming/active missions) off.** Otherwise
   closed missions are missing in the calendar, and the sensor does not know them.
4. **Use "Integrierte Authentifizierung" (integrated authentication), not "Basis Authentifizierung"
   (basic authentication):** Click the copy icon next to the URL there (arrow in the picture).

   ![Settings "Persönlicher Kalender" in FF Agent (German): boxes ticked as described, an arrow points to the copy icon at "Integrierte Authentifizierung"](https://raw.githubusercontent.com/rauchstefan/ha-ff-agent/main/docs/assets/calendar-settings.png)

5. In Home Assistant open *Settings → Devices & services → FF Agent → Configure → Mission calendar* and
   paste the URL. The dialog then shows the number of missions and the date of the last one. Only save if
   you accepted all of them.

Saving reloads the integration. After the first setup this happens once more about 30 seconds later. The
same menu item lets you replace the address or remove the calendar.

**What "Last acceptance via app and Home Assistant" means**

The sensor shows a date with a time, **the later one of two**:

1. **The start of the latest mission in your calendar.** This is the time of the mission, not the moment
   you accepted in the app, which FF Agent does not provide. A mission counts even if Home Assistant never
   saw its alarm. So the value is right as soon as the calendar is set up.
2. **The time of your last acceptance through Home Assistant.** It shows up at once, even if the calendar
   does not contain the mission yet. Only what FF Agent took counts: no error, no "No open mission", no
   simulation and no acceptance during a scheduled test.

Example: you accepted in the app on 18 December, but not the alarm on 28 December. The sensor shows
18 December with the time of the mission.

| State | Meaning |
|---|---|
| Date and time | Your last known acceptance |
| Unknown | No acceptance is known, or the calendar probably contains missions of others |
| Unavailable | The last retrieval failed |

- If the retrieval failed or the calendar probably contains missions of others, the sensor still shows an
  acceptance through Home Assistant that is later than the last known mission in the calendar.
- FF Agent provides no status, only the calendar entry. If your brigade only records the participants after
  the mission, it shows up only then. Entries more than 5 minutes in the future do not count.
- **Declining:** If you decline the same alarm through Home Assistant afterwards (once "Mission active" has
  ended, up to 24 hours after the alarm), the acceptance no longer
  counts and the sensor goes back to the one before. If the mission stays in the calendar, the calendar
  decides. If you decline in the app, the mission leaves the calendar and the sensor goes back at
  the next retrieval. If you also accepted that mission through Home Assistant, that acceptance only stops
  counting once the mission was in the calendar and is then missing in two retrievals in a row.
- **Empty calendar:** If there was only one mission in the calendar, the value only disappears after two empty
  retrievals in a row. If several missions are gone at once, it stays until one shows up again: a setting in
  FF Agent was probably changed.
- The value survives a restart. The integration only remembers acceptances through Home Assistant while a
  calendar is set up.
- "Last reply via Home Assistant" on the other hand only shows what Home Assistant itself sent.

**When it is retrieved**

| Time after the alarm | Retrieval |
|---|---|
| after 2 to 2.5 minutes | once |
| up to 15 minutes | every 5 minutes |
| up to 4 hours | every 15 minutes |
| up to 24 hours | every hour |
| otherwise | every 6 hours |

There is one more retrieval 30 seconds after every reply that FF Agent took from Home Assistant. The action
`homeassistant.update_entity` retrieves the calendar right away, unless FF Agent asked for a pause or
refused the access.

**Alternative: Remote Calendar.** If you want to see your missions as a calendar in Home Assistant, add the
address to the core integration **Remote Calendar** as well (refreshes every 24 hours). The sensor above
does not need it.

> [!WARNING]
> **Recorder warning:** The calendar entity of Remote Calendar can contain the place and description of the
> mission, and that ends up in the recorder. Exclude it if needed, as shown above.

## Removal

1. *Settings → Devices & services → FF Agent → three-dot menu → Delete.* A Nabu Casa
   cloudhook is deleted with it. With ntfy, remove the topic in the ntfy integration if you
   no longer need it.
2. In FF Agent delete the personal webhook (*Automatisierung → Persönliche Webhooks*).
3. If needed, regenerate the mission reply URL in FF Agent so that the old one becomes
   invalid.
4. HACS: remove the integration in HACS and restart Home Assistant.

## Troubleshooting

**Download diagnostics:** *Settings → Devices & services → FF Agent → three-dot menu →
Download diagnostics.* They contain no secrets and show, among other things, `url_kind`,
`calls_total`, `rejected_total`, `alarm_path` (state of the alarm path), the shape of the last call and the result of the last reply
(without the address).

**Dialogs without text or with old text:** The cause is usually the browser cache. A restart
of Home Assistant alone is not enough: hard-reload the page (Ctrl+F5, on a Mac
Cmd+Shift+R). In the companion app, restart the app or clear the frontend cache in the app
settings.

**HACS shows a string such as `7192103` instead of a version number:** The installation comes
from the branch `main` (from the time when there were only pre-releases). Solution: in HACS,
open "FF Agent", choose the menu (⋮) → *Redownload*, select version v0.4.0 (or newer) and
restart Home Assistant.

**"The alarm does not arrive"**

- Sensor ["Alarm path connected"](#alarm-path-connected): if it is "Disconnected", the attribute
  `reason` names the reason. "Connected" does not rule out an error in FF Agent.
- Kind of address (`url_kind`): FF Agent cannot reach `internal` or `path_only`. Set up Home
  Assistant Cloud or your own address and save *Reconfigure*, or switch to ntfy there.
- In FF Agent: check that the webhook is "Aktiv" (active), the URL has `https://`, the
  method is GET or POST, the trigger filters (test alarms, info alarms, silent missions)
  and the schedule.
- `calls_total` in the diagnostics: if it does not count up, no call was accepted. Rejected
  calls only count in `rejected_total`. If neither `calls_total` nor `rejected_total`
  rises, the call does not reach Home Assistant.
- `rejected_total` and the repair notice: if the token requirement is on and the header is
  missing or wrong, the alarm is rejected. Check the header in FF Agent or switch the
  requirement off, especially with Nabu Casa.
- Multiple alarms within 30 seconds count as one (`deduplicated_total`).

**The alarm through ntfy does not arrive**

- Repair notice "FF Agent: ntfy subscription for the alarm is missing": the ntfy entity is
  deleted or disabled. Subscribe to the same topic in the ntfy integration again; the
  setup finds the new subscription through the topic itself, reloads, and the notice
  disappears. If the notice stays (for example with another topic): choose the new entity
  under *Reconfigure*.
- The ntfy entity is "unavailable": the ntfy integration has no connection. The ntfy
  integration itself shows this.
- Diagnostics, block `ntfy`: `entity_found`, `entity_available`, `events_total` and
  `accepted_total`. `ignored_stale_total` counts old values that were restored after an
  interruption. `last_event` only shows the shape of the last message (`message_length`
  should be 9, "triggered"); a longer text means FF Agent sends content along.
- In FF Agent: method GET and the address from the dialog, topic exactly the same.
- Switch the way through *Reconfigure*; afterwards delete the old webhook in FF Agent.

**An automation fires after a reload or restart:** The filters `not_from`/`not_to` are
missing (see [Entities](#entities)). This only concerns `state` triggers; the "Alarm received"
trigger does not need these filters.

**An automation does not start in the time window of a scheduled test:** It only listens to "Alarm" or
"Mission active". Choose the event "Scheduled test" as well (see
[What triggers what?](#what-triggers-what)).

**An automation with "Alarm received" is unavailable:** Probably a version before 1.1.0 is installed,
which does not know the trigger.

**"Mission active" turned off unexpectedly:** A restart, reload, saving the options or a
reconfigure resets the state. The button or action "Reset alarm" also turns it off if
someone triggered it (for example an automation).

**"A test from Home Assistant is running, so nothing was sent to FF Agent.":** This is intended while the test runs. End it with "Reset alarm" (for "Simulate mission") or "Reset scheduled test" (for "Simulate scheduled test"), then you can accept or decline again.

**"A real alarm is active.":** A test is only possible once "Mission active" is off.

**"No time for a scheduled test is set up …":** "Simulate scheduled test" needs a time, otherwise no automation would start. Add one under *Configure → Regular tests*, wait 30 seconds and test then. Or enable the event "Scheduled test" by hand and also wait about 30 seconds until Home Assistant has loaded it.

**"A scheduled test from FF Agent is running.":** You can start your own test after the end of the time window.

**A real mission counts as a scheduled test:** This is the technical limit described under [Scheduled tests](#scheduled-tests). Enter a number x if the switch is still off, and do not set it higher than the number of calls one test causes for you. With every extra call a real mission is recognised later.

**A scheduled test counts as a real mission:** Either the number x is too low: compare it with the sensor "Calls during the last test" and raise it. Or the call came outside the time window: check its start and length.

**"Last acceptance via app and Home Assistant" does not show a mission:** Check in FF Agent whether the
mission is in your calendar and whether the two switches are set as described under
[Mission calendar](#mission-calendar). In the diagnostics the block `calendar` shows the number of
missions, the last error and for each alarm whether its mission was found.

**Repair notice "Missions of others in the mission calendar":** Several older missions have been added to
the calendar. Turn on "nur meine Einsätze anzeigen (Teilnehmer)" again in FF Agent. If these really are
your missions, set up the calendar once more and confirm them. This can happen if "nur anstehende/aktive
Einsätze anzeigen" was on for a short time and your older missions come back afterwards.

**Home Assistant asks for new credentials for the mission calendar:** FF Agent refused the access. Copy the
URL of the "Integrierte Authentifizierung" again and paste it. Alarms and replies keep working.

**Accepting reports an error:** Check the internet connection and whether a reply is
possible in FF Agent for the current mission (the person must have been alerted for it).
Also check whether the mission reply URL is still valid (*Reconfigure*).

**"This is not a valid mission reply URL":** The URL must contain `/app2/missionreplies/`
and end with `/accept` or `/reject`, or be a bare UUID.

**Report a bug:** Open an issue in the repository. Attach only the diagnostics, **no logs**
(see [Privacy](#privacy)).

## Issues and questions

- **Found a bug?** Open an [issue][issues-url]. Describe what you did, what you expected
  and what happened, and attach the diagnostics (see [Troubleshooting](#troubleshooting)).
- **Questions, ideas, experiences?** Use the [discussions][discussions-url].
- **Debug log:** *Settings → Devices & services → FF Agent → Enable debug logging*. Reproduce
  the problem, then stop the logging; Home Assistant offers the log as a download.

> [!WARNING]
> Before you post logs, screenshots or configuration, **redact** tokens, webhook URLs,
> ntfy topics, names, addresses and real mission data. Anyone who sees a webhook URL or
> topic can trigger false alarms (see [Privacy](#privacy)).

## Contributing

Contributions are welcome:

- translations (files under `custom_components/ff_agent/translations/`)
- feedback from tests with a real FF Agent, especially accepting and declining
- pull requests

## Support the project

If the integration is useful to you, a star on GitHub is appreciated. If you want to
support the project further, you can buy me a coffee. Both are entirely optional.

[![Buy me a coffee][bmc-badge]][bmc-url]

## Further resources

- [Home Assistant](https://www.home-assistant.io/)
- [HACS documentation on custom repositories](https://hacs.xyz/docs/faq/custom_repositories/)
- [CHANGELOG.md](CHANGELOG.md)
- [Discussions][discussions-url]

---

# Entwicklung und Lizenz / Development and license

**Deutsch:** Das Projekt wird mit Claude Code nach einem Rollenmodell entwickelt
(Projektleiter, Architekt, Researcher, Entwickler, Tester, Reviewer, Doku).

**English:** The project is developed with Claude Code using a role model (project lead,
architect, researcher, developer, tester, reviewer, documentation).

Copyright (c) 2026 Stefan Rauch

**Deutsch:** Die Integration steht unter der GNU Affero General Public License, Version 3 oder
später (AGPL-3.0-or-later), siehe [LICENSE](LICENSE). Ausnahme: Die Blueprints unter
`blueprints/` stehen unter der MIT-Lizenz, siehe [blueprints/LICENSE](blueprints/LICENSE).
Versionen bis einschließlich 1.2.1 bleiben unter der MIT-Lizenz.

**English:** The integration is licensed under the GNU Affero General Public License, version 3
or later (AGPL-3.0-or-later), see [LICENSE](LICENSE). Exception: the blueprints in `blueprints/`
are under the MIT License, see [blueprints/LICENSE](blueprints/LICENSE). Versions up to and
including 1.2.1 remain under the MIT License.

[releases-shield]: https://img.shields.io/github/v/release/rauchstefan/ha-ff-agent?style=for-the-badge
[releases-url]: https://github.com/rauchstefan/ha-ff-agent/releases
[installs-shield]: https://img.shields.io/badge/dynamic/json?label=Installs&query=%24.ff_agent.total&url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&style=for-the-badge
[installs-url]: https://analytics.home-assistant.io/custom_integrations.json
[contributors-shield]: https://img.shields.io/github/contributors/rauchstefan/ha-ff-agent?style=for-the-badge
[contributors-url]: https://github.com/rauchstefan/ha-ff-agent/graphs/contributors
[issues-shield]: https://img.shields.io/github/issues/rauchstefan/ha-ff-agent?style=for-the-badge
[issues-url]: https://github.com/rauchstefan/ha-ff-agent/issues
[discussions-shield]: https://img.shields.io/github/discussions/rauchstefan/ha-ff-agent?style=for-the-badge
[discussions-url]: https://github.com/rauchstefan/ha-ff-agent/discussions
[hacs-shield]: https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge
[hacs-url]: https://hacs.xyz/
[ci-shield]: https://img.shields.io/github/actions/workflow/status/rauchstefan/ha-ff-agent/tests.yml?branch=main&label=Tests&style=for-the-badge
[ci-url]: https://github.com/rauchstefan/ha-ff-agent/actions/workflows/tests.yml
[license-shield]: https://img.shields.io/github/license/rauchstefan/ha-ff-agent?style=for-the-badge
[license-url]: LICENSE
[python-shield]: https://img.shields.io/badge/Made%20with-Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[my-hacs-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[my-hacs-url]: https://my.home-assistant.io/redirect/hacs_repository/?owner=rauchstefan&repository=ha-ff-agent&category=integration
[bmc-badge]: https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png
[bmc-url]: https://buymeacoffee.com/rauchstefan
