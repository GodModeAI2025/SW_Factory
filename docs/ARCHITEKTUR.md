# Die Architektur der Herdr Factory

[Interaktive Systemkarte](https://godmodeai2025.github.io/SW_Factory/#architektur) · [Archify öffnen](https://godmodeai2025.github.io/SW_Factory/architektur/) · [Offline-Paket](https://godmodeai2025.github.io/SW_Factory/architektur/archify.zip) · [Alle Module](../src/README.md)

[Einen Auftrag in sieben Stationen nachvollziehen](https://godmodeai2025.github.io/SW_Factory/#auftrag) · [Die zugehörigen Befehle](ARBEITSABLAUF.md)

## Wie du die Karte liest

Wähle auf der Startseite einen Baustein. Violette Pfeile zeigen Eingänge, mintfarbene Pfeile Ausgänge. Die Liste daneben nennt für jede Verbindung, was übertragen wird. Mit den Pfeiltasten wechselst du den Baustein. Unter **Im Quellcode ansehen** findest du die passenden Zeilen in GitHub.

[![Die neun Bausteine und ihre direkten Verbindungen](architektur/factory.svg)](https://godmodeai2025.github.io/SW_Factory/#architektur)

Die Karte zeigt ausgewählte **Entscheidungen und Datenwege**. Die Pfeile bilden weder die zeitliche Reihenfolge aller Schritte noch sämtliche Python-Importe ab. Die Komponenten sind fachliche Bereiche der lokalen Factory. Sie laufen nicht alle als eigene Dienste.

| Wenn du wissen willst … | Folge diesem Weg |
|---|---|
| Wer darf etwas starten? | [Orchestratoren](https://godmodeai2025.github.io/SW_Factory/#baustein-leitung) schlagen vor. [Dein Terminal](https://godmodeai2025.github.io/SW_Factory/#baustein-start) übermittelt die Freigabe an den [Leitstand](https://godmodeai2025.github.io/SW_Factory/#baustein-leitstand). |
| Wie wird eine Regel verbindlich? | [Von der Recherche zur Entscheidung](ENTSCHEIDUNGEN.md) führt der Weg über den zuständigen Orchestrator, die QS der Meta und deine Freigabe. [Das interaktive Beispiel](https://godmodeai2025.github.io/SW_Factory/#adr) zeigt auch die Rückgabe. |
| Wer bezahlt Modellaufrufe? | [Zugangsregeln](ZUGAENGE.md) bestimmen API-Profil und Grenzen pro Projekt und Rolle. [Im Beispiel](https://godmodeai2025.github.io/SW_Factory/#zugang) kannst du das Rollenlimit erreichen und zwischen lokalem Modell und persönlicher Rückfrage wechseln. |
| Wie bleibt ein Projekt getrennt? | Die [Startprüfung](https://godmodeai2025.github.io/SW_Factory/#baustein-pruefung) prüft Konflikte und Rechnerlast. Erst dann erhält der Auftrag seine [Arbeitskopie](https://godmodeai2025.github.io/SW_Factory/#baustein-arbeit). Die Sitzung nutzt den freigegebenen [Modellzugang](https://godmodeai2025.github.io/SW_Factory/#baustein-modell). |
| Wo landen Antworten und Übergaben? | Der Leitstand ordnet Antworten aus [GitHub Issues](https://godmodeai2025.github.io/SW_Factory/#baustein-issues) zu und sichert den Stand im [Projektjournal](https://godmodeai2025.github.io/SW_Factory/#baustein-journal). |
| Wann entsteht der Patch? | Erst nach Test, positivem Review und [deiner Abnahme](https://godmodeai2025.github.io/SW_Factory/#baustein-abnahme) desselben Commits. |

### Was passiert beim Modellwechsel?

1. [Die Aufsicht](../src/supervision.py#L246-L269) unterscheidet knappe Budgets von einem gesperrten Zugang. Grundlage sind [die lokalen Zähler](../src/budget.py#L181-L200) und [erkannte Abrechnungsfehler des Anbieters](../src/meter.py#L31-L52).
2. Der Leitstand [ordnet den Stand dem Projekt zu](../src/board.py#L90-L97). Er prüft für die [Übernahme](../src/supervision.py#L177-L186) die gesicherte Arbeitskopie und ermittelt den [zulässigen Zugang der Rolle](../src/budget.py#L154-L172).
3. Für eine [persönliche Rückfrage](../src/supervision.py#L30-L54) erstellst du selbst eine Textvorlage. Die Factory startet dabei keine neue Modellsitzung.

**Beispiel.** Zwei Aufträge betreffen `export.py` im selben Repository. Selbst wenn genug RAM frei ist, muss der zweite warten. Betreffen sie unterschiedliche Dateien, prüft die Factory zusätzlich gemeinsame Ressourcen, die Projektbasis, freie Arbeitsplätze und die Last. Der Quellverweis zur Startprüfung zeigt die tatsächlichen Bedingungen.

In Archify öffnet ein Klick auf den Baustein die Quellen. **Erklären** zeigt die Aufgabe. Mit **Pfad** kannst du zum Beispiel den Weg von „Dein Terminal“ über den Leitstand zur Arbeitskopie verfolgen. **Link kopieren** teilt eine konkrete Ansicht. Für den Offline-Betrieb entpackst du das [Archiv](architektur/archify.zip) und öffnest `factory.html`. Für GitHub-Quellseiten brauchst du eine Verbindung.

## Was automatisch aktuell gehalten wird

Die Website zeigt 47 Quellstellen. Archify übernimmt drei je Baustein, insgesamt 27. Für 20 weitere Stellen liest `tools/docs.py` die Start- und Endzeilen der zugehörigen Python-Funktionen aus dem Syntaxbaum. Fehlende oder mehrdeutige Zuordnungen stoppen die Prüfung. Alle Links führen zum selben Git-Stand.

Die gepflegte Quelle ist [factory.json](architektur/factory.json). Sie enthält Bausteine, Erklärungen, Verbindungen und Quellverweise auf einen festen Git-Commit. Die Daten für den Ordner-Simulator stammen aus [rollen.json](../00-Skills/rollen.json). Die Zeit- und Limitwerte kommen aus [betrieb.json](../betrieb.json).

- [tools/docs.py](../tools/docs.py) erzeugt die GitHub-Grafik, das Titelbild und die Daten der Startseite. Die Website funktioniert ohne Serverprozess der Factory.
- [tools/archify.py](../tools/archify.py) ergänzt für den Export den [deutschen Katalog](../tools/archify-de/) und lässt Archify die Quellstellen, Darstellung und Browseransicht prüfen. Der Download enthält die originale HTML-Datei, die SVG-Version, Prüfsummen und Lizenzhinweise.
- [GitHub Actions](../.github/workflows/docs.yml) prüft Pull Requests und Änderungen auf `main`. Der Lauf hat nur Leserechte. Er meldet Änderungen an Modulen, Starter, Meta, Skills, ADRs, Git- oder Betriebsregeln und benennt die direkt betroffenen Bausteine. Auch das [vollständige Quellpaket](../src/README.md#vollständiges-quellpaket), das Archiv, die Vorschau, die Beispiele und lokale Verweise werden geprüft.
- [GitHub Pages](https://godmodeai2025.github.io/SW_Factory/) veröffentlicht den Ordner `docs/` aus `main`. Der Dokumentationstest gibt einen Befund ab. Er ändert keine Branch-Regeln und sperrt eine Veröffentlichung nicht selbstständig.

Die Prüfung erkennt abweichende Dateien und verschobene Belege. Ob ein Pfeil oder eine Erklärung fachlich noch stimmt, muss beim Review entschieden werden. Die Karte zeigt die ausgelieferte Konfiguration. Lokale Konten, Modelle, Arbeitsdaten und Handoffs werden nie für die Website abgefragt.

## Änderung prüfen

Im Quellpaket genügen Git und Python ab 3.10. Die lokale Prüfung benötigt weder eine Browserinstallation noch Zugangsdaten.

```sh
python3 -B tools/docs.py --check
python3 -B -m unittest discover -s tests -p test_documentation.py -v
```

Ein vollständiger Git-Klon kann mit `--require-history` auch die Belegrevision zwingend prüfen. Ein entpacktes Quellpaket ohne diesen Verlauf wird anhand der Prüfsummen kontrolliert.

**Nur das Erscheinungsbild geändert?** Für das Titelbild, die Vorschau und die eingebetteten Daten genügt `python3 -B tools/docs.py --write`, solange der geprüfte Archify-Export aktuell ist.

## Nach einer Codeänderung

1. Prüfe und committe die Quelländerungen zuerst in einem eigenen, dauerhaften Commit. Prüfe mit `git rev-parse HEAD` die volle Revision. Der Commit muss nach dem Zusammenführen über die verlinkte Repository-Adresse erreichbar bleiben.
2. Vergleiche die geänderten Dateien mit den Aufgaben und Beziehungen der Karte. Passe in [factory.json](architektur/factory.json) die Aussagen, Zeilenbereiche und `meta.repository.revision` an. Bei neuen Verbindungen oder Bausteinen gleiche auch `POSITIONS` und `WIRES` in [tools/docs.py](../tools/docs.py) ab. Prüfe das Handbuch und die Beispiele mit.
3. Erzeuge das Offline-Paket und die Webansichten neu. Dafür nutzt du einmalig die entpackte [Archify-Version 3.3.5](https://github.com/tt-a1i/archify/releases/tag/v3.3.5), Node.js ab 18 und Chrome oder Chromium. Für die Factory selbst bleibt dieser Schritt entbehrlich.
4. Öffne `docs/index.html` und das entpackte `factory.html`. Prüfe die Pfade zum Leitstand, die Übergaben und ein enges Display. Committe die geprüften Quellen und Exporte gemeinsam als Dokumentationsänderung. Bei einem Squash oder Rebase mit neuer Belegrevision erst die Karte aktualisieren.

```sh
python3 -B tools/docs.py --archify /pfad/zum/entpackten/archify
python3 -B tools/docs.py --check --require-history
python3 -B -m unittest discover -s tests -p test_documentation.py -v
```

Der Pfad zeigt auf den Ordner mit `skill-release.json` und `bin/`. Die verwendete [Release-Datei](https://github.com/tt-a1i/archify/releases/download/v3.3.5/archify.zip) hat den SHA-256-Wert `9bd02384334090925b39bd08475b08853969c123bd8d120e85eefcc11c903277`. `ARCHIFY_CHROME` legt bei Bedarf den Browserpfad fest. Der Build lädt keine Pakete nach.

## Einbettung und Lizenzen

Die Startseite lädt das große Archiv erst beim Öffnen der Archify-Ansicht. Der Browser prüft dessen SHA-256-Wert, entpackt den HTML-Eintrag und zeigt ihn in einem getrennten Frame. Im Frame zeigen geteilte Links auf die Website. Die Einbettung entfernt dort den automatischen Fokus eines Dialogs und stellt die Details auf schmalen Bildschirmen unter die Grafik. Im unveränderten Offline-Viewer ist für die vollständige Detailansicht ein breites Fenster sinnvoll. Das Offline-Original bleibt unverändert. Ohne Unterstützung für das Entpacken im Browser gibt es die SVG-Übersicht und den Download.

[Archify](https://github.com/tt-a1i/archify) stammt von tt-a1i und den im Paket genannten Mitwirkenden. Die Lizenz- und Urheberhinweise für den Viewer, seine Vorlagen und die eingebettete Schrift liegen im Download. Die deutsche Beschriftung der Factory und die Zuordnung zum Quellcode werden in diesem Repository gepflegt.
