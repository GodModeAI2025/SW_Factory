# Herdr Factory · Handbuch

[Startseite](https://godmodeai2025.github.io/SW_Factory/) · [Interaktive Systemkarte](https://godmodeai2025.github.io/SW_Factory/#architektur) · [Archify und Quellbelege](ARCHITEKTUR.md) · [Code-Wegweiser](../src/README.md)

**Mehrere Git-Projekte über eine einzige Anlaufstelle in Herdr steuern.** Du gibst der Meta ein Ziel. Die zuständige Projektleitung plant den Auftrag. Der Leitstand zeigt dir die vorgeschlagenen Schritte, prüft freie Kapazität und ordnet die Rückfragen zu. Die Rollen für Entwicklung, Test und Review arbeiten in eigenen Kopien. Am Ende erhältst du einen geprüften lokalen Patch.

[Ausprobieren](#schnellstart) · [Ordner und CLI](#wo-startet-die-cli) · [Rollen](#rollen-modelle-und-skills) · [Arbeitsablauf mit Fachrollen](ARBEITSABLAUF.md) · [GitHub](GITHUB.md) · [Modellwechsel](TRANSFER.md) · [Prüfprotokoll](PRUEFUNG.md) · [Quellen](QUELLEN.md)

> **Interaktives Beispiel** · Öffne nach dem Klonen [docs/index.html](index.html) lokal im Browser. Auf dem Mac geht das mit `open docs/index.html`. Ändere beide Projektnamen und wechsle zwischen den sechs Rollen. Du siehst jeweils den Startordner, das private HOME, die ausgewählten Skills und die Zugriffsgrenze. Das Beispiel läuft offline und liest keine Projekte aus.

## Schnellstart

Für die Demo genügen Git, Bash und Python ab 3.10. Führe die Befehle in einem normalen Ordner außerhalb anderer Git-Repositories aus.

```sh
git clone https://github.com/GodModeAI2025/SW_Factory.git
cd SW_Factory
./hf demo --wahl 1
```

Die Demo erstellt vorübergehende Git-Projekte. Ein Auftrag wartet auf die Reihenfolge eines Namens, während der zweite die Anleitung bearbeitet. Ein Test belegt den Fehler. Nach der Korrektur werden Übergabe, erneute Prüfung und Patch durchgespielt. `--wahl 1` ergibt „Ada Lovelace“, `--wahl 2` ergibt „Lovelace, Ada“. Git und Tests laufen wirklich. Die Modellarbeit ist simuliert. Die Demo zeigt am Schluss den Speicherort des Patches.

**Eigenen Arbeitsbereich anlegen.** Der folgende Aufruf lässt den heruntergeladenen Programmstand und deine lokale Factory getrennt. Wähle als Ziel den gemeinsamen Elternordner deiner Projekte. Er darf schon eigenständige Git-Projekte enthalten. Die Einrichtung lehnt ein fremdes Git im Hauptordner, eine verschachtelte Installation oder belegte Einrichtungsnamen ab.

```sh
./hf einrichten ../MeineProjekte
cd ../MeineProjekte
./hf doctor
./hf scan .
```

Der neue Hauptordner besitzt ein eigenes lokales Git ohne Veröffentlichungsziel. Der Starter kopiert Programm, Meta, Skills, Betriebsregeln und ADRs. Für einen geführten Dialog verwende im Paket `./hf einrichten` ohne Ziel. Auf dem Mac gibt es auch [Einrichten.command](../Einrichten.command) und [Demo starten.command](../Demo%20starten.command). Nutze für einen Wechsel von älteren zentralen Karteien einen neuen Hauptordner und bewahre die alte Installation auf. Es gibt keine automatische Migration.

### Was muss auf dem Rechner sein?

| Verwendung | Voraussetzung |
|---|---|
| Kern und Demo | Git, Bash, Python ≥ 3.10. Nur Python-Standardbibliothek. Fehlende Programme meldet der Starter. |
| Verwaltete Tests und KI-Sitzungen | macOS mit funktionsfähigem `sandbox-exec`, `vm_stat`, `iostat` sowie Python mit `os.waitid` und `WNOWAIT`. Der Prozessschutz ist verpflichtend. Unter Linux sind die lokale Verwaltung und die Demo nutzbar. |
| Arbeit in Herdr | Laufendes Herdr, OpenCode und Codex im Suchpfad. Die geprüften Versionen stehen im [Prüfprotokoll](PRUEFUNG.md). |
| Modellzugang | Konkrete Modell-IDs und bewusst eingerichtete API-Zugänge oder ein passender lokaler Modellserver. Ein bestehender CLI-Login allein reicht nicht. |
| GitHub-Issues | Optional `gh` mit gespeichertem Login für jedes verwendete Konto. Ohne GitHub sind lokale Fragen und Antworten möglich. |

Die Einrichtung verändert keine globale CLI-Konfiguration. Der Leitstand arbeitet im Vordergrund. Weder ein globaler Agentendienst noch ein Token-Optimierer wird installiert.

## Zwei Projekte in einem Hauptordner

**Rechnung** und **Kalender** sind frei gewählte Beispielnamen. Hier wird Rechnung neu als lokales Git angelegt. Kalender ist bereits ein Git-Projekt mit einem Commit und passendem `origin`. Ersetze den Autor, die Mailadresse und den Login durch die Projektdaten. Führe die folgenden Befehle im eingerichteten Hauptordner aus.

```sh
./hf projekt Rechnung --neu --lokal --autor "Anna Beispiel" --email anna@example.invalid
./hf projekt Kalender --autor "Ben Beispiel" --email ben@example.invalid --github LOGIN
./hf projekte
```

Ein vorhandenes Projekt ohne Remote registrierst du mit `--lokal` ohne `--neu`. Auch zwei vorhandene GitHub-Projekte können je einen eigenen Login, Autor und Eigentümer haben. Ein anderer Ordnername allein genügt bei gleichem Remote-Ziel nicht zur Entkopplung der Arbeitsplätze.

```text
MeineProjekte/
├── .git/                       lokales Git der Factory
├── hf                          dein Einstieg im Hauptordner
├── AGENTS.md                   Meta-Orchestrator
├── betrieb.json                Lastgrenzen und Intervalle
├── 00-Skills/
│   ├── rollen.json             Rolle → CLI → Modell → Skills
│   ├── github-prior-art/SKILL.md
│   ├── hf-entwicklung/SKILL.md
│   └── …
├── 01-ADRs/                    Entscheidungen und Vorlage
├── .herdr-factory/             Programm, lokale Profile und Leitstand
├── Rechnung/
│   ├── .git/                   Git von Anna
│   ├── factory/                Leitung und Journal von Rechnung
│   └── …                       Originalcode von Rechnung
└── Kalender/
    ├── .git/                   Git von Ben
    │   └── herdr-factory/      private Klone und Sitzungen von Kalender
    ├── factory/                Ansicht des lokalen Zweigs factory/stand
    │   ├── AGENTS.md           Projekt-Orchestrator von Kalender
    │   ├── ADRs/               Entscheidungen dieses Projekts
    │   ├── Pruefung/           Entwürfe und Rückgaben
    │   ├── Recherche/          Quellen und Bewertungen
    │   ├── Auftraege/          Entscheidungen und Prüfverlauf
    │   └── Handoffs/           gesicherter Stand pro Auftrag
    └── …                       Originalcode von Kalender
```

Die Registrierung reserviert im Projekt `factory/`, ergänzt bei Bedarf `.git/info/exclude` und erzeugt den unabhängigen lokalen Git-Zweig `factory/stand`. Ein schon belegter Pfad wird abgelehnt. Die Factory schaltet den Code-Zweig nicht um. Originaldateien, Git-Index, bestehende Remotes und die vorhandene lokale Benutzerkonfiguration bleiben erhalten.

## Wo startet die CLI?

Der **Startordner** ist beim Einstieg das Ergebnis von `pwd`. Das **HOME** ist der eigene Bereich der CLI für Einstellungen und Sitzungsdateien. Beides wird für die jeweilige Rolle festgelegt. Alle folgenden Pfade beginnen unter `MeineProjekte/`.

| Rolle | Startordner | Lesbarer Projektinhalt |
|---|---|---|
| Meta | `./` | Eigene `AGENTS.md` und übermittelte Übersichten |
| Projektleitung Kalender | `Kalender/factory/` | Eigenes Journal und zugestellte Meldungen |
| Entwicklung | `Kalender/.git/herdr-factory/HF-B2041E70/Kalender/` | Eigene Arbeitskopie, hier darf sie Code schreiben |
| Architektur, Test, Review | `Kalender/.git/herdr-factory/session-…/arbeit/Kalender/` | Jeweils frische Lesekopie des vorgesehenen Commits |

Bei zwei unabhängigen Aufträgen für dasselbe Projekt gibt es zwei gleichnamige Arbeitsordner. Die Kennung davor trennt beide.

```text
Kalender/.git/herdr-factory/
├── HF-B2041E70/Kalender/                         Arbeitskopie für Auftrag 1
├── HF-70AB21F2/Kalender/                         Arbeitskopie für Auftrag 2
└── session-hf-b2041e70-entwickler-436fac/
    ├── home/                                     HOME des ersten Entwicklers
    └── opencode/skills/                          genau seine zentral ausgewählten Skills
```

Jede weitere Sitzung hat ein eigenes `session-…/home/`. Bei der Meta liegt es unter `.herdr-factory/zustand/`, bei Projektrollen unter `Projekt/.git/herdr-factory/`. Das persönliche HOME, der Originalcode, Nachbarprojekte und die zentrale Bibliothek bleiben den Arbeitern gesperrt. Die Git-Verwaltung im Arbeitsklon ist für die CLI schreibgeschützt.

**Wie kommt ein Skill aus der Ebene darüber nach unten?** Der vertrauenswürdige Leitstand wählt ihn vor dem Start aus, prüft ihn und kopiert ihn in den Sitzungsbereich. OpenCode erhält einen eigenen `OPENCODE_CONFIG_DIR`. Codex liest `.agents/skills/` in der Lesekopie oder bei einer Übernahme der Entwicklung im privaten HOME. Der Startbrief enthält die Anweisungen. Es gibt keine Verknüpfung zurück auf `00-Skills/`. Projekteigene Regeln und Dateien innerhalb der Arbeitskopie bleiben zu prüfen.

## Rollen, Modelle und Skills

Die sechs Grundrollen sind vorgegeben. [Eigene Fachrollen und Pflichtprüfungen](ARBEITSABLAUF.md#wer-muss-mitarbeiten) kannst du vor der Auftragserstellung mit `./hf team --meta` für alle Projekte oder mit `./hf team --projekt Rechnung` für ein einzelnes Projekt festlegen.

Die zentrale [Rollenmatrix](../00-Skills/rollen.json) und die [Meta-Anweisung](../AGENTS.md) sind Teil des Factory-Gits.

| Rolle | Standardprogramm | Modell | Rollenskill |
|---|---|---|---|
| Meta | OpenCode · plan | Opus | [hf-meta](../00-Skills/hf-meta/SKILL.md) und [github-prior-art](../00-Skills/github-prior-art/SKILL.md) |
| Projektleitung | OpenCode · plan | Opus | [hf-orchestrator](../00-Skills/hf-orchestrator/SKILL.md) und [github-prior-art](../00-Skills/github-prior-art/SKILL.md) |
| Architektur | OpenCode · plan | Opus | [hf-architektur](../00-Skills/hf-architektur/SKILL.md) |
| Entwicklung | OpenCode · build | Sonnet | [hf-entwicklung](../00-Skills/hf-entwicklung/SKILL.md) |
| Test | Codex · read-only | gewählte Modell-ID | [hf-tests](../00-Skills/hf-tests/SKILL.md) |
| Review | Codex · read-only | gewählte Modell-ID | [hf-review](../00-Skills/hf-review/SKILL.md) |

Alle erhalten [hf-basis](../00-Skills/hf-basis/SKILL.md). Dateiendungen ergänzen Fachwissen für [Python](../00-Skills/hf-python/SKILL.md), [Swift](../00-Skills/hf-swift/SKILL.md) oder [Web](../00-Skills/hf-web/SKILL.md). Für einen neuen Skill legst du `00-Skills/meine-regel/SKILL.md` nach dem Vorbild eines vorhandenen Skills an. Ordne ihn in `rollen.json` zu oder wähle ihn gezielt mit `--skill meine-regel`. Keine Links, maximal 8 MiB je Skill. Nach einer Änderung prüfst du `./hf skills` und sicherst mit `./hf sichern`.

Die [Rollenmatrix](../00-Skills/rollen.json) gibt für die Entwicklung die Denkstufe `medium` vor, für alle anderen Rollen `high`. Bei Modellen ohne passende Stufe wähle `standard`. Lokale Modelle erhalten zunächst keine weitere Vorgabe. Der Modus `lokal` verwendet für alle Rollen das lokale OpenCode-Modell und behält die bisherigen Arbeitsrechte bei.

**Modelle eintragen.** Verwende die tatsächlich verfügbaren IDs. Die Variablen im Beispiel stehen für die Modellnamen ohne Anbieterpräfix. Die Anthropic-IDs müssen jeweils `opus` oder `sonnet` enthalten. Die Einrichtung speichert die Modellwahl lokal in Git.

```sh
./hf modelle --opus "anthropic/$OPUS_ID" --sonnet "anthropic/$SONNET_ID" --codex "$CODEX_ID"
./hf modelle --denkstufe entwickler=medium --denkstufe tester=high
./hf rollen
./hf skills
./hf doctor
./hf check
```

Stelle `HF_ANTHROPIC_API_KEY` und für Codex `HF_OPENAI_API_KEY` über deine geschützte Umgebung bereit. Der Leitstand und der vertrauenswürdige Starter in neuen Herdr-Panes müssen die benötigten Variablen sehen. Richte sie deshalb vor dem Herdr-Start ein. Trage Geheimnisse niemals in Git, Aufträge, Prompts oder Befehlsargumente ein. `doctor` prüft die Konfiguration ohne Modellaufruf. Ob ein Anbieter das Modell freigibt, zeigt erst eine echte Anfrage.

Die CLI erhält nur den Zugang zur lokalen Vermittlung ihrer eigenen Sitzung. Diese lässt genau den eingerichteten Modellweg zu. Direkter Netzwerkzugriff, GitHub und die Bedienung von Herdr bleiben den Modellprozessen versperrt. Die gewählte Modellanfrage kann Quelltext an den Anbieter übertragen und Kosten auslösen. Claude-Modelle laufen hier über OpenCode. Für persönliche Fragen bedienst du Claude Code oder Codex selbst.

### Zugänge und Grenzen prüfen

Für ein bereits registriertes Projekt namens Rechnung kannst du so ein Monatsbudget setzen und vor dem ersten Start die Zuteilung prüfen.

```sh
./hf zugang --projekt Rechnung --anfragen 120 --rolle entwickler=24 --ausgabe 4096 --bestaetigt
./hf zugang --projekt Rechnung
./hf doctor --projekt Rechnung
./hf meta --startinfo
./hf orchestrator Rechnung --startinfo
```

Die Zahlen sind ein Beispiel. Ohne eigene Vorgabe sind die lokalen Grenzen offen. Der Leitstand trennt gezählte API-Versuche, Ratenlimits und das unbekannte Anbieterguthaben. Im [Leitfaden zu Zugängen und Abrechnung](ZUGAENGE.md) findest du zwei getrennte Projekte, den lokalen Modus, persönliche Rückfragen, Abo-Guthaben und die Grenzen beim Anbieter.

## Vom Hauptordner aus steuern

Öffne im Hauptordner eine normale Herdr-Pane und rufe **`./hf`** auf. Nach deiner Bestätigung startet nur die Meta. Die aufrufende Pane bleibt als Leitstand geöffnet. Projektleitungen starten einzeln bei Bedarf. Du kannst zum Beispiel der Meta schreiben

> In Rechnung soll der Export auch leere Beträge korrekt behandeln. Nur export.py und test_export.py dürfen sich ändern. Plane die Schritte mit der Projektleitung. Lege mir vor der Umsetzung die offene Frage zur Rundung vor.

Die Meta schlägt einen Schritt vor. Bei vielen Aufträgen sieht die Meta zuerst offene Fragen mit Kennung und Antwortmöglichkeiten. Die Übersicht kennzeichnet ausgelassene Einträge. Im Leitstand stehen die konkreten Daten und ein Freigabecode. Prüfe beides. Gib dort `ja CODE` oder `nein CODE` mit dem angezeigten Code ein. Eine spätere Änderung des Auftrags kann den Vorschlag ungültig machen. Es gibt keine Ausführung von Shell-Text aus Modellmeldungen oder GitHub-Kommentaren.

| Gewünschte Aktion | Befehl in einer normalen Pane im Hauptordner |
|---|---|
| Überblick ohne Modellstart | `./hf meta` · `./hf liste` · `./hf orchestrator Rechnung` |
| Vorschläge ansehen und entscheiden | `./hf vorschlaege` · `./hf freigeben CODE` · `./hf ablehnen CODE` |
| Nur eine bestimmte Leitung starten | `./hf orchestrator Rechnung --bestaetigt` |
| Aktiven Auftrag an die Projektleitung geben | `./hf delegieren "$ID" --bestaetigt` |
| Stand an die laufende Meta melden | `./hf melden "$ID" --bestaetigt` |
| Einmal Sitzungen und verknüpfte Issues prüfen | `./hf leitstand --einmal` |
| Reservierungen ohne Modellstart prüfen | `./hf warteschlange` |
| Laufzeiten des Projekts erkennen | `./hf umgebung Rechnung` |
| Arbeit nach einer Unterbrechung einordnen | `./hf wiederanlauf` |
| Dauer des Auftrags prüfen | `./hf zeitlimit "$ID"` |
| Messwerte mit vergangenen Arbeitersitzungen | `./hf statistik --projekt Rechnung --verlauf` |

`Strg+C` beendet die Aufsicht im Vordergrund. Die Reservierungen bleiben erhalten. Bei einem erneuten `./hf` wird die vorhandene Meta berücksichtigt. Ein Login-Dialog, ein unbekannter Prozesszustand oder eine mehrdeutige Meldung kann eine Kontrolle der unteren Pane erfordern. Nur der eindeutig erkannte Codex-Einstieg `Open restricted` im vorgesehenen Ordner wird beim bestätigten Start automatisch gewählt. Es gibt keine automatische Vertrauensfreigabe.

### Was verhindert gegenseitige Störungen?

- **Zwei Arbeitsplätze pro Factory.** Je Auftrag arbeitet höchstens eine Sitzung. Leitungen brauchen keinen Arbeitsplatz. Der Leitstand prüft vor der Vergabe Dateipfade, übergeordnete Verzeichnisse, abweichende Schreibweisen, erkennbare Änderungen und gleiche Git-Ziele. Zwei voneinander unabhängige Aufträge dürfen parallel laufen.
- **Geteilte Dienste benennen.** Gib etwa `--ressource simulator` oder `--ressource port:8080` bei jedem betroffenen Auftrag an. Das sperrt die Ressource auch über Projektgrenzen hinweg. Verdeckte fachliche Abhängigkeiten und fremde Rechner erkennt die lokale Sperre nicht.
- **Last erneut messen.** [betrieb.json](../betrieb.json) verlangt mindestens 4 GiB geschätzte RAM-Reserve und 8 GiB freien Platz. Die Einminutenlast muss unter 0,9 je logischer CPU bleiben. Auf macOS gelten 200 MB/s und 8.000 Transfers/s als I/O-Grenzen. Fehlende Pflichtmesswerte blockieren den Start. Das sind anpassbare Startwerte. Sie garantieren keine künftige Leistung.

### Rückfragen und Übergaben

Eine eindeutige Rückfrage parkt den Auftrag in `WARTET` und gibt den Arbeitsplatz frei. `./hf antwort HF-0123ABCD-Q1 "Auf zwei Stellen runden"` beantwortet genau diese Frage. Eine gültige Antwort setzt den Auftrag auf `BEREIT`. Ein neuer Start braucht eine eigene Entscheidung.

Bei verknüpften Issues prüft der laufende Leitstand standardmäßig alle 120 Sekunden die Aktivität. Er meldet neue Hinweise an die zuständige Leitung und die Meta. Nur eine ausdrücklich zugelassene Person kann eine veröffentlichte Frage mit ihrer exakten Kennung beantworten. Widersprüche bleiben offen. [Anleitung für mehrere Konten, Veröffentlichung und Antworten](GITHUB.md) · [Abgeschlossener synthetischer Test](https://github.com/GodModeAI2025/SW_Factory/issues/1)

Die Aufsicht erhält Sitzungsdaten und verfügbare Tokenzahlen ohne Nachfrage beim Arbeiter. Bereits beim Start wird ein technischer Handoff gesichert. Nach 20 Minuten oder ab 85 Prozent eines bekannten Limitfensters beziehungsweise Kontextes fordert der normale Leitstand einen fachlichen Zwischenstand an. Ein API-Limit sagt nichts über das Vertragsende deines Abos. Erst nach geprüfter Freigabe der alten Sitzung darf eine andere CLI übernehmen. [Statistiken, Modellwechsel und Rechnerübergabe](TRANSFER.md)

## Ein Auftrag vom Ziel zum Patch

Dieses kurze Beispiel setzt ein bereits geklärtes Ziel und die Grundrollen voraus. Bei einem Vorschlag `NEU` aus der Leitung klärt die Factory nacheinander Ziel, Grenzen, Sonderfall und Abnahme. Für dieselben Fragen im direkten Aufruf ergänze `--klaeren`. Der [ausführliche Rundgang](ARBEITSABLAUF.md) zeigt auch die Warteschlange, Fachrollen, Laufzeiten, Zeitgrenze, Fortsetzung und Nacharbeit.

Im Hauptordner kannst du alle technischen Schritte auch selbst steuern. Dieses Beispiel setzt das registrierte Projekt Rechnung voraus. Die Ausgabe des ersten Befehls liefert die echte Kennung. Ersetze die Beispielkennung und später den vollständigen getesteten Commit.

```sh
./hf neu Rechnung "Leere Beträge" --ziel "Fehlende Beträge leer lassen und 0,00 erhalten" --datei export.py --datei test_export.py
ID=HF-0123ABCD
./hf check "$ID"
./hf start "$ID"
./hf brief "$ID" --rolle entwickler
./hf sitzung "$ID" --rolle entwickler --bestaetigt
```

`start` reserviert den Arbeitsplatz und erstellt den Klon. `sitzung` startet das Modell. Optional kann davor die Architektur in einer eigenen Sitzung planen. Warte auf die eindeutige Abschlussmeldung. Prüfe mit `./hf zeige "$ID"` den Stand und im angegebenen Klon die geänderten und neuen Dateien. Erst danach übernimmt der Leitstand die vereinbarte Auswahl in einen lokalen Arbeitscommit.

```sh
./hf festhalten "$ID" "Leere Beträge im Export behandeln"
./hf vergleich "$ID"
./hf test "$ID" -- python3 -B -m unittest -v test_export
./hf sitzung "$ID" --rolle reviewer --bestaetigt
```

Der gewählte Test läuft in einem frischen Klon ohne Modell oder Netz, höchstens 15 Minuten. Verwende vertrauenswürdige, offline ausführbare Befehle. Eine Testrolle mit `--rolle tester` kann zusätzlich untersuchen, welche Fälle fehlen. Ein erfolgreiches Kommando allein belegt keine vollständige Abdeckung. Warte das unabhängige Review ab und dokumentiere den tatsächlichen Befund. Gib nur bei positivem Ergebnis genau den getesteten Commit frei.

```sh
./hf zeige "$ID"
SHA="vollstaendige_getestete_commit_id"
./hf urteil "$ID" "$SHA" --von "Prüfinstanz" --befund "Tatsächlicher Befund" --ok
./hf abnehmen "$ID" "$SHA"
./hf patch "$ID" ./Ergebnis.patch
git -C Rechnung apply --check ../Ergebnis.patch
```

`apply --check` prüft nur die Anwendbarkeit. Du entscheidest über das Einspielen. Bei Mängeln verwende `--zurueck` beim Urteil. Für Nacharbeit nach erfolgreicher Prüfung führen `pause` und `start` zurück in die Bearbeitung. Eine geänderte Projektbasis erfordert einen neuen Auftrag. Die Factory führt keinen Projekt-Push, Merge oder Rebase aus.

## Git, Sicherung und Wiederanlauf

| Frage | Vorgehen |
|---|---|
| Was gehört in welches Git? | Die Factory auf `main` enthält gemeinsame Regeln und Programm. Jede Arbeitskopie besitzt `ticket/HF-XXXXXXXX` ohne Remote. Das Journal bleibt im jeweiligen Projekt auf `factory/stand`. Es gibt keine geteilten Worktrees. |
| Wo sehe ich das Journal? | `./hf journal Rechnung` prüft es. `git -C Rechnung log --oneline factory/stand` zeigt seine Historie. Kein Checkout des Journalzweigs im Codeordner. |
| Was kann ich wiederherstellen? | `./hf journal Rechnung --wiederherstellen` ergänzt fehlende Ansichtsdateien. Abweichende Inhalte werden nicht überschrieben. Nach bewusster Bearbeitung von `Rechnung/factory/AGENTS.md` verwende `./hf sichern --projekt Rechnung`. |
| Was bleibt privat? | Profile, Rohtexte, Sitzungsdaten und Zugänge gehören nicht ins gemeinsame Git. Ein Journal kann vertrauliche Entscheidungen enthalten. Veröffentliche es nur bewusst. Ein manuelles `git push --all` kann den Zweig mitnehmen. |
| Was tun bei einem Abbruch? | Mit `./hf wiederanlauf` zuerst die Zuordnung und den Stand prüfen. [Unterbrechung beurteilen](ARBEITSABLAUF.md#wie-geht-es-nach-einer-unterbrechung-weiter). Nur nach tatsächlichem Sitzungsende `./hf abmelden "$ID" --beendet --notiz "Stand und nächster Schritt"` verwenden. Eine beendete Leitung meldest du mit `./hf orchestrator Rechnung --beendet` oder `./hf meta --beendet` ab. |

Ein Journal ersetzt kein Backup der Arbeitsklone. Übertrage laufende Arbeit bewusst per [Export und Import](TRANSFER.md). Verwende nur vertrauenswürdige Projekte, Werkzeuge und Skills. Das macOS-Werkzeug für den Prozessschutz ist als veraltet gekennzeichnet. Bei fehlender Unterstützung gibt es keinen ungeschützten Ersatzstart. Die Einrichtung ist keine virtuelle Maschine.

## Weiterführende Dokumentation

- [Betriebskonzept](KONZEPT.md) und [Prüfprotokoll mit Testgrenzen](PRUEFUNG.md)
- [Entscheidungsvorlage](../01-ADRs/ADR-0000-vorlage.md), [Projektjournal und Git](../01-ADRs/ADR-0003-projektjournal.md), [Prozessgrenze](../01-ADRs/ADR-0004-prozessgrenze.md) und [Namensregeln, Kommentare, 300 Zeilen](../01-ADRs/ADR-0002-qualitaet.md)
- [Technische Quellen und Effizienzvergleich](QUELLEN.md) sowie [reproduzierbare lokale Messung](../tests/measure.py)

## Architekturentscheidungen und Recherche

[Vorhandene Lösungen prüfen, Entwurf einreichen und entscheiden](ENTSCHEIDUNGEN.md) · [Beispiel ausprobieren](https://godmodeai2025.github.io/SW_Factory/#adr)

Der laufende Leitstand meldet auch extern angelegte ADRs. `./hf adr` zeigt die Funde. Nach der QS durch die Meta entscheidest du über die konkrete Fassung. Eine Statuszeile oder `./hf sichern` ersetzt deine Freigabe nicht. Mit `./hf adr --aktiv` prüfst du den wirksamen Stand. Mit `./hf recherche --projekt Rechnung` siehst du Quellen und Bewertungen im Beispielprojekt.

Für maschinenlesbare Ausgaben nutze etwa `./hf --json liste`. Alle Befehle findest du mit `./hf --help`.
