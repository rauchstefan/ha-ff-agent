# Sichtbarkeit des Projekts bei Google und in der AI Overview

Stand aller Abrufe: 2026-12-26.

## 1. Fragestellung

Wie findet Google (klassische Suche und AI Overview) bei „ff agent home assistant“,
„ha-ff-agent“ und „FF Agent Home Assistant Integration“ das Repo
`rauchstefan/ha-ff-agent` und nennt es als Hauptquelle, statt
`stefanbauer/ha-ff-agent`?

Grenze der Untersuchung: Das genutzte Suchwerkzeug ist **nicht Google** (US-Suchindex).
Rankings und AI Overview bei Google aus Deutschland sind damit nicht gemessen.

## 2. Kurzfazit

- Die Ausgangslage ist gut: Unser Repo wird gefunden und steht bei „ff agent home
  assistant“ im Testwerkzeug auf Platz 1, bei „ha-ff-agent“ auf Platz 2.
- Wir sind in der HACS-Standardliste, das andere Repo nicht (dessen README sagt das selbst).
- Kein Repo ist ein Fork. Die Aussage „Fork“ in der AI Overview ist falsch.
- Beiden fehlen externe Verweise (0 Sterne, keine gefundenen Forenbeiträge zum Repo). Der
  Autor des anderen Projekts hat aber sichtbare Umfeldseiten (Gladys-Doku, Homey-App).
- Größte Hebel: ehrliche Beiträge in Home-Assistant-Foren mit Link, klarere Texte im Repo,
  optional eine eigene Seite (GitHub Pages) mit Search Console.
- Die Formulierung der AI Overview lässt sich nicht steuern, eine Garantie gibt es nicht.

## 3. Befunde

### 3.1 Suchergebnisse (belegt, Testwerkzeug, nicht Google)

| Suchbegriff | unser Repo | anderes Repo |
|---|---|---|
| ff agent home assistant | Platz 1 | Platz 2 |
| ha-ff-agent github | Platz 2 | Platz 1 |
| "ff-agent" "Home Assistant" Feuerwehr … | Platz 1 | Platz 2 |
| ff agent smart home / simon42 forum … | Platz 3 | Platz 1 |
| community.home-assistant.io FF Agent … | Platz 1 | Platz 2 |
| FF Agent Home Assistant Integration HACS | nicht dabei | nicht dabei |
| FF Agent Alarm Home Assistant einbinden … (deutsch) | nicht dabei | nicht dabei (nur Homey-App desselben Autors) |

- Kein Forenbeitrag zu unserer Integration gefunden (Home-Assistant-Community, simon42,
  Reddit nicht sichtbar). Das heißt nicht sicher, dass es keinen gibt.
- Ein Beitrag von 2024 zum Thema „FF-Agent-Meldungen in Home Assistant per Webhook“ ohne
  sichtbare Antworten rankt mit:
  <https://community.homesmarthome.eu/t/feuerwehr-meldungen-von-ff-agent-und-apager-in-home-assistant-via-webhook/198>
- Ein Suchergebnis zeigte unseren HACS-PR noch als offen. Das ist veraltet (siehe 3.2).

### 3.2 HACS (belegt)

- `rauchstefan/ha-ff-agent` steht in
  <https://raw.githubusercontent.com/hacs/default/master/integration> und in
  <https://data-v2.hacs.xyz/integration/repositories.json>.
- PR <https://github.com/hacs/default/pull/12188>: gemerged **2026-10-24 14:56 UTC** (laut
  GitHub-API; der Auftrag nannte den 25.10.).
- `stefanbauer`: kein PR in `hacs/default` gefunden (API-Suche, 0 Treffer). Das README sagt
  ausdrücklich „not listed in the default HACS catalog“.
- Eigene, von Google gefundene HACS-Spiegelseiten zu unserem Repo: keine gefunden.

### 3.3 Vergleich der Repos (belegt)

| | rauchstefan | stefanbauer |
|---|---|---|
| Angelegt (öffentlich) | 2026-10-17 16:54 UTC | 2026-10-21 10:05 UTC |
| Fork | nein | nein |
| Sterne / Forks | 0 / 0 | 0 / 0 |
| Releases | v0.1.0 (10-17) bis v1.0.0 (10-18) | 0.1.1 bis 0.2.2 (alle 10-22) |
| Letzter Push | 2026-12-26 | 2026-10-22 |
| About | „Home Assistant custom integration (HACS) for FF Agent: alarm trigger via personal webhook, accept/decline … Unofficial community project.“ | „FF Agent for Home Assistant: multi-organization alarm webhooks, alarm state and personal reply actions“ |
| Topics | feuerwehr, ff-agent, hacs, hacs-integration, home-assistant, homeassistant-custom-component | custom-integration, ff-agent, hacs, home-assistant |
| Website im About | keine | keine |
| README-Anfang | zweisprachig, Badges, Hinweis „inoffiziell“ | englisch, Mehrfach-Organisationen, eigene Dashboard-Karte, „Work in progress“ |
| HACS-Standard | ja | nein |

- Auf <https://github.com/topics/ff-agent> steht das andere Repo vor unserem.
- Weitere Projekte des anderen Autors: `gladys-ff-agent` (angelegt 2026-10-16), mit Seite auf
  <https://gladysassistant.com/docs/integrations/external/ff-agent/>, und eine Homey-App
  (<https://homey.app/de-de/app/com.stefanbauer.ff-agent/FF-Agent/>). Beide Seiten verlinken
  nach Werkzeugauskunft nicht auf sein Home-Assistant-Repo.
- Zur Entstehung der Idee: Die Anlagedaten allein belegen weder eine Übernahme noch
  Unabhängigkeit. Das war nicht Gegenstand dieses Auftrags.

### 3.4 Was Google dazu sagt (belegt)

- AI Overview nutzt die normalen Ranking-Systeme; Seiten müssen indexiert und
  snippet-fähig sein. Kein `llms.txt`, kein Spezial-Markup nötig.
  <https://developers.google.com/search/docs/appearance/ai-features>,
  <https://developers.google.com/search/docs/fundamentals/ai-optimization-guide>
- Gefordert werden eigene, hilfreiche, aktuelle Inhalte. Künstlich erzeugte Erwähnungen
  wirken nicht und fallen unter die Spam-Systeme (zweite Quelle oben).
- Indexierung beantragen kann nur, wer Inhaber der Search-Console-Property ist; das dauert
  Tage bis Wochen, ohne Garantie.
  <https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl>
- Eigene Seiten lassen sich per HTML-Datei oder Meta-Tag bestätigen (URL-Präfix-Property):
  <https://support.google.com/webmasters/answer/9008080>
- Projektseiten von GitHub Pages liegen unter `<owner>.github.io/<repo>`:
  <https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages>
- AI Overviews kann man per Daumen runter und „Problem melden“ bewerten:
  <https://support.google.com/websearch/answer/14901683>
- Social-Preview-Bild: empfohlen 1280×640, unter 1 MB:
  <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview>

### 3.5 Abgeleitet (Einschätzung, nicht belegt)

- „Primary“ entsteht vermutlich aus der Autor-Häufung (Gladys, Homey, Home Assistant) und
  dem Funktionsversprechen „multi-organization“. Die Begründung von Google ist nicht
  einsehbar.
- Für `github.com`-Seiten haben wir keine Search Console. Kontrolle haben wir nur über
  eine eigene Seite.
- Links aus Foren, Reddit und GitHub tragen meist `nofollow` oder `ugc`. Sie helfen
  trotzdem: Nutzer finden das Projekt, klicken, vergeben Sterne, und die AI Overview
  bekommt unabhängige Texte, die unser Repo beschreiben.
- Das Social-Preview-Bild verbessert Klicks auf geteilte Links, kein direktes Ranking.

## 4. Maßnahmen nach Wirkung und Aufwand

| Nr. | Maßnahme | Wirkung | Aufwand | Braucht Nutzer |
|---|---|---|---|---|
| 1 | Beitrag in der Home-Assistant-Community (englisch, Bereich für eigene Projekte) | hoch | klein | ja, postet selbst |
| 2 | Beitrag im simon42-Forum (deutsch) | hoch | klein | ja |
| 3 | About, Topics, README-Einleitung schärfen (Abschnitt 6) | mittel | klein | Zustimmung (Repo-Einstellung) |
| 4 | GitHub Pages mit kurzer DE/EN-Anleitung, Search Console, Link im About | mittel bis hoch | mittel | ja (Einstellung, Google-Konto) |
| 5 | Eine Antwort im HomeSmartHome-Thread von 2024, Autorschaft offenlegen | mittel | klein | ja |
| 6 | Kameraden und Nutzer um Test, Rückmeldung, Stern bitten (keine Gegengeschäfte) | mittel | klein | ja |
| 7 | AI Overview bewerten: „Fork“ ist sachlich falsch | unsicher | sehr klein | ja |
| 8 | Reddit r/homeassistant oder r/Feuerwehr, Regeln zur Eigenwerbung vorher lesen | mittel | klein | ja |
| 9 | Social-Preview-Bild | klein | klein | ja |
| 10 | Releases mit aussagekräftigen Notes, nur bei echten Änderungen | klein | laufend | Freigabe je Release |

Awesome-Listen: Ob `frenck/awesome-home-assistant` einzelne Nischen-Integrationen annimmt,
ist offen (Beitragsregeln nicht abrufbar, 404). Keine hohe Erwartung.

Nicht empfohlen: gekaufte Links oder Sterne, Zweitkonten, gleiche Texte in vielen Foren,
Seiten voller Suchbegriffe, Umbenennen des Repos (HACS-Eintrag und vorhandene Links hängen
daran), Abwertung des anderen Projekts.

**Nicht beeinflussbar:** Wortlaut und Quellenwahl der AI Overview, Rangfolge, Zeitpunkt der
Indexierung, Titel und Snippet von GitHub-Seiten über About und README hinaus, was der
andere Autor veröffentlicht.

## 5. Offene Punkte / nur durch den Nutzer klärbar

- Genaue Google-Ergebnisse aus Deutschland: im privaten Fenster die drei Suchbegriffe
  prüfen und als Ausgangswert notieren.
- Gibt es schon eigene Beiträge oder Erwähnungen (Foren, Wehr, Verband)?
- Will der Nutzer öffentlich posten und eine eigene Seite pflegen?
- Zusage und Absage sind laut README noch nicht gegen ein echtes FF Agent getestet. Vor den
  Forenbeiträgen testen oder offen so benennen.

## 6. Textvorschläge

Kein Hersteller- oder Firmenname, kein Link zur FF-Agent-Website.

### About (ersetzt den bisherigen Text)

> FF Agent for Home Assistant (HACS default): fire brigade alarms trigger automations,
> accept/decline from HA. Unofficial community project. Feuerwehr-Alarm in Home Assistant.

### Topics (bestehende behalten, ergänzen)

`homeassistant`, `custom-integration`, `home-assistant-integration`, `fire-department`,
`firefighter`, `alarm`, `alarmierung`, `webhook`, `ntfy`

### README-Einleitung (direkt unter der Überschrift, vor den Badges)

Deutsch:

> **FF Agent in Home Assistant: Feuerwehr-Alarm als Auslöser, Zusage und Absage per
> Knopfdruck.** Diese Integration ist im HACS-Standard-Store gelistet (Suche nach
> „FF Agent“). Der Alarm kommt über Home Assistant Cloud, eine eigene Adresse oder
> kostenlos über ntfy. Inoffizielles Community-Projekt.

English:

> **FF Agent in Home Assistant: use fire brigade alarms as automation triggers, accept or
> decline with one tap.** Listed in the HACS default store (search for "FF Agent"). Alarms
> arrive through Home Assistant Cloud, your own address, or free through ntfy. Unofficial
> community project.

### Forenbeitrag, Gliederung

Deutsch. Titel: „FF Agent in Home Assistant: Feuerwehr-Alarm schaltet Licht und mehr
(HACS-Integration)“

1. Wer ich bin und warum ich das gebaut habe (eigenes Erlebnis, Autorschaft offen).
2. Was es kann: Alarm-Event, „Alarm aktiv“, Zusage/Absage.
3. Was es nicht kann: keine Einsatzdetails, kein Ersatz für Meldeempfänger/App, Stand der
   Tests.
4. Installation: HACS öffnen, „FF Agent“ suchen, drei Schritte.
5. Eine Beispiel-Automation mit Screenshot (ohne Webhook-URL, Thema oder Einsatzdaten).
6. Bitte um Rückmeldung, vor allem zu Zusage/Absage.
7. Link zum Repo. Hinweis „inoffizielles Community-Projekt“.

English. Title: "FF Agent for Home Assistant: fire brigade alarms as automation triggers
(HACS integration)"

1. Who I am and why I built it (disclose authorship).
2. What it does: alarm event, "Alarm active", accept/decline.
3. What it does not do: no incident details, no replacement for pager/app, test status.
4. Install: open HACS, search "FF Agent", three steps.
5. One example automation with a screenshot (no webhook URL, topic or incident data).
6. Feedback wanted, especially on accept/decline.
7. Link to the repository. "Unofficial community project".

Die beiden Beiträge eigenständig formulieren, nicht maschinell spiegeln.

### GitHub Pages, Mindestinhalt

Titel „FF Agent für Home Assistant | ha-ff-agent“, ein Absatz Nutzen, Installation über die
HACS-Suche, eine Beispiel-Automation, FAQ („Ist das offiziell?“, „Brauche ich Home
Assistant Cloud?“, „Ist das ein Fork?“ mit „Nein, eigenständiges Projekt“), Link zum Repo.
Keine vollständige Kopie der README.

## 7. Empfehlung

1. Sofort: Nr. 3 (Texte) und Nr. 7 (Feedback zur AI Overview).
2. Danach: Nr. 1, 2 und 5 mit eigenen, ehrlichen Texten.
3. Optional: Nr. 4, wenn der Nutzer eine Seite pflegen will.
4. Nach etwa vier bis sechs Wochen die drei Suchbegriffe erneut bei Google prüfen.
