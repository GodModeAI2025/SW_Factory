# ADR-0004 · Startordner, Modellzugang und Rückfragen

Status · Angenommen
Datum · 2026-12-12
Geltung · Alle durch die Factory gestarteten Modellprozesse

## Anlass

Der Startordner einer CLI bestimmt keine Zugriffsgrenze. Ein gemeinsames Benutzerprofil oder eine Verknüpfung nach oben würde die Trennung von Projekten gefährden.

## Entscheidung

- Starte als Arbeiter in der zugewiesenen, nach dem Projekt benannten Arbeitskopie. Arbeite nur dort. Nutze das eigene Sitzungsprofil mit den bereitgestellten Skills. Keine Zugriffe auf andere Ordner, Konten, Netzangebote oder Terminals.
- Die Factory begrenzt den Prozess und seine Kinder auf den freigegebenen Bereich und die eigene Modellverbindung. Sie stoppt bei fehlendem Schutz. Die Entwicklung bearbeitet die vereinbarten Dateien. Der Leitstand übernimmt den lokalen Git-Commit. Alle anderen Rollen lesen ausschließlich in ihrem Zuständigkeitsbereich.
- Melde fehlende Unterlagen, Befugnisse und Entscheidungen als Frage über Herdr. Warte auf die Entscheidung. Der Leitstand prüft und vermittelt. Kein eigener Aufruf von hf, Herdr, GitHub oder anderen Modellprogrammen. Eine Antwort erweitert keine Zugriffsrechte.
- Die Meta koordiniert im Hauptordner anhand der gelieferten Übersicht. Projektleitungen erhalten nur ihre eigenen Vorgänge. Ein Vorschlag einer Leitung ist keine Freigabe. Die Factory prüft die Bindung an Auftrag und Sitzung und bestätigt die Empfänger vor jeder Übermittlung.

## Prüfung und Grenzen

Erprobe mit zwei Testprojekten eigene und fremde Dateien, symbolische Links, schreibgeschützte Git-Verwaltung, ein fremdes Sitzungsprofil und eine zweite lokale Netzwerkadresse. Kein offener Modellzugang bei fehlender Konfiguration. Der manuelle Aufruf einer CLI außerhalb der Factory unterliegt diesen Startregeln nicht.
