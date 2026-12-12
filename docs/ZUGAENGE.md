# Wer arbeitet mit welchem Zugang?

[Anfragenbudget ausprobieren](https://godmodeai2025.github.io/SW_Factory/#zugang) · [Einrichtung](README.md) · [Modell wechseln](TRANSFER.md) · [Entscheidung zum Modellzugang](../01-ADRs/ADR-0005-modellzugang.md)

Du steuerst die Factory vor Ort. Wo das Modell rechnet und wer bezahlt, hängt vom freigegebenen Zugang ab. Ein lokaler Leitstand kann also auch Anfragen an ein Cloud-Modell schicken.

| Dein Ziel | Weg | Was dafür gebraucht wird |
|---|---|---|
| Ein Projekt mit mehreren Rollen bearbeiten | Rollenmatrix mit Cloud-APIs | Ein passender API-Schlüssel und freigegebene Modell-IDs |
| Ein Projekt vollständig mit einem lokalen Modell bearbeiten | Modus `lokal` | OpenCode und ein lokal rechnender, kompatibler Modellserver |
| Eine Frage selbst in Claude Code oder Codex beurteilen | Persönliche Rückfrage | Du prüfst die Vorlage, teilst sie selbst und gibst deine Entscheidung zurück |

**Die Factory meldet niemanden bei einem persönlichen Konto an.** Sie liest keine Claude-Code-Anmeldung aus und richtet kein gemeinsames Abo ein. Weder die aktuelle Berechtigung noch ein Restguthaben lässt sich aus einem API-Schlüssel, einem Ratenlimit oder einer Tokenzahl ablesen.

## Erst die Freigabe lesen

Für die folgenden Beispiele heißt das bereits registrierte Projekt `Rechnung`. Die Variable `ID` bezeichnet einen Auftrag aus `./hf liste`. Vorschauen lösen keinen Modellaufruf aus.

```sh
./hf meta --startinfo
./hf orchestrator Rechnung --startinfo
./hf brief "$ID" --rolle entwickler
./hf vorschlaege
```

Der Leitstand zeigt CLI, Modell, Denkstufe, Zugangsart, Budgetname und die im laufenden UTC-Monat noch zulässigen Anfragen. Bei der Freigabe eines Vorschlags prüft er die Zuordnung erneut. Ein geändertes Profil oder Budget macht einen früheren Freigabecode ungültig. Ein direkter Start mit `--bestaetigt` ist bereits deine Freigabe.

## Zwei Projekte, getrennte Abrechnung

Richte zuerst die [Modell-IDs](README.md#rollen-modelle-und-skills) ein. Hinterlege die benötigten Schlüssel außerhalb der Repositories im geschützten Startprofil für Herdr. Der Leitstand und neue Herdr-Terminals müssen dieselben Variablen sehen. Die Rollen selbst bekommen nur ihre private Modellverbindung.

| Geltung | Profil | Anthropic | OpenAI |
|---|---|---|---|
| Meta, sofern unverändert | STANDARD | `HF_ANTHROPIC_API_KEY` | `HF_OPENAI_API_KEY` |
| Rechnung | STUDIO | `HF_STUDIO_ANTHROPIC_API_KEY` | `HF_STUDIO_OPENAI_API_KEY` |
| Archiv | LABOR | `HF_LABOR_ANTHROPIC_API_KEY` | `HF_LABOR_OPENAI_API_KEY` |

```sh
./hf zugang --projekt Rechnung --profil STUDIO --budgetname Studio \
  --anfragen 120 --rolle entwickler=24 --rolle tester=12 --ausgabe 4096 --bestaetigt
./hf zugang --projekt Archiv --profil LABOR --budgetname Archiv --anfragen 80 --bestaetigt
./hf zugang --meta --anfragen 60 --bestaetigt
./hf zugang --projekt Rechnung
./hf doctor --projekt Rechnung
```

Der Profilname bestimmt die **Variablennamen**. Fehlt der gewählte Schlüssel, stoppt der Start. Es gibt keinen Rückgriff auf das Standardprofil.

Der **Budgetname** hilft dir, den Überblick zu behalten. Ohne Angabe zeigt die Factory den Projektnamen oder „Meta“. Der Name gilt nur vor Ort. Für die Abrechnung zählt das API-Konto, zu dem der Schlüssel gehört. Zwei Budgetnamen für dasselbe Konto trennen die Rechnungen nicht. Git-Autor, Repository und GitHub-Login sind von dieser Wahl unabhängig.

Ohne eigene Konfiguration verwenden die Rollen `STANDARD`. Die lokalen Anfrage- und Ausgabegrenzen sind zunächst offen. Die Meta hat einen eigenen Zähler. Die Projektleitung zählt zum jeweiligen Projekt. Eine Cloud-Meta erhält Zusammenfassungen der für sie sichtbaren Projekte. Wähle eine lokale Meta, wenn diese Informationen auf deinem Rechner bleiben sollen.

## So wirkt ein Budget

Im Beispiel sind 111 von 120 Projektanfragen verbraucht. Auf die Entwicklung entfallen 21 von 24. Für sie bleiben drei weitere Anfragen. Danach können andere Rollen zusammen noch sechs Anfragen stellen, soweit ihre eigenen Grenzen das zulassen.

- Die Factory reserviert jeden zulässigen API-Versuch direkt vor dem Versand unter einer gemeinsamen Dateisperre. Auch Wiederholungen, Fehler beim Anbieter und abgebrochene Verbindungen zählen. Eine einzige Aufgabe kann mehrere Anfragen erzeugen. Ungültige Anfragen, die bereits die lokale Eingangsprüfung stoppt, zählen nicht.
- `--ausgabe` beschränkt die Ausgabetokens **je Anfrage**. Eine kleinere Anforderung der CLI bleibt erhalten. Eingabetokens, Cache, Preisstaffeln und Zusatzkosten sind damit nicht begrenzt. Aus den Anfragen lässt sich kein verlässlicher Geldbetrag errechnen.
- Bei der Warnschwelle aus [betrieb.json](../betrieb.json) sichert der laufende Leitstand den technischen Stand. Wenn noch Anfragen verfügbar sind, kann er den Arbeiter um eine fachliche Übergabe bitten. Bei null blockiert die Vermittlung auch ohne laufenden Leitstand.
- Meldet der Anbieter ein erkanntes Ausgaben- oder Abrechnungsproblem, sperrt die Vermittlung weitere Anfragen dieser Sitzung. Ein gewöhnliches Ratenlimit bleibt eine eigene Warnung. Bereits übermittelte Anfragen können noch Kosten verursachen. Die [Anthropic Messages API](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap) kennzeichnet das erreichte Monatslimit des Tarifs mit `enforced_spend_limit_reached`. Der HTTP-Status 429 allein genügt dafür nicht.
- Die Zähler gelten für eine Installation auf diesem Rechner. Sie wechseln zum ersten Tag des Monats um 00:00 UTC. Sie laufen über Neustarts und Profilwechsel hinweg. Die Abrechnungsperiode eines Abos kann davon abweichen.

```sh
./hf zugang --projekt Rechnung --anfragen 0 --bestaetigt
./hf zugang --projekt Rechnung --anfragen 150 --rolle tester=offen --bestaetigt
./hf statistik --projekt Rechnung --verlauf
```

Der erste Befehl sperrt weitere API-Aufrufe. Der zweite setzt das Monatslimit auf 150 und entfernt die zusätzliche Testgrenze. Andere Regeln bleiben erhalten. Änderungen an Zugangsregeln sperren den bisherigen Sitzungsweg. Beende die betroffene Sitzung geordnet und gib den neuen Weg bewusst frei. `--anfragen offen` und `--ausgabe offen` heben die jeweiligen Grenzen auf.

## Lokal arbeiten

Stelle einen vertrauenswürdigen Dienst mit `/v1/chat/completions` an `127.0.0.1` bereit. Setze `HF_LOKAL_PORT` im Herdr-Startprofil und wähle die tatsächlich angebotene Modell-ID. Ein Server auf dem eigenen Rechner kann Anfragen selbst weiterleiten. Prüfe den Server, bevor du ihm vertraulichen Code gibst.

```sh
./hf ersatz --lokal "local/$LOKALE_MODELL_ID"
./hf zugang --projekt Rechnung --modus lokal --bestaetigt
./hf zugang --meta --modus lokal --bestaetigt
./hf doctor --projekt Rechnung
./hf meta --startinfo
```

Alle Rollen des umgestellten Bereichs verwenden jetzt OpenCode mit dem lokalen Modell. Skills, Schreibrechte und Abnahme bleiben rollenabhängig. Eine Cloud-Meta bekommt für ein lokal gebundenes Projekt weder den ersten Überblick noch spätere Meldungen oder Delegationsvorschläge. Eine lokale Meta kann es betreuen. Ein einzelner Wechsel mit `--uebernehmen lokal` gilt dagegen nur für die gewählte Sitzung.

Der Modus betrifft den Modellzugang. Unabhängig eingerichtete GitHub-Issues bearbeitet der Leitstand weiterhin. Bereits versandte Inhalte lassen sich durch einen Moduswechsel nicht zurückholen. Für den Rückweg nach der Prüfung `./hf zugang --projekt Rechnung --modus rollen --bestaetigt` verwenden. Die Meta bleibt bei ihrer eigenen Einstellung.

## Denkstufen

```sh
./hf modelle --denkstufe architekt=high --denkstufe entwickler=medium --denkstufe tester=high
./hf ersatz --denkstufe codex=high --denkstufe openai=rolle --denkstufe lokal=standard
./hf rollen
```

Die [Rollenmatrix](../00-Skills/rollen.json) liefert die Startwerte. `standard` lässt das Modellprogramm entscheiden. `rolle` übernimmt für einen Ersatzweg die Einstellung der beauftragten Rolle. Die Factory kann `low`, `medium`, `high`, `xhigh` und bei Anthropic zusätzlich `max` anfordern. Welche Stufen wirken, hängt von der Modell-ID ab. Ältere Modelle benötigen gegebenenfalls `standard`.

Die Vermittlung setzt die gewählte Stufe bei [Anthropic](https://platform.claude.com/docs/en/build-with-claude/effort) über `output_config.effort`, bei [OpenAI Responses](https://developers.openai.com/api/docs/guides/reasoning) über `reasoning.effort` und bei explizit konfigurierten lokalen Servern über `reasoning_effort`. Lokale Modelle erhalten standardmäßig keine zusätzliche Vorgabe. Ein Server kann unbekannte Optionen ablehnen oder ignorieren.

## Persönlich nachfragen

Für eine eigene Rückfrage beende zuerst die laufende Arbeitersitzung. Formuliere den Text ohne Zugangsdaten, personenbezogene Informationen oder vertrauliche Projektdetails. Auch die Shell kann Befehle in ihrer Historie speichern.

```sh
./hf persoenlich "$ID" --frage "Welche Randfälle hat eine leere Liste?"
./hf persoenlich "$ID" --frage "Welche Randfälle hat eine leere Liste?" --bestaetigt
./hf persoenlich "$ID"
```

Der erste Aufruf zeigt die Vorschau. Der zweite speichert die Frage im Projektjournal, setzt den Auftrag auf `WARTET` und hebt einen bestehenden Teststand auf. Der dritte zeigt die offene Vorlage erneut. Sie enthält nur eine kurze Arbeitsanweisung und deine Frage. Du kopierst den Text nach eigener Prüfung in die von dir bediente CLI. Ohne Auswahl ist die Vorlage für Claude Code vorgesehen. Mit `--cli codex` wählst du bei der Vorschau und Bestätigung Codex. Für dieselbe offene Frage bleibt die Wahl erhalten. Es gibt keinen automatischen Start, keine Tokenübergabe und keine Prüfung deines Abos.

Gib mit `./hf antwort "$FRAGE_ID" "Leere Listen ausdrücklich testen."` deine eigene Entscheidung zurück. Verwende die angezeigte Fragekennung. Die Antwort macht den Auftrag wieder bereit. Starte ihn anschließend separat. Frage und Antwort stehen im lokalen Journal. Die Projektleitung kann es lesen. In spätere Arbeitsaufträge übernimmt die Factory nur deine Entscheidung. Sie sperrt die Veröffentlichung dieser Frage über `senden`. Im Modus `lokal` ist die persönliche Rückfrage gesperrt.

## Was ein Abo abdecken kann

Geprüft am 12. Dezember 2026. Maßgeblich sind der konkrete Vertrag, der Tarif und die im jeweiligen API-Konto aktivierten Optionen. Ein lokaler Start begründet keine pauschale Nutzungsfreigabe.

- **Anthropic** bindet [Team-Sitze an einzelne Personen](https://support.claude.com/en/articles/12004354-purchase-and-manage-seats-on-team-plans). Persönliche Zugangsdaten und freie Sitzkontingente werden nicht geteilt. Für bestimmte Max-, Ultra- und Team-Abos gibt es [separat aktivierbares API-Guthaben](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans). Bei Team teilen sich die Schlüssel des verknüpften API-Kontos das Guthaben für die Messages API. Nach dessen Verbrauch können weitere Kosten entstehen.
- **OpenAI** trennt [ChatGPT- und API-Abrechnung](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). Für [berechtigte Pro- und Business-Abos](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions) beschreibt OpenAI ebenfalls Guthaben für das verknüpfte API-Konto. Das persönliche Codex-Kontingent und dieses Guthaben sind getrennt.
- **CI und persönliche Anmeldung** hängen von der jeweiligen Integration ab. Anthropic dokumentiert für die [eigene GitHub Action](https://code.claude.com/docs/en/github-actions) auch Abonnement-Tokens. Für gemeinsame Zugänge über mehrere Repositories empfiehlt Anthropic API-Schlüssel oder kurzlebige Anmeldedaten über Workload Identity Federation. Die Factory implementiert keinen OAuth-Vermittler. Beachte die [Bedingungen für Claude Code](https://code.claude.com/docs/en/legal-and-compliance), die [kommerziellen Bedingungen](https://www.anthropic.com/legal/commercial-terms) und die [dienstspezifischen Regeln](https://www.anthropic.com/legal/service-specific-terms).
- **Geldgrenzen** richtest du beim Anbieter ein. Prüfe die [Ausgabenlimits von Anthropic](https://platform.claude.com/docs/en/api/rate-limits) sowie [API-Projekte und harte Grenzen bei OpenAI](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform). OpenAI weist auf mögliche Verzögerungen bei der Durchsetzung hin. Eine Warnung allein stoppt keine Anfragen. Die Factory erkennt ausgewählte [OpenAI-Abrechnungsfehler](https://help.openai.com/en/articles/6614457-troubleshooting-api-usage-and-spend-limits) und [Anthropic-Abrechnungsfehler](https://platform.claude.com/docs/en/api/errors). Sie prüft keine Rechnung.

## Wo die Daten liegen

Versioniert sind die gemeinsamen Regeln, Skills und die Modellwahl im lokalen Factory-Git. Das Projektjournal enthält Rolle, Modell, Denkstufe und bei einem Wechsel Herkunft, Begründung und Freigabe. Die persönlichen Anmeldedaten, API-Schlüssel, Ausgaben und Kontostände gehören nicht in dieses Journal.

Die lokalen Zugangsregeln samt Zählern liegen für ein Projekt unter `Projekt/.git/herdr-factory/zugang.json` und für die Meta unter `.herdr-factory/zustand/zugang.json`. Ein Projektklon oder ein Ticketexport transportiert diese Betriebsdaten nicht. Bei fehlender oder fehlerhafter Datei stoppt die Budgetprüfung. Stelle eine vorhandene Sicherung wieder her. Nur bei einer erstmaligen Einrichtung ohne frühere Zähler verwende `./hf zugang --meta --bestaetigt` bzw. `./hf zugang --projekt Rechnung --bestaetigt`. Grenzen beim Anbieter gelten unabhängig vom Rechner.
