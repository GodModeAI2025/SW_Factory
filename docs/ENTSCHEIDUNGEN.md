# Wie eine Architekturentscheidung verbindlich wird

[Beispiel ausprobieren](https://godmodeai2025.github.io/SW_Factory/#adr) · [Vorlage](../01-ADRs/ADR-0000-vorlage.md) · [Recherche-Skill](../00-Skills/github-prior-art/SKILL.md) · [Handbuch](README.md)

Eine Architekturentscheidung, kurz ADR, hält ein Problem, die gewählte Lösung und ihre Folgen fest. **Du entscheidest im Leitstand.** Die Meta prüft den Vorschlag und legt ihn dir vor. Ein Arbeiter, eine Projektleitung, ein Issue-Kommentar oder ein Eintrag im Git kann die Freigabe nicht erteilen.

## So sieht eine Entscheidung aus

Im Projekt Rechnung ergeben zehn einzeln gerundete Beträge eine falsche Summe. Die Entwicklung schlägt vor, Eurobeträge in ganzen Cent zu speichern. Die Projektleitung prüft, ob vorhandene Funktionen genügen. Die Meta vergleicht den Vorschlag mit bestehenden Entscheidungen, prüft die Migration und nennt einen Test für Gutschriften.

| Was du tust | Was die Factory daraus macht |
|---|---|
| Du gibst den geprüften Vorschlag frei. | Die Factory legt die Entscheidung und den Nachweis nur im Journal von Rechnung ab. Ältere Leitungen mit abweichenden Regeln können keine neuen Aufträge vergeben. |
| Du gibst den Entwurf zur Überarbeitung zurück. | Der Grund steht im Verlauf. Das Team überarbeitet den Entwurf. Die neue Fassung braucht eine eigene QS und einen neuen Freigabecode. |
| Du lässt die Frage offen. | Die bisherigen Regeln gelten weiter. Ein Arbeiter, der selbst eine ADR angefordert hat, wartet mit dem betroffenen Auftrag. Andere Aufträge bleiben möglich. |

## Im Hauptordner arbeiten

Starte in Herdr mit `./hf`. Die Meta erhält die geltenden Factory-Regeln und die freigegebenen Regeln der für sie sichtbaren Projekte. Eine Projektleitung erhält die gemeinsamen Regeln und nur die Regeln ihres Projekts. Dasselbe gilt für Architektur, Entwicklung, Test, Review und zusätzliche Fachrollen. Ein lokal gebundenes Projekt braucht für die QS eine lokale Meta.

Der Vordergrundprozess prüft bei jedem Durchlauf auch ADRs. `Strg+C` beendet diese Aufsicht. Im Hauptordner kannst du jederzeit ohne Modellanfrage nachsehen.

```sh
./hf adr --aktiv
./hf adr
./hf leitstand --einmal
./hf vorschlaege
```

- `adr --aktiv` zeigt die geltenden Dateien, Geltungsbereiche und Prüfsummen. Eine leere Projektangabe steht für die ganze Factory.
- `adr` zeigt Funde, Entwürfe und Entscheidungen. Eine unbekannte Datei erscheint zunächst mit Pfad und Fundkennung. Bei einer laufenden, bestätigten Aufsicht erhält die zuständige Leitung dazu nur einen Hinweis.
- `leitstand --einmal` prüft zusätzlich die laufenden Sitzungen und gegebenenfalls verknüpfte Issues. Für Nachrichten an die Modelle braucht es einen bestätigten Leitstand.
- `vorschlaege` zeigt eine konkrete Entscheidung mit Herkunft, Geltung, Wortlaut, Ergebnis der Meta und Code. Achte auf den Unterschied zwischen Einreichung und verbindlicher Freigabe.

Bei **Regel verbindlich freigeben** gibst du im laufenden Leitstand `ja CODE` ein. Mit `nein CODE Gutschriften ergänzen` gibst du sie zurück. Der angezeigte Code hat zwölf Stellen. Alternativ verwendest du die entsprechenden Befehle in einem zweiten Terminal. Setze vorher die aktuelle Kennung als Variable `CODE`. Wähle genau einen der beiden Wege.

```sh
./hf freigeben "$CODE"
```

```sh
./hf ablehnen "$CODE" --grund "Bitte Gutschriften und die Migration der Altdaten abdecken."
```

Die Meta kann auch selbst eine Rückgabe empfehlen. Bestätigst du **Entwurf zur Überarbeitung zurückgeben**, bleibt die Regel inaktiv. Lehnst du die Rückgabe ab, bleibt der Entwurf offen. Eine Regeländerung setzt voraus, dass die betroffenen Arbeitssitzungen beendet sind. Sichere bei Bedarf zuerst eine [Übergabe](TRANSFER.md).

## Nach der Freigabe

Der Leitstand erkennt Leitungen mit veraltetem Regelstand und sperrt ihre Vorschläge. Mit `aktualisieren ja` im laufenden Leitstand startest du genau diese Leitungen neu. Die erste Modellanfrage kann Kosten verursachen. Die Vorschau im zweiten Terminal zeigt vorher, welche Sitzungen betroffen sind.

```sh
./hf adr --aktualisieren
./hf adr --aktualisieren --bestaetigt
./hf adr --aktiv
```

Beim nächsten Start bekommen die betroffenen Arbeiter die neue Fassung. Ein Test oder positives Urteil aus der Zeit vor dem Wechsel genügt nicht mehr für die Abnahme. Pausiere den Auftrag und teste ihn nach dem erneuten Start unter den geltenden Regeln.

## Ein ADR außerhalb der Factory

Verwende für eine neue Entscheidung eine Kopie der [Vorlage](../01-ADRs/ADR-0000-vorlage.md). Dieses Beispiel schreibt ausschließlich in das lokale Journalverzeichnis eines bereits registrierten Projekts. `cp -n` schont einen vorhandenen Entwurf.

```sh
mkdir -p Rechnung/factory/ADRs
cp -n 01-ADRs/ADR-0000-vorlage.md Rechnung/factory/ADRs/ADR-0000-betraege.md
```

Ersetze Titel und alle Platzhalter in der Kopie. Lass `Status · Entwurf` stehen. Nenne in jedem Abschnitt einen konkreten Sachverhalt. Schreibe höchstens 120 Zeichen für den Titel und je 500 für die einzelnen Absätze, insgesamt höchstens 2100 Zeichen. Entferne vertrauliche Daten. Der Ordner legt den Geltungsbereich fest. Für eine gemeinsame Regel verwende direkt `01-ADRs/` im Hauptordner.

Rufe `./hf adr` auf, prüfe die Datei und verwende die angezeigte Fundkennung als `FUND`. Mit der Einreichung darf die Factory den geprüften Text im passenden lokalen Git hinterlegen und im bestätigten Leitstand der zuständigen Leitung und der Meta zur QS vorlegen.

```sh
./hf adr --einreichen "$FUND"
```

Die Quelldatei bleibt unverändert. Eine Änderung am Fund macht die frühere Freigabe ungültig. Eine bereits freigegebene Entscheidung liegt als eigenständige nummerierte Datei vor. Nachträgliche Änderungen an der ursprünglichen Quelle erscheinen als neuer Fund. Bei Dateien mit anderem Aufbau überträgst du den Inhalt in eine Kopie der Vorlage.

Die Suche umfasst die oberste Ebene des Hauptordners, registrierte Projekte und noch offene Arbeitsklone. Sie prüft typische Namen wie `ADR-0012-export.md` sowie Ordner wie `01-ADRs/`, `adr/`, `docs/adr/`, `docs/architecture/decisions/` und `factory/ADRs/`. Sie folgt keinen symbolischen Links und durchsucht keine fremden Git-Repositories. Pro Bereich sind die Verzeichnistiefe und die Zahl der Einträge begrenzt. Dateien über 64 KiB und mehrfach verlinkte Dateien meldet sie zur lokalen Prüfung. Für andere Ablagen verwende eine Kopie in einem überwachten ADR-Ordner.

## Vorhandene Lösungen vergleichen

Meta und Projektleitung erhalten den zentralen Skill [github-prior-art](../00-Skills/github-prior-art/SKILL.md). Bei größeren Funktionen, Integrationen und Architekturfragen prüfen sie zuerst das vorhandene Material. Eine kleine Korrektur kann ohne externe Suche auskommen. Bei Bedarf schlägt die Leitung die nächste Recherche vor.

| Anzeige | Was deine Bestätigung erlaubt |
|---|---|
| RECHERCHE | Der Leitstand sendet die angezeigten öffentlichen Suchwörter ohne Anmeldung an die [GitHub-Suche](https://docs.github.com/en/rest/search/search#search-repositories). Er zeigt bis zu sechs Treffer ohne archivierte Projekte und Forks. |
| QUELLE | Der Leitstand liest die aktuelle [Commit-Kennung](https://docs.github.com/en/rest/commits/commits#get-a-commit) und sucht die [Lizenzdatei](https://docs.github.com/en/rest/licenses/licenses#get-the-license-for-a-repository) an genau diesem Stand. Er prüft deren Git-Kennung und dokumentiert Link und Prüfsumme. |
| BEFUND | Die Leitung hinterlegt eine Empfehlung zum Beleg desselben Projekts mit Eignung, Pflichten und offenen Fragen. Die Bestätigung speichert die Bewertung im richtigen Git. |

Die Modell-CLIs erhalten keine GitHub-Anmeldedaten oder zusätzliche Netzrechte. Prüfe vor dem Versand, dass die Suchwörter öffentlich sind. Im lokalen Modellmodus bleibt die externe Recherche gesperrt. Abgebrochene Anfragen werden nicht automatisch wiederholt. Ein leerer Suchlauf beweist keine Marktlücke.

```sh
./hf recherche --projekt Rechnung
./hf --json recherche --projekt Rechnung
./hf recherche
```

Die letzte Zeile zeigt die gemeinsamen Recherchen. Der Leitstand liest Metadaten und den Lizenzbeleg. Bei fehlenden Nachweisen müssen die konkreten Dateien, Manifeste und Abhängigkeiten gesondert geprüft werden. Der [Lizenzhinweis von GitHub](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) allein genügt dafür nicht.

COPY und ADAPT beschreiben eine mögliche Übernahme oder Anpassung. INSPIRE beschränkt sich auf das Konzept. AVOID schließt einen Kandidaten aus. Kein Suchergebnis, Befund oder ADR installiert eine Abhängigkeit oder kopiert fremden Code. Lege jede konkrete Übernahme mit Quelle, Version, Lizenzpflichten und Änderungen separat zur Entscheidung vor.

## Was wo bleibt

Damit eine gemeinsame Regel und eine Projektregel unterschiedliche Nummern tragen, vergibt die Factory neue gemeinsame Nummern ab ADR-0006 bis ADR-4999. Jedes Projekt nummeriert seine eigenen Regeln ab ADR-5000 bis ADR-9999. Nenne bei einer Projektregel immer auch das Projekt.

| Inhalt | Factory | Projekt |
|---|---|---|
| Entscheidungen | `01-ADRs/ADR-….md` | `Projekt/factory/ADRs/ADR-….md` |
| Entwürfe und Rückgaben | `01-ADRs/Pruefung/` | `Projekt/factory/Pruefung/` |
| Recherchen und Befunde | `01-ADRs/Recherche/` | `Projekt/factory/Recherche/` |
| Git | Lokaler Hauptzweig der Factory | Lokaler Zweig `factory/stand` mit eigener Projektidentität |

Die vier mitgelieferten Grundregeln ADR-0002 bis ADR-0005 sind an den ausgelieferten Inhalt gebunden. Die Vorlage und die ersetzte ADR-0001 gelten nicht als Regeln. Zusätzliche Freigaben erfordern einen passenden lokalen Nachweis unter `.herdr-factory/zustand/` oder im Projekt unter `.git/herdr-factory/`. Sichere beim Umzug auch diese privaten Daten. Ein fremdes Journal, ein Git-Commit, eine geänderte Statuszeile und `./hf sichern` können keine Freigabe ersetzen. Der lokale Betreiber kontrolliert Rechner und Git. Die Nachweise schützen vor Verwechslung und Abweichungen, sie sind keine digitale Unterschrift.

Die Factory prüft Pflichtfelder, Projektbezug, Sitzung, Inhalt und Aktualität. Die Meta muss beim Abgleich mindestens eine geltende ADR mit ihrer Nummer nennen. Sie bewertet die fachliche Qualität. Du prüfst ihre Empfehlung und mögliche Widersprüche. Freigegebene Regeln werden an die Sitzungen übergeben. Ob ein Modell eine fachliche Regel richtig angewendet hat, bleibt Gegenstand von Test und Review.
