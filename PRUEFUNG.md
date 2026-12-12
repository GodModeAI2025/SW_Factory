# Prüfprotokoll · 12. Dezember 2026

**Umfang** · Lokale Factory auf macOS, Neuinstallation, getrennte Git-Profile, echte Git-Arbeitsklone und Patches, Rückkanal mit simulierten Diensten sowie native Erkennung der zentralen Skills. Keine Freigabe für unbeaufsichtigte externe Veröffentlichungen.

## Zwei aufeinanderfolgende Konzeptprüfungen

Nach der Klärung von Hauptordner, Git, Leitstand, Übergaben und ADRs habe ich den erweiterten [Entwurf](KONZEPT.md) in zwei getrennten Durchgängen selbst geprüft. Beide Durchgänge beziehen sich auf SHA-256 `51ef5ee0442ed920731bb39bdfab4bc4f70b113d2a8a48acfba3d0c82150d561`. In beiden fand ich keinen weiteren inneren Widerspruch. Das sind zwei Prüfungen durch denselben Bearbeiter. Die frühere Fassung ohne Factory-Git wurde dadurch abgelöst.

| Runde | Geprüfte Frage | Ergebnis |
|---|---|---|
| 1 · Bedienung und Datenhaltung | Vertragen sich lokales Haupt-Git, getrennte Projekte, Rollen, Leitstand, Skills und Worktrees? | Die Registrierung legt nur die Definition an. Der sichtbare Leitstand ist kein zusätzlicher Modellagent. Kein Projekt startet beim ersten Meta-Start. Branch, Identität und Dateigrenzen sind pro Auftrag gebunden. |
| 2 · Störungen und Zustandswechsel | Was geschieht bei Überlast, Kollision, vertauschter Pane, erschöpftem Kontingent oder widersprüchlichem Kommentar? | Kein Arbeitsstart bei fehlenden Reserven. Ohne eindeutige Rückmeldung bleibt die Sitzung reserviert. Eine technische Sicherung ist auch bei blockierter Sitzung vorgesehen. Ein fachlicher Entschluss kann einen Auftrag bereitstellen. Test und Abnahme bleiben eigene Schritte. |

## Ausführbare Prüfung

| Prüfbereich | Tests | Beispiele |
|---|---:|---|
| Auftragsablauf | 22 | Git-Änderungen, Frage und Antwort, erneute Prüfung, Abnahme, Patch, Übertragung |
| Projektprofile und Klone | 24 | Git-Identitäten, falsche Remote-Ziele, Zweige, Symlinks und fremde Klone |
| Rollen und Skills | 11 | Zuordnung, Ressourcen, falsche Rollen und Namen, vollständige Modell-IDs |
| Native Skill-Erkennung | 6 | OpenCode für Meta, Projektleitung, Architektur und Entwicklung. Codex für Test und Review |
| Einrichtung | 6 | Dialog, Kollisionen, verschachtelte Repositories, keine Übernahme privater Nebendateien |
| GitHub-Schnittstelle | 19 | Kontobindung, unveränderter Rohtext, eindeutige Antwort, Pagination und Konflikte |
| Herdr | 16 | Installiertes Schema, Ziel, Parameter, Bestätigungen und Rückkanal |
| Git-Übertragung | 12 | Integrität, Historie, geschützte Ziele und abweichende Basis |
| Factory-Git, ADRs und Ressourcen | 18 | Zweig, Commit-Autoren, Projektbindung, getrennter Index, Dateigröße, Dateinamen, übergreifende Lanes und Messwerte |
| Leitstand | 9 | Delegation, Rückfragen, Handoff, Anbieterwechsel, spätere Kommentaränderungen |
| Störfälle | 9 | Unklarer Empfang, Wiederanlauf, schmutziger Klon, parallele Belegung und lange Historie |
| Übernahme und Statistik | 6 | Begrenzter Verbrauch, Thread-Bindung, abgeschlossene Sitzungen, Autoren und fehlende Skills |
| **Gesamt** | **158** | Mit aktivierten nativen Tests |

Im Programmpaket mit Python ab 3.10, Git und den drei Modell- und Terminalprogrammen ausführbar.

```sh
./hf doctor
./hf rollen
./hf skills
HF_NATIVE_TEST=1 python3 -B -m unittest discover -s tests -v
./hf demo --wahl 1
./hf demo --wahl 2
```

Die sechs nativen Prüfungen verwenden isolierte, leere Profile. Sie lesen die tatsächlichen Skill-Inventare über OpenCode debug skill und Codex debug prompt-input. Sie belegen die Erkennung im geprüften Profil. Ohne HF_NATIVE_TEST=1 werden sie ausgelassen. Die übrigen Tests verwenden für die Lastprüfung reproduzierbare Messwerte und für externe Dialoge lokale Testantworten.

## Zusätzliche praktische Kontrollen

- **Getrennte Projekte.** In einem temporären Hauptordner wurden zwei vorhandene Git-Testprojekte mit unterschiedlichen Autoren, Logins und GitHub-Zielen registriert und ein drittes lokales Projekt angelegt. Mit echten Messwerten, lokalen Commits, Testprozessen und git apply --check waren beide Patches anwendbar. Die Quellstände blieben unverändert. Kein echtes Konto und kein echter Projektordner waren beteiligt.
- **Interaktiver Start.** Der reguläre Starter wurde in einem temporären Terminal mit zwei registrierten Testprojekten und simulierten Herdr-Antworten ausgeführt. Bei 1,47 Last je CPU hielt er vor dem Start an. Unter der unveränderten Grenze von 0,9 bestätigte der Test genau eine Meta, keine gestartete Projektleitung und den aktiven Vordergrundprozess.
- **Übergabe.** Nachgestellte Arbeiter konnten eine Frage an Projektleitung und Meta melden. Ein wiederholter Durchlauf erzeugte keine doppelte Meldung. Die Ersatzwege Codex, OpenAI und lokal wurden im simulierten Herdr-Ablauf gegen denselben Arbeitsklon getestet. Manuelle Änderungen am Handoff oder Arbeitsstand blockierten die ungeprüfte Übernahme.
- **Messquellen.** Die echte macOS-Lastmessung erfasste unter anderem 7,2 MB/s und 372 Transfers/s in einem Intervall. Das sind Momentwerte. Die numerischen Spalten der OpenCode-Installation wurden in einer leeren Datenbank überprüft. Die Codex-Schnittstellen wurden mit dem lokal erzeugten Protokollschema abgeglichen und gegen einen Testprozess geprüft. Kein Konto wurde abgefragt.
- **Auslieferung.** Die Dateien und Ausführungsrechte des entpackten ZIP werden mit dem Git-Stand verglichen. Das Git-Bundle wird verifiziert, in ein neues Verzeichnis geklont und mit git fsck geprüft. Die Dateigrenze von 300 Zeilen wird für alle ausgelieferten Textdateien kontrolliert.

## Grenzen des Nachweises

Geprüft mit Python 3.15.2, Git 2.54.0, Herdr 0.9.1 mit Protokoll 22, OpenCode 1.18.9, Codex CLI 0.160.1 und GitHub CLI 2.101.0. Die Umgebung sperrte den privaten Unix-Socket. Die automatische Freigabeprüfung lehnte die Ausnahme für einen isolierten Herdr-Server ab. Die gesonderte lesende macOS-Lastmessung wurde zugelassen.

Echte Herdr-Panes mit laufenden Modellen, Kontingentdaten eines angemeldeten Kontos, ein realer Anbieterwechsel, GitHub-Kommentare und ein physischer zweiter Rechner wurden nicht live getestet. Linux-Messwerte wurden anhand von Testdaten geprüft. Die Factory kann keine Leistungen eines Nutzungsplans garantieren und kontrolliert keine parallel außerhalb der Factory ausgeführten Programme.
