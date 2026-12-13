# Prüfprotokoll der Herdr Factory

Stand 13. Dezember 2026 · Lokale macOS-Prüfung mit synthetischen Projekten. Prüfziel sind eine benutzbare Factory, getrennte Verantwortungsbereiche und ein nachvollziehbarer Patch. Eine produktive Herdr-Sitzung mit kostenpflichtigem Modell ist als eigene Abnahme offen.

## Zwei aufeinanderfolgende Konzeptprüfungen

Nach den Änderungen an ADR-Freigabe und Recherche wurde dieselbe Fassung des [Betriebskonzepts](KONZEPT.md) in zwei getrennten Durchgängen geprüft. Beide Durchgänge blieben ohne weiteren festgestellten Widerspruch. Es handelt sich um zwei Eigenprüfungen desselben Bearbeiters.

SHA-256 von `KONZEPT.md`

```text
79cb95eb631e490620f1305ef1113ad85ed508e7773068e82c8ddb35f00496b8
```

| Durchgang | Prüfweg | Ergebnis |
|---|---|---|
| 1 · Vom Start bis zur Abnahme | Meta im Hauptordner, Projektleitung im eigenen Journal, Auswahl der Skills, getrennte Arbeitskopien, Kapazität, Git-Autor, Modellzugang, Rückmeldung und Freigabe | Nur der Leitstand darf eine Beauftragung umsetzen. Der eingeschränkte Ordnerdialog setzt ein passendes Ziel voraus. Ein eigener Modellabschluss, ein Issue-Text oder eine Leitungsnachricht kann keine zusätzlichen Rechte vergeben. Der getestete und der abgenommene Commit müssen übereinstimmen. |
| 2 · Vom Fehler zurück zum letzten gesicherten Stand | Belegter Ordner, geändertes Remote, Journalabweichung, parallele Lane, hohe I/O-Last, fremde Pane, abgeschnittene Meldung, widersprüchliche Antwort und ausfallendes Modell | Ein unklarer Zustand lässt die betreffende Freigabe offen. Die vorige Sitzung muss ihre Schreibmöglichkeit abgeben. Ein anderer Anbieter bekommt ein frisches Profil. Das Journal bleibt im Projekt. Die letzte technische Sicherung ist ohne weitere Modellantwort lesbar. |

Die Prüfungen gelten für die in [ADR-0003](../01-ADRs/ADR-0003-projektjournal.md), [ADR-0004](../01-ADRs/ADR-0004-prozessgrenze.md) und [ADR-0005](../01-ADRs/ADR-0005-modellzugang.md) festgelegten Grenzen. Die ersetzte ADR-0001 bleibt als Entscheidungsverlauf sichtbar.

## Was wird ausgeführt?

Die vollständige Suite umfasst 360 Tests in 46 Testmodulen. Für die Zählung sind die beiden optionalen Gruppen für native CLIs und macOS-Prozessschutz aktiviert.

| Bereich | Tests | Beispiele |
|---|---:|---|
| Git, Installation, Identität, Last und Journal | 72 | Getrennte Git-Regeln, Autor pro Projekt, unabhängige Klone, Pfadkonflikte, I/O, vorhandener Index, Journalwiederherstellung, fremde Referenzen, geschützte Umgebung für Git |
| Arbeitsablauf, Störungen und Übertragung | 43 | Erst scheiternder Test, geänderter Stand, Review, Abnahme, Patch, Übernahme mit neuer Prüfung |
| Herdr, Leitstand und bestätigte Vorschläge | 49 | Ziel und Terminal, Textausgabe, Codex-Ordnerdialog, Seitenleiste, falscher Kanal, veralteter Vorschlag, Rückfrage |
| Skills und echte Modellprogramme | 29 | Rollenauswahl, Kopien der Skills, lokale Testantworten über vier Modellwege |
| Prozessgrenze, Start, Netz und Ende | 22 | Nachbarordner, Links, privates HOME, gesperrtes Git, feste Modellroute, Abbruch, eigene Prozessgruppe |
| GitHub-Schnittstelle | 23 | Login, Zeilenenden, Berechtigungen, Mehrdeutigkeit, Seitennavigation, ETags, Wartezeiten |
| Statistik, Handoff und Effizienz | 17 | Messwerte, längere Verläufe, Wiederaufnahme, begrenzte Übersicht, keine zusätzliche Modellnachricht bei bloßer Zähleränderung |
| Modellzugang und Budget | 29 | Budgetnamen aus bestehenden Profilen, Projekt- und Rollengrenzen, parallele Anfragen, Denkstufe, Zugangswechsel, lokale Modelle und persönliche Übergabe |
| Architekturentscheidungen und Recherche | 16 | QS, Freigabe und Rückgabe, Projektgrenzen, Funde und Änderungen, Abruf und Lizenzbeleg, getrennte Berichte |
| Dokumentation | 16 | Links, Film, Rollen, ADR-Beispiel, Takt, Modulliste, Quellbelege, Versionsbindung, Archify-Download und veraltete Ausgaben |
| Auftragsklärung, Team, Vergleich und kompletter Beispielauftrag | 14 | Vier Entscheidungen, Pflichtrollen, Nacharbeit am neuen Commit, lokaler Vergleich und prüfbarer Patch |
| Warteschlange, Fortschritt und Zeitlimit | 19 | Wartende Aufträge, unterbrochene Prozesse, Aufgabenschritte und gemeinsame Zeitgrenze |
| Laufzeitprüfung und Paketierung | 11 | Geprüfte Programmversionen, private Kopien und Versionspakete |
| **Gesamt** | **360** | Die folgenden praktischen Kontrollen sind zusätzliche Nachweise. |

Im Paketverzeichnis auf einem geeigneten Mac mit den installierten CLIs

```sh
./hf doctor
./hf rollen
./hf skills
HF_GUARD_TEST=1 HF_NATIVE_TEST=1 python3 -B -m unittest discover -s tests -v
./hf demo --wahl 1
./hf demo --wahl 2
python3 -B tests/measure.py
```

Ohne die beiden Umgebungsvariablen werden native Gruppen ausgelassen. In einer äußeren Sandbox können Prozessstarts und lokale Test-Sockets blockiert sein. In diesem Fall ist die betreffende Prüfung offen. Niemals den Prozessschutz der Factory für einen Produktivstart abschalten.

## Praktische Kontrollen

### Git und Bedienung

- Temporärer Hauptordner mit Leerzeichen, zwei vorhandene Git-Projekte mit verschiedenen fiktiven Autoren, Logins und Remotes sowie ein neues lokales Projekt. Einrichtungsdialog, echte macOS-Lastmessung, lokale Commits, geschützter Test und `git apply --check` für beide Patches. Die Original-HEADs, Remotes und Arbeitsstände blieben erhalten.
- Vorgemerkte Dateien im Projektindex überstanden die Journalsicherung. Der Journalzweig enthält nur die vorgesehene Ansicht. Die Arbeitskopien erhielten den tatsächlichen Projektnamen, einen Auftragszweig ohne Remote und eigene Git-Objekte.
- In der nachgestellten Herdr-Steuerung startet anfangs nur die Meta. Die erste Delegation öffnet die richtige Projektleitung. Eine Überlast oder eine belegte Ressource blockiert die Beauftragung. Die Ersatzwege `codex`, `openai` und `lokal` erhalten die letzte Rolle. Für die Entwicklung bleibt derselbe Arbeitsklon verfügbar.
- Eine lange Übersicht mit 35 synthetischen Aufträgen priorisiert offene Fragen. Die Leitung erhält die Fragekennung, die Optionen und nach der Entscheidung die zugehörige Antwort. Große ältere Texte dürfen die aktuelle Frage nicht verdrängen. Keine Wiederholung allein aufgrund neuer Tokenwerte.

### Vom Beispiel bis zum Patch

Im [Beispieltest](../tests/test_journey.py) legt der Leitstand einen Auftrag mit vier Fragen und einer verpflichtenden Fachrolle an. Nach der Reservierung folgt eine Werkzeugfrage. Eine bestätigte Alternative führt zur nächsten Sitzung. Die erste Prüfung findet einen fehlenden Test für 0,00. Der zweite Arbeitscommit ergänzt diesen Fall. Der frühere Pflichtbeitrag reicht für den neuen Commit nicht. Nach einem neuen Beitrag und positivem Urteil prüft Git den erzeugten Patch gegen den unveränderten Code-Zweig. Herdr und Modellantworten sind simuliert. Mit aktiviertem macOS-Prozessschutz laufen beide Python-Prüfbefehle tatsächlich in eigenen Kopien.

Ein separates, selbst erstelltes Versionsprogramm prüft das Lesen und Ausführen einer zugelassenen Laufzeitkopie. Der Testprozess darf weder das Original lesen noch in die Kopie schreiben. Diese Kontrolle bestätigt keine beliebige Java-, Python-, Node.js- oder .NET-Distribution. Die Fristprüfung nutzt einen eigens gestarteten lokalen Prozess. Als Betriebsszenarien werden hohe I/O-Last, blockierte Aufträge und unklarer Empfang geprüft.

### Modellzugang und Budget

- Bei 28 parallelen Versuchen ließ die Vermittlung genau sechs für die Entwicklung zu. Der Projektzähler erlaubte danach drei weitere für die Architektur. Frühere Anfragen zählten nach einer Regeländerung weiter. Ein alter Sitzungszugang blieb auch nach Rückkehr zur vorherigen Konfiguration ungültig.
- In einer frischen Installation mit zwei verschiedenen API-Profilen meldete die Diagnose den fehlenden Schlüssel des zweiten Projekts. Das erste Profil blieb getrennt. Im Modus `lokal` funktionierte die Konfigurationsprüfung für alle Rollen ohne API-Schlüssel. Die Cloud-Meta erhielt keine vorgemerkte Meldung über ein inzwischen lokales Projekt.
- Eine persönliche Frage erreichte in der Simulation weder die Meta noch GitHub. Eine Leitungsantwort blieb gesperrt. Nach der geprüften Entscheidung erschien im nächsten Arbeitsauftrag nur die Antwort.
- Synthetische Abrechnungsfehler sperrten weitere Versuche der betroffenen Sitzung. Bei HTTP 429 unterschied der Test das erreichte Anthropic-Monatslimit anhand des strukturierten Fehlercodes von einem gewöhnlichen Ratenlimit. Die Übergabe gelang auch ohne eine weitere Modellantwort.

### Terminal und Modellzugang

- **Echte Herdr-CLI an einer Testgegenstelle.** Das installierte Schema wurde geprüft. Die echte CLI las Text und erhielt eine Bestätigung für die richtige synthetische Pane über einen temporären lokalen Socket. Der Test benutzte keinen laufenden Herdr-Server und keine bestehende Benutzersitzung.
- **Echte OpenCode- und Codex-Prozesse auf dem Mac.** Leere Profile und ein isolierter Testdienst lieferten synthetische Daten für Codex Responses sowie OpenCode mit Anthropic, OpenAI und lokalem Chatmodell. Die Programme verarbeiteten vollständige gestreamte Antworten. Die Skill-Erkennung wurde in allen sechs Rollen geprüft. Ein erfolgreicher Abruf beweist keine Befolgung der Regeln durch ein Modell.
- **Terminaldarstellung.** Die echte Codex-Oberfläche zeigte den eingeschränkten Dialog bei 56, 72 und 130 Spalten. Die OpenCode-Oberfläche stellte eine Meldung bei 72 Spalten umgebrochen und bei 130 Spalten neben einer Statusspalte dar. Abgleich gegen den vollständigen Protokollsatz, ohne die Statusspalte zu übernehmen. Veränderte, unvollständige und doppelte Meldungen sind eigene Fehlerfälle.
- **Dateien und Netzwerk.** Echte Prozesse und Kindprozesse wurden mit Testdateien geprüft. Lesbare eigene Dateien, gesperrte Fremddateien und Links, keine Änderung an der Git-Verwaltung, keine Verbindung zu einem zweiten lokalen Port. Keine Behauptung vollständiger Sicherheit für beliebigen feindlichen Code.

- **Gleichzeitiger Start und Stopp.** Bei der Prüfung blieb zunächst vereinzelt ein gerade gestarteter Unterprozess übrig. Die Factory blockierte die Freigabe. Sie wiederholt das Stoppsignal jetzt kurz, solange die Kennung der eigenen Gruppe reserviert ist. Nach der Freigabe der Kennung prüft sie ausschließlich, ob die Gruppe verschwunden ist. In einer gesonderten Serie endeten 250 von 250 lokalen Testgruppen vollständig. Bei unklarem Ende bleibt die Sperre bestehen.

### Architekturentscheidungen und Recherche

- [Mit zwei getrennten Testprojekten](../tests/test_adr.py) wurden der Weg vom Arbeiter über die Meta zum Menschen, eine Rückgabe mit anschließender Neuvorlage und die Verteilung an die passenden Rollen geprüft. Ein Statuswechsel per Hand, eine fremde Projektleitung, ein veränderter Fund und ein übernommenes Journal erteilen keine Freigabe. Die Tests verwenden echte Git-Repositories und nachgestellte Herdr-Antworten.
- [Die Recherchetests](../tests/test_prior_art.py) prüfen Freigabe vor der Anfrage, Verzicht auf Anmeldedaten und Weiterleitungen, Projekttrennung, fehlende Lizenzen und Abweichungen zwischen Datei und Git-Kennung. Der zusätzliche öffentliche Lesetest fand sechs Treffer für „herdr factory“. Der Einzelabruf lieferte den [damaligen Stand der Factory](https://github.com/GodModeAI2025/SW_Factory/commit/37ec6dcd00cac00733ab27410efb8ddcae647ced) mit passender MIT-Datei. Der Lesetest bewertet keine fremden Codebestände.
- Das [ADR-Beispiel](https://godmodeai2025.github.io/SW_Factory/#adr) wurde in elf Browserbreiten von 320 bis 1440 Pixeln auf beide Entscheidungen, Zurücksetzen, Tastaturbedienung und zusätzliche Netzaufrufe geprüft.

### GitHub

Im [öffentlichen synthetischen Issue](https://github.com/GodModeAI2025/SW_Factory/issues/1) wurde eine fiktive Farbreihenfolge erfragt und mit einer autorisierten Antwort geklärt. Der lokale Auftrag wechselte von `WARTET` zu `BEREIT`. Ein weiterer Durchlauf erzeugte keine zweite Entscheidung. Bei unveränderten Daten bestätigte GitHub die drei bedingten Abrufe für Identität, Issue und Kommentare mit Status 304. Die Prüfung hinterließ genau eine Rückfrage und eine Antwort. Das Issue wurde geschlossen.

Der Live-Test verwendete ein einziges GitHub-Konto. Die Prüfung verschiedener Anmeldungen, fremder Antworten und widersprüchlicher Kommentare erfolgte mit lokalen Testantworten. Es wurde kein privates Projekt veröffentlicht.

### Oberfläche und Paket

Für den [Film](https://godmodeai2025.github.io/SW_Factory/#film) prüfte Chrome die Wiedergabe mit Bild und Tonspur, alle neun Kapitelsprünge und das Schließen per Taste oder Klick. Beim ersten Seitenaufruf blieb die MP4-Datei ungeladen. Der Direktlink öffnete den Player ohne automatischen Start. Die Tests für kleine Bildschirme liefen in simulierten Browserfenstern.

Die [interaktive Erklärung](https://godmodeai2025.github.io/SW_Factory/) wurde offline in Chromium bei 25 Breiten von 320 bis 1.920 Pixeln geprüft. Dazu gehörten alle neun Bausteine und ihre 47 Quellverweise, Pfeiltasten und Direktlinks, zwölf Kombinationen von Projekt und Rolle mit Denkstufe, alle drei Zugangswege, die sieben Stationen des Auftrags mit Vor-, Zurück- und Pfeiltasten, das Erreichen und Zurücksetzen des Rollenlimits, umbenannte Ordner, ungeeignete Eingaben, der Text beim Kopieren und horizontale Überläufe. Die Prüfung kontrolliert den an die Zwischenablage übergebenen Text mit einer Testfunktion.

Archify prüfte 27 Quellstellen. Das Erzeugungsprogramm der Website ermittelte 20 weitere aus den Python-Funktionen. Die Prüfung kontrolliert die Verweise auf den in der [Karte](architektur/factory.json) genannten Git-Stand sowie die Darstellung im Browser. Der lokale Webtest öffnete den deutschen Viewer aus dem Archiv, prüfte die Quelllinks am Leitstand und lud das Projektjournal über einen geteilten Direktlink. Die Dokumentationstests erkennen geänderte Module und Regeln, abweichende Erklärungen, fehlende oder ungültige Zeilen und eine veraltete Vorschau. Die inhaltliche Bewertung der Architektur bleibt Teil des Reviews. [Prüfung wiederholen](ARCHITEKTUR.md)

Für die Auslieferung werden die versionierten Pfade aller Commits geprüft. Der ZIP-Inhalt samt Ausführungsrechten wird byteweise mit dem Git-Stand verglichen. Die lokale Einrichtung im entpackten Paket muss denselben Git-Baum ergeben und darf kein Remote anlegen. Das Bundle wird mit `git bundle verify` geprüft, neu geklont und mit `git fsck --full` kontrolliert. Beide Demo-Entscheidungen und die vollständige Testsuite laufen auch aus der entpackten Fassung. Alle versionierten Textdateien im Git-Baum bleiben bei höchstens 300 Zeilen. Das separate Archify-Archiv enthält die unveränderten, maschinell erzeugten HTML- und SVG-Exporte des Drittwerkzeugs samt Lizenztexten.

## Was bleibt für die Live-Abnahme?

Geprüfte Umgebung mit Python 3.15.2, Git 2.54.0, Herdr 0.9.1 mit Protokoll 22, OpenCode 1.18.9, Codex CLI 0.160.1 und GitHub CLI 2.101.0. Linux-Lastwerte wurden mit Testdaten geprüft. Die automatische Freigabeprüfung der Testumgebung lehnte den Start eines isolierten Herdr-Servers ab. Aus der getrennten Prüfung von CLI, Prozessschutz und Testdienst folgt keine vollständige Live-Abnahme.

Für die erste produktionsnahe Probe ist ein unkritisches eigenes Testprojekt sinnvoll. Die folgenden Schritte können Modellkosten verursachen.

1. Im eingerichteten Hauptordner `./hf doctor` und `./hf check` prüfen. Modell-IDs und Zugänge müssen im richtigen Herdr-Startprofil bereitstehen.
2. In Herdr `./hf` starten. Nur die Meta darf neu erscheinen. Einen kleinen Auftrag mit einer Datei vorschlagen lassen. Erst nach Freigabe die passende Projektleitung und eine Arbeitersitzung beauftragen.
3. Eine fachliche Frage abwarten. Die Kennung muss zur Arbeit gehören. In `./hf statistik` den Zustand und im betreffenden Projekt den Handoff kontrollieren. Eine Antwort darf noch kein neues Modell starten.
4. Eine Übernahme erst nach abgeschlossenem Prozess veranlassen. Den echten Test, ein unabhängiges Urteil und die menschliche Abnahme auf denselben Commit beziehen. Den lokalen Patch vor dem Einspielen prüfen.

Reale Abrechnung, tatsächliche Kontingente, ein laufender Anbieterwechsel, das Verhalten auf einem zweiten physischen Rechner und eine unabhängige Sicherheitsprüfung bleiben offen. [Quellen und Messbedingungen](QUELLEN.md) erläutern die gewählten Grenzen.
