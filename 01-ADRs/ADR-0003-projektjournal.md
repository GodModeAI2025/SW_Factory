# ADR-0003 · Getrennte Projektjournale und Arbeitszweige

Status · Angenommen
Datum · 2026-12-12
Geltung · Factory und registrierte Projekte
Ersetzt · ADR-0001

## Anlass

Jedes Projekt kann einen anderen Inhaber und ein eigenes Git-Konto haben. Eine zentrale Historie mit sämtlichen Übergaben verteilt Projektwissen zusammen mit der Software. Ein Wechsel des Code-Commits bei jeder Übergabe würde die Prüfbasis verändern.

## Entscheidung

- Das lokale Haupt-Git auf main enthält Meta, Steuerung, globale ADRs und Skills. Keine Projektordner, Zugangsdaten, Projektaufträge oder Übergaben aufnehmen.
- Pro eigenständigem direktem Projektordner gelten das registrierte origin oder die Kennzeichnung lokal, der eigene Autor und die eigene E-Mail. Den GitHub-Login vor jedem Zugriff prüfen. Keine globalen Kontowechsel.
- Jeder Projektleitung gehört ihr Ordner factory/ im Projekt. Die Factory hält darin AGENTS.md, Auftraege und Handoffs. Sie versioniert nur geprüfte Dateien auf dem separaten, lokal angelegten Zweig factory/stand. Dieser beginnt ohne Code-Historie. Keine Änderungen an Code-HEAD, Code-Index oder bestehenden Git-Konfigurationen. Die lokale Ausnahme in .git/info/exclude schützt die Ansicht bei üblichen Git-Aktionen.
- Den Journalzweig nie auschecken oder mit Code zusammenführen. Generierte Dateien nicht von Hand ändern. Keine automatischen Uploads. Vor einer Veröffentlichung alle betroffenen Zweige und deren Historie prüfen. Kein pauschales git push --all oder git push --mirror.
- Aufträge starten vom festgehaltenen lokalen Code-HEAD. Neue lokale Repositories beginnen auf main. Vorhandene Standardzweige behalten ihren Namen. Kein direkter Arbeitsschritt auf main, master oder einem Quellzweig.
- Pro Auftrag ein separater Klon ohne Remote und ein Zweig ticket/HF-XXXXXXXX mit der echten Auftragskennung. Ein schreibender Arbeiter pro Auftrag. Nur vereinbarte Dateien stagen und mit sprechender Nachricht lokal committen. Kein Umschreiben der Historie.
- Vor Test und Freigabe müssen Autor und Committer jedes neuen Commits zum Projektprofil passen. Bei Übernahme eines geprüften Git-Bundles behalten frühere Commits ihre Identitäten. Das Zielprofil gilt für alle folgenden Commits.
- Keine verknüpften Worktrees erzeugen. Fremde Worktrees weder registrieren noch ändern. Test, Prüfurteil und Abnahme gelten für genau einen Commit. Nur einen abgenommenen Patch weitergeben. Kein automatischer Push, Merge, Rebase oder Löschen von Arbeitsständen.

## Folgen und Prüfung

Die Trennung kostet Platz. Prüfe mit git status, git branch --show-current, git remote und git config --local die Identität und den Umfang. Im Quellprojekt zeigt git log factory/stand das Journal. Ein Git-Zweig ist keine Lesesperre. Geänderte Basis, unklare Zuordnung und fremde Änderungen erhalten und nach oben melden.
