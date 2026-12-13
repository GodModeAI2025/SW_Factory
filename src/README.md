# Wegweiser zum Quellcode

[Interaktive Systemkarte](https://godmodeai2025.github.io/SW_Factory/#architektur) · [Archify mit Quellverweisen](https://godmodeai2025.github.io/SW_Factory/architektur/) · [Handbuch](../docs/README.md) · [Tests](../tests/)

Der Einstieg ist [`./hf`](../hf) im Hauptordner. Im Quellpaket startet er die Module aus `src/`. In einem separat eingerichteten Arbeitsbereich liegen dieselben Laufzeitmodule unter `.herdr-factory/app/`. Dort benötigt die Factory keine Dokumentationswerkzeuge.

## Wie ein Auftrag durch das Programm läuft

| Schritt | Module und Verantwortung |
|---|---|
| Start | [setup_factory](setup_factory.py) richtet das lokale Git und die Regeln ein. [interface](interface.py) definiert die Befehle. [factory](factory.py) verteilt sie. [demo](demo.py) zeigt den Ablauf mit Beispieldaten. |
| Leitung | [watch](watch.py) betreibt den Leitstand. [control](control.py) unterscheidet Meta und Projektleitung. [proposals](proposals.py) bindet eine Entscheidung an den passenden Vorschlag. |
| Architekturentscheidungen | [adr_scan](adr_scan.py) erkennt zusätzliche Dateien. [adr_review](adr_review.py) prüft Entwürfe. [knowledge](knowledge.py) trennt Vorschlag und Freigabe. [decision_log](decision_log.py) verknüpft die lokale Entscheidung mit dem Git-Stand. |
| Vorhandene Lösungen | [prior_art](prior_art.py) recherchiert nach Bestätigung auf GitHub und hält Quellen und Bewertungen im richtigen Git fest. |
| Auftrag | [workflow](workflow.py) stellt jeweils eine Frage, erfasst die Schwere der Befunde und rekonstruiert Entscheidungen nach einem Import. [teams](teams.py) legt die Fachrollen fest und prüft Pflichtbeiträge. |
| Startbedingungen | [toolchain](toolchain.py) liest Versionsvorgaben aus dem Git-Baum und prüft angeforderte Laufzeiten. [runtime_files](runtime_files.py) kopiert freigegebene Pakete in die isolierte Sitzung. [scheduling](scheduling.py) prüft wartende Aufträge und erkennt unterbrochene Sitzungen. |
| Freigabe | [board](board.py) prüft Reihenfolge und Arbeitsplätze. [jobs](jobs.py) vergleicht Dateien, Ressourcen und Git-Stände. [capacity](capacity.py) wertet Speicher, Last und I/O aus. |
| Arbeitskopie | [clone_guard](clone_guard.py) prüft die Projektbindung. [workers](workers.py) stellt Arbeitsordner, Auftrag und Sitzung zusammen. [skill_library](skill_library.py) wählt Rolle, Modell und Skills. |
| Herdr | [herdr_link](herdr_link.py) verbindet das Terminal. [herdr_start](herdr_start.py) prüft die Startbedingungen. [protocol_lines](protocol_lines.py) gleicht Meldungen mit der Terminalanzeige ab. |
| Modellzugriff | [session_runner](session_runner.py) startet und beendet die Sitzung. [process_guard](process_guard.py) begrenzt den Prozess. [model_bridge](model_bridge.py) vermittelt Modellanfragen. |
| Kosten und Zugänge | [budget](budget.py) trennt die Meta und jedes Projekt, prüft den Budgetnamen und reserviert vor jedem API-Versuch eine Anfrage. |
| Zeitgrenze | [time_limit](time_limit.py) zählt die Sitzungsdauer je Auftrag und berechnet die Frist. Die laufende Sitzung überwacht sie selbst. |
| Aufsicht | [meter](meter.py) erfasst Zahlen aus Modellantworten. [activity](activity.py) erkennt Arbeitsschritte. [usage](usage.py) liest verfügbare Nutzungsdaten. [supervision](supervision.py) entscheidet über Zwischenstände. |
| Test und Abnahme | [decisions](decisions.py) liest die ADRs und prüft Dateilängen. [board](board.py) prüft Testlauf, Review und Abnahme am selben Commit und erzeugt den Patch. |
| Vergleich | [diff_view](diff_view.py) zeigt Basis und Arbeitscommit mit Zeilennummern in einer privaten HTML-Datei des Projekts. |

## Welche Daten wohin gehören

| Bereich | Module und Grenze |
|---|---|
| Factory | [ledger](ledger.py) sichert ausgewählte Dateien. [project_profiles](project_profiles.py) ordnet Projekte, Remotes, Autoren und Logins zu. |
| Projekt | [project_journal](project_journal.py) pflegt die Ansicht unter `Projekt/factory/`. [journal_git](journal_git.py) aktualisiert den Zweig `factory/stand` unabhängig vom Code-Index. |
| GitHub | [issue_ops](issue_ops.py) prüft das Zielkonto. [issue_bridge](issue_bridge.py) behandelt Fragen und Antworten. [github_reads](github_reads.py) bündelt Abrufe und beachtet Wartezeiten. |
| Rechnerwechsel | [transfer](transfer.py) kontrolliert den Export und Import eines Arbeitsklons. |

## Vollständiges Quellpaket

Der öffentliche Zweig [main](https://github.com/GodModeAI2025/SW_Factory/tree/main) ist die gemeinsame Quelle für Installation, Tests und Website. Das [ZIP](https://github.com/GodModeAI2025/SW_Factory/archive/refs/heads/main.zip) enthält den aktuellen Dateistand. Der [Archify-Download](../docs/architektur/archify.zip) liegt darin unter `docs/architektur/`. Entpacke ihn und öffne `factory.html` für die Offline-Karte.

Für eine Sicherung samt Git-Historie kannst du in einem vollständigen, aktuellen Factory-Klon auf `main` ein Bundle erzeugen. Das Bundle enthält den lokalen Stand von `main` mit dessen Vorgeschichte. Prüfe vorab, dass dieser Stand dem gewünschten öffentlichen Commit entspricht.

```sh
git status --short --branch
git log -1 --oneline main
git bundle create ../Herdr-Factory.bundle refs/heads/main
git bundle verify ../Herdr-Factory.bundle
```

Wiederherstellung in einem neuen Ordner mit `git clone -b main ../Herdr-Factory.bundle ../Factory-Kopie`. Ein separates Projektjournal bleibt beim jeweiligen Projekt.

## Lokales Versionspaket

Im sauberen Quell-Git mit vollständiger Historie erzeugt [release.py](../tools/release.py) nach Prüfung der Dokumentation ein ZIP mit dem ausführbaren Starter, eine SHA-256-Datei und die letzten 20 Commit-Titel. Die Kennung setzt sich aus dem Commit-Datum in UTC und den ersten zwölf Stellen der Git-ID zusammen. Das Programm lädt nichts hoch. Prüfe Inhalte, Änderungstitel und Berechtigungen, bevor du ein Paket weitergibst.

```sh
python3 -B tools/release.py ../Ausgaben
```

Mit `--seit COMMIT` erhältst du die Änderungen seit einem früheren Stand. Das Programm gleicht die Liste der Paketdateien und ihre Git-Objekte ab und überschreibt keine vorhandene Version. Das ZIP enthält keine Git-Historie. Für die Wiederherstellung mit Historie dient das Bundle.

## Ändern und prüfen

Im Wurzelverzeichnis des Quellpakets

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/docs.py --check
```

Im Quellpaket zeigt `git status -uall` neue Dateien in den [freigegebenen Verzeichnissen](../.gitignore). Prüfe jede neue Datei einzeln. Für zusätzliche Laufzeitmodule ergänze `MODULES` in [setup_factory.py](setup_factory.py) und diesen Wegweiser. Ergänze bei Bedarf auch die dort geführte Liste der Paketdateien. [GitHub Actions](../.github/workflows/docs.yml) stellt das Paket in einem leeren Ordner wieder her und vergleicht alle Dateinamen, Inhalte und Ausführungsrechte mit dem geprüften Commit.

Ein separat eingerichteter Hauptordner erhält [eigene Git-Regeln](arbeitsbereich.gitignore). Dadurch kann dort zum Beispiel ein Projekt namens `docs` sein eigenes Git führen. Die Factory sichert ausschließlich die für den jeweiligen Befehl ausgewählten Dateien.

Für die vollständige macOS-Prüfung gilt das [Prüfprotokoll](../docs/PRUEFUNG.md). Änderungen an der Architektur und den Quellen erfordern eine [Aktualisierung der Dokumentation](../docs/ARCHITEKTUR.md).
