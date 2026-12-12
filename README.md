# Herdr Factory

Du arbeitest in Herdr mit der **Meta im Hauptordner**. Auf dem Rechner läuft dazu ein sichtbarer Leitstand. Er fragt die gestarteten Sitzungen und die mit Aufträgen verbundenen GitHub-Issues ab. Projektleitungen und Arbeiter starten erst, wenn du sie brauchst.

[Konzept](KONZEPT.md) · [Meta](AGENTS.md) · [Rollen](00-Skills/rollen.json) · [Git-Regeln](01-ADRs/ADR-0001-git.md) · [ADR-Vorlage](01-ADRs/ADR-0000-vorlage.md) · [Konten und Issues](GITHUB.md) · [Übergabe](TRANSFER.md) · [Prüfprotokoll](PRUEFUNG.md) · [Recherche](QUELLEN.md)

## 1 · Ausprobieren und einrichten

Auf dem Mac zeigt [Demo starten.command](Demo%20starten.command) einen abgeschlossenen lokalen Auftrag mit Rückfrage, Test, Übertragung und Patch. Die Demo nutzt echte lokale Git-Repositories und nachgestellte Modellarbeit. Sie verwendet keine Konten. Im Terminal funktioniert `./hf demo --wahl 1`.

**Öffne [Einrichten.command](Einrichten.command) oder rufe im Paketordner `./hf einrichten` auf.** Wähle den Ordner, in dem deine Projektordner direkt nebeneinander liegen. Mit Eingabe übernimmst du den Paketordner. Die Einrichtung legt ihr lokales Git, die Meta, die zentralen Skills, die ADRs und ihre Verwaltung an. Projekte bleiben in ihren eigenen Repositories.

1. Wähle einen Hauptordner außerhalb fremder Git-Repositories. Bereits belegte Einrichtungsnamen werden nicht überschrieben. Nutze bei einer älteren Installation einen neuen Hauptordner. Kein automatischer Umbau einer bestehenden Kartei.
2. Ermittle mit `opencode models` die verfügbaren Modell-IDs. Trage die vollständigen Angaben für Opus und Sonnet im Format Anbieter/Modell ein. Das jeweilige Modell muss im Modellteil die Familie nennen. Du kannst die Eingabe überspringen und später im Hauptordner nachholen. Ohne passende Freischaltung ist keine Modellsitzung möglich.
3. Registriere je Projekt den direkten Ordnernamen, Git-Autor, E-Mail und gegebenenfalls den eigenen GitHub-Login. Ein leerer Projektname beendet die Eingabe. Trage niemals Schlüssel, Passwörter oder Zugriffstokens ein.
4. Öffne eine normale Herdr-Pane im gewählten Hauptordner. Prüfe mit `./hf doctor`, `./hf rollen`, `./hf projekte` und `./hf check` die Umgebung. Starte dann mit **`./hf`** und bestätige den angezeigten Umfang.

Herdr, OpenCode und Codex werden vorausgesetzt. Der Starter prüft Git und Python ab 3.10. Die Factory verwendet nur die Python-Standardbibliothek. GitHub benötigt zusätzlich eine angemeldete GitHub CLI. Auf macOS müssen vm_stat und iostat lesbar sein, auf Linux MemAvailable und /proc/pressure/io. Der lokale Ersatzweg setzt einen selbst eingerichteten, in OpenCode verfügbaren lokalen Anbieter voraus.

## 2 · Bedienung von oben

Beim normalen Start wechselt der Fokus zur Meta. Der Leitstand bleibt in der aufrufenden Pane aktiv. Die Startbestätigung umfasst Modellnutzung für die Meta, Meldungen an aktive Leitungen, gezielte Übergabeanfragen und lesende Abfragen zu verknüpften Issues sowie zum aktuellen Codex-Kontingent bei aktiven Codex-Arbeitern. Modellaufrufe können Kosten verursachen.

Beispiel für einen Auftrag an die Meta

> Lege für App-A einen Auftrag für die Anzeige des vollständigen Namens an. Bearbeite nur kontakt.py und test_kontakt.py. Prüfe die Lanes und die Rechnerlast. Bei freier Kapazität darfst du die Projektleitung starten und den Auftrag delegieren. Lege mir vor der Umsetzung den Plan und alle offenen Entscheidungen vor. Kein Push.

Die Leitungen benutzen dieselben geprüften Befehle wie du. Wenn OpenCode die Ausführung eines Befehls zur Bestätigung vorlegt, prüfe ihn. Du kannst den jeweiligen Schritt auch in einer normalen Pane im Hauptordner auslösen. Keine automatische Auftragserteilung durch Issue-Text oder eine beliebige Terminalzeile.

| Was du tun möchtest | Befehl im Hauptordner |
|---|---|
| Nur die Übersicht sehen | `./hf meta` oder `./hf orchestrator App-A` |
| Nur die Meta ohne laufende Aufsicht starten | `./hf meta --bestaetigt` |
| Aufsicht mit Modellmeldungen, ohne Kontingentabfrage starten | `./hf leitstand --bestaetigt` |
| Nur einen Abfragedurchlauf ohne neue Modellnachrichten ausführen | `./hf leitstand --einmal` |
| Nur eine bestimmte Projektleitung starten | `./hf orchestrator App-A --bestaetigt` |
| Aktiven Auftrag an genau seine Leitung geben | `./hf delegieren "$ID" --bestaetigt` |
| Status an die laufende Meta melden | `./hf melden "$ID" --bestaetigt` |
| Laufende Sitzungen und Messwerte ansehen | `./hf statistik` oder `./hf statistik --projekt App-A --codex-abo` |
| Eine Leitung nach tatsächlichem Sitzungsende abmelden | `./hf orchestrator App-A --beendet` oder `./hf meta --beendet` |

`Strg+C` in der Leitstand-Pane beendet nur die Aufsicht. Das erneute Starten mit `./hf` verwendet eine vorhandene Meta-Reservierung. Ein zweiter Leitstand wird abgewiesen. Der Prozess läuft nicht bei geschlossenem Terminal oder ausgeschaltetem Rechner. Ein Login, eine Berechtigungsabfrage oder eine mehrdeutige Meldung kann den Blick in eine untere Pane erfordern.

## 3 · Wer darf welches Git verwenden?

Beispiel mit zwei vorhandenen Repositories mit unterschiedlichem origin und einem neuen lokalen Projekt. Verwende deine tatsächlichen Ordner, Autoren und Logins.

```sh
./hf scan .
./hf projekt App-A --autor "Alex Beispiel" --email alex@example.invalid --github alice
./hf projekt App-B --autor "Ben Beispiel" --email ben@example.invalid --github bob
./hf projekt Labor --neu --lokal --autor "Lea Beispiel" --email lea@example.invalid
./hf projekte
```

Für ein vorhandenes lokales Projekt ohne origin nur `--lokal` verwenden. Der direkte Ordner ist der Schlüssel. Keine symbolischen Projektlinks, Unterordner oder verknüpften Worktrees. Die Shell-Konfiguration und die lokalen Git-Einstellungen bestehender Quellprojekte bleiben unverändert. Der projektbezogene Autor gilt im separaten Arbeitsklon. Ein neues Projekt erhält die lokale Identität auch im neuen Repository. Der GitHub-Login ist unabhängig vom Autor und vom Inhaber des Repositorys.

Bei einem Kontowechsel zuerst die betroffene Projektleitung beenden und offene Aufträge abschließen. Unterbrochene Aufträge lassen sich mit `./hf archivieren "$ID" --bestaetigt` ohne Abnahme stilllegen. Das erhält Dateien und Historie. Wiederhole die Projektregistrierung mit `--wechsel` und den vollständigen neuen Angaben. Alte Aufträge behalten ihre bisherige Zuordnung.

Für Sicherungen muss der Hauptordner auf `main` stehen. In den Arbeitsklonen prüft die Factory vor Test und Freigabe den Autor und den Committer aller neuen Commits. Bei einer [Übertragung](TRANSFER.md) behalten übernommene Commits ihre ursprünglichen Autoren. Ab dem übernommenen Stand gilt das Zielprofil.

| Ablage | Inhalt |
|---|---|
| Lokales Factory-Git, Zweig main | Starter, Programm, AGENTS.md, betrieb.json, 00-Skills, 01-ADRs, Leitung, Auftraege und Handoffs |
| `Leitung/App-A/AGENTS.md` | Bei Registrierung erzeugte eigene Projektleitung. Der Produktcode bleibt unberührt. |
| `App-A/.git` und `App-B/.git` | Getrennte Projektgeschichten und Remotes |
| `.herdr-factory/zustand/HF-XXXXXXXX/.git` | Isolierter Arbeitsklon, Zweig `ticket/HF-XXXXXXXX`, ohne Remote |
| `.herdr-factory/projekte` und übriger Betriebszustand | Private Profile, Sitzungen, Locks und Originaltexte. Sie bleiben aus der Factory-Historie heraus. |

Nur vertrauenswürdige Projekte und Skills verwenden. Freitext, Ziele, Entscheidungen und Notizen werden lokal versioniert. Keine Geheimnisse eintragen. Das Factory-Repository bleibt ohne eingerichtete Veröffentlichung. Nutze `git log --oneline` oder `git log -p -- Handoffs/` für den Verlauf. Ein Git-Checkpoint allein ersetzt kein Backup der Projektklone.

## 4 · Lanes und Last

`./hf check` zeigt die Messwerte und belegte Lanes. `./hf check "$ID"` prüft einen konkreten Auftrag. Die Vorschau reserviert nichts. Vor jeder tatsächlichen Vergabe wird neu geprüft. Bis zu zwei Arbeiter-Lanes können gleichzeitig aktiv sein. Die Leitungen benötigen keine Arbeiter-Lane, werden aber auf Last geprüft. Die gemeinsame Sperre gilt für diese Factory auf diesem Rechner.

- Nenne jede Datei mit einem konkreten relativen Pfad. Die Zeichen `*` und `?` sind ausgeschlossen. Groß-/Kleinschreibung, äquivalente Unicode-Zeichen, übergeordnete Pfade und erkennbare zusätzliche Änderungen im Arbeitsklon werden berücksichtigt. Gleiches GitHub-Ziel über SSH und HTTPS wird erkannt. Nicht erkennbare Aliase über eine gemeinsame Ressource absichern.
- Verwende `--ressource simulator`, `--ressource port:8080` oder einen anderen gemeinsamen Namen an **allen** betroffenen Aufträgen. Der Name sperrt projektübergreifend. Nicht deklarierte Dienste oder semantische Abhängigkeiten lassen sich nicht zuverlässig erkennen.
- [betrieb.json](betrieb.json) enthält veränderbare Startwerte. Mindestens 4 GiB geschätzter RAM und 8 GiB freier Platz. Einminutenlast unter 0,9 je logischer CPU. macOS unter 200 MB/s und 8.000 Transfers/s im zweiten iostat-Intervall. Linux unter 10 Prozent I/O-Druck über zehn Sekunden. Fehlende Messwerte verhindern neue Beauftragungen. Laufende Programme werden nicht beendet.

Die Werte sind konservative Vorgaben und keine Messung der maximalen Geräteleistung. Auf macOS ist freier plus inaktiver Speicher eine Näherung. I/O-Durchsatz ist kein Latenzwert. Passe die Grenzen bei Bedarf an den Rechner an und führe danach `./hf sichern` aus.

## 5 · Modelle, Skills und Architekturentscheidungen

[00-Skills/rollen.json](00-Skills/rollen.json) ist die gemeinsame Zuordnung. Meta, Projektleitung und Architektur verwenden standardmäßig Opus über OpenCode im Modus plan. Entwicklung verwendet Sonnet im Modus build. Test und Review arbeiten normalerweise mit Codex im Lesemodus. Der Codex-Modellwert null bedeutet Kontovorgabe. Beim Start wählt die Factory Grundregeln, genau die Rollen-Skills und passende Fach-Skills. Die Leitungen erhalten keine automatischen Datei-Skills.

```sh
./hf modelle --opus "$OPUS_ID" --sonnet "$SONNET_ID"
./hf rollen
./hf skills
./hf sichern
```

Ergänze einen Skill als `00-Skills/meine-regel/SKILL.md` mit einem Kopf aus `---`, `name: meine-regel`, `description: Kurze Beschreibung`, `---` auf getrennten Zeilen. Ordne ihn in rollen.json über skills oder dateitypen zu oder wähle ihn einzeln mit `--skill meine-regel`. Ressourcen unter references, assets, agents und scripts sind möglich. Keine Links, maximal 8 MiB je Skill. Die Factory kopiert ausgewählte Inhalte für jede neue Sitzung und gibt ihre Anweisungen im Brief mit. Weitere lokale CLI-Regeln können gelten.

Neue Entscheidungen beginnen mit der [Vorlage](01-ADRs/ADR-0000-vorlage.md). Erst die Zeile `Status · Angenommen` macht sie für Sitzungsbriefe verbindlich. Die [Git-Regeln](01-ADRs/ADR-0001-git.md) und die [Regeln für Namen, Kommentare und 300 Zeilen](01-ADRs/ADR-0002-qualitaet.md) sind angenommen. Manuelle Regeländerungen prüfen und mit `./hf sichern` versionieren.

## 6 · Beispiel eines Arbeitsauftrags

Die folgenden Schritte sind auch von oben über die Leitungen ansprechbar. Ersetze die Kennung durch die Ausgabe von neu und verwende bei Tests und Urteilen die tatsächlichen Ergebnisse.

```sh
./hf neu Labor "Name vollständig" --ziel "Vor- und Nachname sichtbar" \
  --datei kontakt.py --datei test_kontakt.py --ressource testdaten
./hf liste
ID=HF-7A09C234
./hf check "$ID"
./hf start "$ID"
./hf delegieren "$ID" --bestaetigt
./hf brief "$ID" --rolle architekt
./hf sitzung "$ID" --rolle architekt --bestaetigt
```

Warte auf die Abschlussmeldung im Leitstand. `FERTIG` und `HANDOFF` beenden den Arbeitsauftrag der Sitzung. Die Pane bleibt bestehen. Eine eindeutige `FRAGE` parkt den Auftrag in WARTET und gibt die Lane frei. Alternativ lässt sich eine Frage mit `./hf frage "$ID" "Welche Reihenfolge?"` erfassen. Verwende für die Antwort die angezeigte Kennung, etwa `./hf antwort "${ID}-Q1" "Vorname zuerst"`. Danach mit start neu reservieren. Siehe auch [GitHub](GITHUB.md).

Bei unklarem Status zuerst `./hf zeige "$ID"` und die genannte Pane kontrollieren. Ausschließlich nach dem tatsächlichen Ende manuell `./hf abmelden "$ID" --beendet --notiz "Stand und nächster Schritt"` verwenden. Dies ist keine Prozessbeendigung.

```sh
./hf sitzung "$ID" --rolle entwickler --bestaetigt
# Nach eindeutigem Abschluss der Entwicklung und lokalem Commit
./hf test "$ID" -- python3 -B -m unittest -v test_kontakt
./hf sitzung "$ID" --rolle tester --bestaetigt
# Nach Abschluss der Testsitzung
./hf sitzung "$ID" --rolle reviewer --bestaetigt
```

Der gewählte Prüfbefehl läuft höchstens 15 Minuten in einem frischen Klon mit deinen Benutzerrechten. Nur vertrauenswürdige Befehle verwenden. Ein erfolgreicher Test gibt die Lane frei. Eine spätere Prüfsitzung reserviert sie erneut. Eine Empfehlung des Reviewers ist noch keine Abnahme.

```sh
./hf zeige "$ID"
SHA="vollstaendige_gepruefte_commit_id"
./hf urteil "$ID" "$SHA" --von "Prüfinstanz" --befund "Tatsächlicher Befund" --ok
./hf abnehmen "$ID" "$SHA"
./hf patch "$ID" ./Ergebnis.patch
```

Bei Mängeln `--zurueck` verwenden und erneut starten. Für Nacharbeit nach erfolgreichem Test oder Urteil zuerst `./hf pause "$ID"` verwenden. Ändert sich die Projektbasis, neu planen. Die Factory führt keine automatische Veröffentlichung, keinen Merge und keinen Push aus.
