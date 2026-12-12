# ADR-0001 · Getrennte Git-Verantwortung

Status · Ersetzt
Ersetzt durch · [ADR-0003](ADR-0003-projektjournal.md)
Datum · 2026-12-12
Geltung · Factory und registrierte Projekte

## Anlass

Benachbarte Projektordner können verschiedenen Personen und Organisationen gehören. Eine globale Identität könnte Änderungen dem falschen Konto zuordnen.

## Entscheidung

- Das lokale Factory-Git auf main enthält Steuerung, Skills, Entscheidungen und fachliche Stände. Nur einzeln ausgewählte Dateien aufnehmen. Keine Unterprojekte als Gitlinks, keine Zugangsdaten, keine globale Git-Konfiguration.
- Pro direktem, eigenständigem Projektordner gelten das registrierte origin oder die Kennzeichnung lokal, der eigene Autor und die eigene E-Mail. Ein GitHub-Login wird für jeden Zugriff einzeln geprüft. Ein Konto des falschen Projekts ist ein Abbruchgrund.
- Aufträge starten vom festgehaltenen lokalen HEAD. Neue lokale Repositories beginnen auf main. Vorhandene Standardzweige behalten ihren Namen. Kein direkter Arbeitsschritt auf main, master oder einem Quellzweig.
- Pro Auftrag ein separater Klon ohne Remote und ein Zweig ticket/HF-XXXXXXXX mit der echten Auftragskennung. Ein schreibender Arbeiter pro Auftrag. Zusammengehörige Änderungen gezielt stagen, mit sprechender Nachricht lokal committen. Kein erzwungener Wechsel, kein Umschreiben der Historie.
- Vor Test und Freigabe müssen Autor und Committer jedes neuen Commits zum Projektprofil passen. Bei Übernahme eines geprüften Git-Bundles behalten frühere Commits ihre Identitäten. Das Zielprofil gilt für alle folgenden Commits.
- Die Factory legt keine verknüpften Worktrees an. Bereits vorhandene zusätzliche Worktrees gehören ihrem Betreiber. Nicht als neue Quelle registrieren, verschieben oder entfernen.
- Der Test und die Abnahme gelten für genau einen Commit. Nur einen abgenommenen Patch weitergeben. Kein automatischer Push, Merge, Rebase oder Löschen von Arbeitsständen.

## Folgen und Prüfung

Die Trennung kostet Platz. Prüfe vor Freigabe mit git status, git branch --show-current, git remote und git config --local die Identität und den Umfang. Bei geänderter Basis neu planen. Unklare Änderungen erhalten und nach oben melden.
