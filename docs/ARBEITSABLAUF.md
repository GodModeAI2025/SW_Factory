# Einen Auftrag vom Ziel bis zur Abnahme begleiten

[Interaktives Beispiel](https://godmodeai2025.github.io/SW_Factory/#auftrag) · [Einrichtung](README.md) · [GitHub](GITHUB.md) · [Zugänge](ZUGAENGE.md) · [Übergabe](TRANSFER.md)

Ein fehlender Betrag soll im Export leer bleiben. Ein tatsächlich erfasster Wert von 0,00 soll sichtbar sein. Diese Unterscheidung ist die fachliche Entscheidung, die später im Test wiederkehrt.

Alle Aufrufe erfolgen in einer normalen Herdr-Pane im Hauptordner. Die Beispiele setzen das registrierte Projekt `Rechnung` voraus. Übernimm die von deiner Factory angezeigten Kennungen. Die folgenden Abschnitte zeigen mögliche Entscheidungen. Führe nur die Schritte aus, die zum aktuellen Zustand passen. Modellstarts und Nachrichten an Modelle können Kosten verursachen.

## Wer muss mitarbeiten?

Vor dem Anlegen entscheidest du, ob eine Fachrolle mitprüfen muss. Als Beispiel ergänzen wir das Team um eine Person oder Sitzung für die Prüfung von Zahlenformaten. Die Pflicht erfüllt nur eine von der Factory gestartete und bestätigte Sitzung.

```sh
./hf team --projekt Rechnung --name zahlencheck --rolle reviewer --skill hf-python --pflicht --bestaetigt
./hf team --projekt Rechnung
```

Eine Fachrolle übernimmt Rechte, Modell, Denkstufe und Budget ihrer Basisrolle. Du kannst einen oder mehrere passende zentrale Skills hinzufügen. Die zulässigen Basisrollen sind `architekt`, `entwickler`, `tester` und `reviewer`. Ohne `--pflicht` ist die Rolle optional.

- `--projekt Rechnung` schreibt die Auswahl in `Rechnung/factory/Team.json` auf dem Projektzweig `factory/stand`.
- `--meta` legt eine gemeinsame Vorgabe in `00-Skills/rollen.json` fest. Wähle für die lokalen Ergänzungen andere Namen. Jede Ebene kann bis zu 16 Fachrollen definieren.
- `./hf team --projekt Rechnung --name zahlencheck --entfernen --bestaetigt` entfernt die Rolle für künftige Aufträge.

Beim Anlegen hält die Factory das Team, die ursprünglichen Rollen und Skill-Prüfsummen, die Git-Stände und erkannte Laufzeiten fest. Die Teamzuordnung des Auftrags bleibt bestehen. Jede **neue** Sitzung prüft die aktuellen Regeln und die tatsächliche Modellwahl erneut. In der Historie siehst du die jeweils verwendete Auswahl.

## Was genau soll sich ändern?

Ein Vorschlag `NEU` aus der Leitung beginnt nach Bestätigung mit vier Fragen. Direkt in der CLI wählst du dafür `--klaeren` bei `neu` oder `issue`. Ein vollständig formulierter direkter Auftrag kann ohne diese Option starten. Bis zur ersten Reservierung kannst du die Klärung mit `./hf klaeren "$ID"` nachholen.

```sh
./hf neu Rechnung "Leere Beträge" --ziel "Fehlende Beträge leer lassen und 0,00 erhalten" \
  --datei export.py --datei test_export.py --klaeren
ID=HF-A1830F10
./hf liste
```

Es gibt immer nur eine offene Frage. Jede enthält eine Empfehlung und ihren Grund. Für den Beispielauftrag wären folgende Antworten sinnvoll. Verwende jeweils die gerade angezeigte Fragekennung.

```sh
./hf antwort "$ID-Q1" "Bei fehlendem Betrag bleibt das Betragsfeld leer."
./hf antwort "$ID-Q2" "Nur Export und Tests ändern. Das Eingabeformat bleibt gleich."
./hf antwort "$ID-Q3" "Ein tatsächlicher Betrag von null erscheint als 0,00."
./hf antwort "$ID-Q4" "Ein Test prüft leeres Feld und 0,00 in derselben Exportdatei."
```

Die vierte Antwort setzt den Auftrag auf `BEREIT`. Ein verknüpftes Issue kann eine freigegebene Frage ebenfalls [eindeutig beantworten](GITHUB.md). Bei Unklarheit bleibt die Frage offen.

## Wann ist Platz?

```sh
./hf check "$ID"
./hf start "$ID"
```

Verwende bei einer belegten Datei, gemeinsamer Ressource oder hoher Rechnerlast statt des sofortigen Starts die Warteschlange.

```sh
./hf einreihen "$ID" --bestaetigt
./hf warteschlange
./hf warteschlange --bestaetigt
```

Die Vorschau zeigt Sperren. Die Bestätigung reserviert verfügbare Plätze. Der bestätigte laufende Leitstand prüft die eingereihten Aufträge in seinen nächsten Durchgängen erneut, auch nach einem Neustart. Er beginnt beim ältesten Eintrag und darf eine blockierte Arbeit überspringen, wenn ein anderer Auftrag unabhängig ist. Eine Reservierung startet kein Modell. Mit `./hf austragen "$ID"` ziehst du einen wartenden Eintrag zurück. Ein reservierter Auftrag ohne aktive Sitzung lässt sich mit `./hf pause "$ID"` freigeben.

### Optional die Arbeitszeit begrenzen

```sh
./hf zeitlimit "$ID" --minuten 45 --bestaetigt
./hf zeitlimit "$ID"
```

Die 45 Minuten gelten zusammen für alle verwalteten Arbeitersitzungen des Auftrags, einschließlich Startphase und Wartezeit im offenen Terminal. Leitungen, freie Wartezeiten zwischen Sitzungen und der separate Prüfbefehl zählen hier nicht. Ohne Vorgabe gibt es keine gemeinsame Grenze. Zwischen Sitzungen kannst du die Gesamtzeit ändern oder mit `--minuten 0 --bestaetigt` die Grenze aufheben. Verstrichene Sitzungszeit bleibt erfasst.

Der laufende Leitstand sichert in der Nähe der Grenze einen technischen Zwischenstand und kann mit entsprechender Freigabe um eine fachliche Übergabe bitten. Bei kurzen Fristen oder geschlossenem Leitstand kann dieses Zeitfenster entfallen. Die Sitzung sperrt bei Fristablauf neue Modellanfragen und beendet die eigene Prozessgruppe unabhängig vom Leitstand. Der nächste Durchgang sichert nach bestätigtem Ende den Arbeitsstand. Prüfe offene Dateien vor der Weiterarbeit. Es gibt keinen automatischen Commit. Verbleibende Zeit ist kein Messwert für Geld oder Tokens.

## Welche Werkzeuge fehlen?

```sh
./hf umgebung Rechnung
./hf umgebung Rechnung --pruefen
```

Die Vorschau liest am aktuellen Projekt-Commit Versionsangaben für Python, Node.js, Java und .NET aus bekannten Dateien im Stamm. Sie führt keine Projektdateien aus. `--pruefen` fragt die Programme im geschützten Basissuchpfad ab. Zahlenfolgen wie `3.12` bezeichnen einen Versionsanfang, Vergleiche wie `>=3.10,<4` einen Bereich. Komplexe Ausdrücke, fehlende Nachweise und Widersprüche brauchen eine eigene Prüfung. Die Erkennung allein blockiert keinen Auftrag.

Ein Arbeiter kann `WERKZEUG` mit Name, Version und Begründung melden. Der Leitstand beendet die Sitzung und parkt den Auftrag. Du kannst dieselbe Frage außerhalb einer laufenden Sitzung auch direkt anlegen.

```sh
./hf werkzeug "$ID" python 3.12 --grund "Die Tests brauchen diese Python-Version."
```

Du hast drei Möglichkeiten.

1. Ist die Version im geschützten Suchpfad vorhanden, antworte mit `./hf antwort "$FRAGE_ID" bereit`. Die Factory prüft die Version vor dem Start erneut.
2. Ist ein anderer fachlicher Weg möglich, verwende etwa `./hf antwort "$FRAGE_ID" "Alternative vorhandenen Offline-Test verwenden"`. Die Begründung geht an die nächste Sitzung.
3. Für eine eigenständige Laufzeit zeigt `./hf laufzeit "$ID"` den leeren privaten Zielordner und den erwarteten Programmpfad. Lege dort ausschließlich eine vertrauenswürdige, entpackte Distribution ohne persönliche Dateien ab. Nutze das zur Version passende `bin/python3`, `bin/node`, `bin/java` oder `dotnet`. Rufe die Vorschau erneut auf. Prüfe Herkunft und Inhalt vor der Bestätigung.

```sh
./hf laufzeit "$ID"
./hf laufzeit "$ID" --sha256 "$PRUEFSUMME" --bestaetigt
```

Setze `PRUEFSUMME` auf den vollständigen angezeigten SHA-256-Wert. Er erfasst den lokalen Verzeichnisinhalt. Er belegt keine Herstelleridentität. Die Bestätigung erlaubt die geschützte Versionsabfrage und beantwortet die Frage bei passender Version. Das Paket liegt in `Rechnung/.git/herdr-factory/laufzeiten/`. Nur der freigegebene Auftrag erhält schreibgeschützte Kopien je Sitzung und Prüflauf. Die Factory installiert nichts auf dem Rechner. Verweise nach außen, harte Links, geänderte Inhalte und zu große Pakete werden abgelehnt. Ein Paket darf höchstens 2 GiB und 50.000 Einträge umfassen. Prüfe vorab den freien Platz für weitere Kopien.

Wenn ein Paket zusätzliche Systemdienste oder Bibliotheken benötigt, kann die Prüfung scheitern. Die Ordner- und Netzgrenzen bleiben bestehen. Nach einer Antwort ist ein neuer Start nötig. Soll eine bereits vereinbarte Anforderung geändert werden, stelle die Werkzeugfrage für dasselbe Programm erneut.

## Wie weit ist die Arbeit?

```sh
./hf brief "$ID" --rolle entwickler
./hf sitzung "$ID" --rolle entwickler --bestaetigt
./hf statistik --projekt Rechnung --verlauf
./hf leitstand --einmal
```

Voraussetzung ist `AKTIV`. Schließe vorher verpflichtende Architekturbeiträge ab. Der Leitstand erkennt Planstände, ausgewählte Werkzeugarten und freiwillige Schrittangaben aus laufenden Antworten. Zur Fortschrittsanzeige speichert er Kategorien und Zahlen. Er empfiehlt keine Abnahme aufgrund einer Fortschrittsmeldung. Eine unbekannte Schrittzahl bleibt offen. Der Leitstand sendet keine zusätzliche Modellanfrage, um die Zahlen zu erfragen.

```sh
./hf fortsetzen "$ID" --text "Prüfe auch den Fall eines expliziten Nullbetrags." --bestaetigt
```

Damit erreichst du das **noch offene Gespräch** im selben Terminal, auch nach einem Neustart des Leitstands. Die Leitung kann den Schritt als `WEITER` vorschlagen. Sitzung, Auftrag, Budget, Modell, Zugriff, Regeln, Commit und Empfangsbereitschaft müssen passen. Bei vorliegendem Abschluss, unklarem Empfang oder fälliger Übergabe gibt es keine erneute Übermittlung. Ein beendeter Prozess bekommt keinen Zugriff auf die Gesprächsdateien einer früheren Sitzung.

## Wie geht es nach einer Unterbrechung weiter?

```sh
./hf wiederanlauf
./hf wiederanlauf "$ID"
./hf wiederanlauf "$ID" --bestaetigt
```

Der letzte Befehl ist für einen abgebrochenen Start oder eine nachweislich beendete Sitzung bestimmt. Er hält die Übergabe fest und lässt die Arbeitskopie erhalten. Bei einem unklaren Prozessende bleibt die Reservierung gesperrt. Prüfe die letzte Änderung und den neuen Brief. Eine neue Sitzung braucht eine neue Freigabe. Für den [Modellwechsel](TRANSFER.md) gibt es getrennte Wege. Für eine eigene Einschätzung über [Claude Code oder Codex](ZUGAENGE.md#persönlich-nachfragen) entscheidest du selbst über den Text und den persönlichen Login.

## Wann ist das Ergebnis abnahmefähig?

Nach dem Ende der Entwicklung prüfst du den Arbeitsklon und bestätigst die konkreten Änderungen. Für den Beispielauftrag mit Pflichtrolle `zahlencheck` folgt dieser Ablauf.

```sh
./hf festhalten "$ID" "Fehlende Beträge von Nullbeträgen unterscheiden"
./hf vergleich "$ID"
./hf test "$ID" -- python3 -B -m unittest -v test_export
./hf sitzung "$ID" --rolle zahlencheck --bestaetigt
```

`vergleich` zeigt den Link zu einer privaten HTML-Datei unter `Rechnung/.git/herdr-factory/ansichten/`. Die Ansicht zeigt die geänderten Zeilen des sauberen Arbeitscommits neben der Basis. Sie kann vertraulichen Code enthalten. Prüfe den vollständigen Commit und gesondert die angezeigten Ausnahmen, etwa Binärdateien. Frühere Ansichten sind Momentaufnahmen.

Warte die bestätigte Rückmeldung ab. Die Fachrolle kann Befunde empfehlen. Das verbindliche Urteil erfasst der Leitstand nach unabhängiger Prüfung. Ein Beispiel für eine Rückgabe am getesteten Commit, dessen vollständige ID du als `SHA` einsetzt, ist

```sh
./hf urteil "$ID" "$SHA" --von "Prüfung" --befund "Nullbetrag fehlt im Test" \
  --muss "Test für einen tatsächlich erfassten Nullbetrag ergänzen" \
  --hinweis "Beispieldaten deutlicher benennen" --zurueck
```

| Befund | Wirkung |
|---|---|
| `--muss` | Das Ziel ist verfehlt. Nacharbeit ist erforderlich. |
| `--soll` | Eine erforderliche Verbesserung steht noch aus. Auch dieser Befund blockiert die Abnahme. |
| `--hinweis` | Eine optionale Verbesserung. Sie allein blockiert die Abnahme nicht. |

Bis zu acht einzelne Befunde sind möglich. Wiederhole die entsprechende Option. Muss und Soll gehen in den nächsten Brief. Nach zwei Rückgaben fragt die Factory nach einer menschlichen Entscheidung. Eine Antwort gibt die Nacharbeit frei. Für das korrigierte Ergebnis brauchst du einen **neuen Commit**, einen erfolgreichen Test und ein neues Urteil. Pflichtbeiträge aus Entwicklung, Test und Review müssen zur aktuellen Runde passen. Test- und Reviewrollen müssen genau den vorgelegten Commit geprüft haben. Manuelles Abmelden erfüllt keine Pflichtrolle.

Erst nach positiver Prüfung setzt du `SHA` auf die vollständige, neu getestete Commit-ID und führst die Abnahme separat aus.

```sh
./hf urteil "$ID" "$SHA" --von "Prüfung" --befund "Leer und 0,00 getrennt belegt" --ok
./hf abnehmen "$ID" "$SHA"
./hf patch "$ID" ./Ergebnis.patch
git -C Rechnung apply --check ../Ergebnis.patch
```

Die Abnahme verändert den Code-Zweig des Ausgangsprojekts nicht. Übernahme und Veröffentlichung bleiben eigene Entscheidungen. Die vollständigen Auftragsdaten zeigt `./hf --json zeige "$ID"`. Bewahre diese Daten im vorgesehenen Projektbereich auf.
