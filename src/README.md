# Wegweiser zum Quellcode

[Interaktive Systemkarte](https://godmodeai2025.github.io/SW_Factory/#architektur) · [Archify mit Quellverweisen](https://godmodeai2025.github.io/SW_Factory/architektur/) · [Handbuch](../docs/README.md) · [Tests](../tests/)

Der Einstieg ist [`./hf`](../hf) im Hauptordner. Im Quellpaket startet er die Module aus `src/`. In einem separat eingerichteten Arbeitsbereich liegen dieselben Laufzeitmodule unter `.herdr-factory/app/`. Dort benötigt die Factory keine Dokumentationswerkzeuge.

## Wie ein Auftrag durch das Programm läuft

| Schritt | Module und Verantwortung |
|---|---|
| Start | [setup_factory](setup_factory.py) richtet das lokale Git und die Regeln ein. [interface](interface.py) definiert die Befehle. [factory](factory.py) verteilt sie. [demo](demo.py) zeigt den Ablauf mit Beispieldaten. |
| Leitung | [watch](watch.py) betreibt den Leitstand. [control](control.py) unterscheidet Meta und Projektleitung. [proposals](proposals.py) bindet eine Entscheidung an den passenden Vorschlag. |
| Freigabe | [board](board.py) prüft Reihenfolge und Arbeitsplätze. [jobs](jobs.py) vergleicht Dateien, Ressourcen und Git-Stände. [capacity](capacity.py) wertet Speicher, Last und I/O aus. |
| Arbeitskopie | [clone_guard](clone_guard.py) prüft die Projektbindung. [workers](workers.py) stellt Arbeitsordner, Auftrag und Sitzung zusammen. [skill_library](skill_library.py) wählt Rolle, Modell und Skills. |
| Herdr | [herdr_link](herdr_link.py) verbindet das Terminal. [herdr_start](herdr_start.py) prüft die Startbedingungen. [protocol_lines](protocol_lines.py) gleicht Meldungen mit der Terminalanzeige ab. |
| Modellzugriff | [session_runner](session_runner.py) startet und beendet die Sitzung. [process_guard](process_guard.py) begrenzt den Prozess. [model_bridge](model_bridge.py) vermittelt Modellanfragen. |
| Aufsicht | [meter](meter.py) erfasst Zahlen aus Modellantworten. [usage](usage.py) liest verfügbare Nutzungsdaten. [supervision](supervision.py) entscheidet über Zwischenstände. |
| Test und Abnahme | [decisions](decisions.py) liest die ADRs und prüft Dateilängen. [board](board.py) prüft Testlauf, Review und Abnahme am selben Commit und erzeugt den Patch. |

## Welche Daten wohin gehören

| Bereich | Module und Grenze |
|---|---|
| Factory | [ledger](ledger.py) sichert ausgewählte Dateien. [project_profiles](project_profiles.py) ordnet Projekte, Remotes, Autoren und Logins zu. |
| Projekt | [project_journal](project_journal.py) pflegt die Ansicht unter `Projekt/factory/`. [journal_git](journal_git.py) aktualisiert den Zweig `factory/stand` unabhängig vom Code-Index. |
| GitHub | [issue_ops](issue_ops.py) prüft das Zielkonto. [issue_bridge](issue_bridge.py) behandelt Fragen und Antworten. [github_reads](github_reads.py) bündelt Abrufe und beachtet Wartezeiten. |
| Rechnerwechsel | [transfer](transfer.py) kontrolliert den Export und Import eines Arbeitsklons. |

## Ändern und prüfen

Im Wurzelverzeichnis des Quellpakets

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/docs.py --check
```

Ein neues Laufzeitmodul braucht einen Eintrag in `MODULES` in [setup_factory.py](setup_factory.py) und eine Zuordnung in diesem Wegweiser. Neue Dateien außerhalb der freigegebenen Pfade sind zum Schutz benachbarter Projekte standardmäßig ignoriert. Prüfe jede neue Datei einzeln, bevor du sie gezielt in Git aufnimmst.

Für die vollständige macOS-Prüfung gilt das [Prüfprotokoll](../docs/PRUEFUNG.md). Änderungen an der Architektur und den Quellen erfordern eine [Aktualisierung der Dokumentation](../docs/ARCHITEKTUR.md).
