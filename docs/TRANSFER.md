# Wie eine andere Sitzung übernimmt

Ein Handoff beantwortet drei Fragen. Was ist erledigt? Welche Entscheidung oder Prüfung fehlt? Wo liegt der letzte Arbeitsstand? Für die technischen Daten braucht der Leitstand keine Antwort des Modells. Die fachliche Einschätzung kann nur die Person oder Sitzung liefern, die den Auftrag bearbeitet hat.

## Was beobachtet der Leitstand?

| Im Hauptordner | Ergebnis |
|---|---|
| `./hf statistik` | Laufende Leitungen und Arbeiter, Rolle, CLI, Modell, Denkstufe, Zugang, Pane, Minuten seit Reservierung und vorhandene Messwerte |
| `./hf statistik --projekt Produkt --verlauf` | Zusätzlich beendete Arbeitersitzungen des Projekts mit zuletzt verfügbaren Zählern |
| `./hf statistik --codex-abo` | Bei aktivem Codex eine getrennte Auskunft zum angemeldeten Konto des Leitstands, soweit verfügbar |
| `./hf melden "$ID" --bestaetigt` | Schickt den aktuellen Auftragsstand einschließlich verfügbarer Zähler an die laufende Meta. Modellkosten möglich. |

Die Modellvermittlung zählt pro Sitzung Anfragen sowie vom Anbieter gemeldete Eingabe-, Ausgabe-, Cache- und gegebenenfalls Reasoning-Tokens. Der Zähler kann auch Nebenaufrufe der CLI enthalten. Er speichert dafür keine Gesprächsinhalte. Herdr liefert den Prozesszustand und eventuell weitere Zähler. Fehlende Werte bleiben unbekannt. Die aktive Projektleitung erhält nur Messwerte für ihr Projekt. Bei einer fachlichen Änderung, einem Abschluss oder einer Warnung gehen die aktuellen Zahlen mit. Ein neuer Tokenwert allein erzeugt keine weitere Nachricht an ein Modell.

Ein HTTP-Status 429 oder gemeldete Restwerte können auf ein knappes **API-Ratenlimit** hinweisen. Das kann ein kurzes Zeitfenster betreffen. Wie viel Geld, Kontext oder Abo-Laufzeit noch verfügbar ist, lässt sich daraus nicht ableiten. Die optionale Abfrage über [Codex App Server](https://developers.openai.com/codex/app-server/) betrifft den Host. Dieser Login wird keiner geschützten API-Sitzung zugerechnet. Ein für das Konto gemeldeter Reset ist ein Unix-Zeitstempel. Andere Abonnements und ein künftiges Vertragsende können wir daraus nicht erkennen.

### Fortsetzen, übergeben oder neu starten?

| Situation | Nächster Schritt |
|---|---|
| Der Leitstand wurde geschlossen, die ursprüngliche CLI ist noch bereit | `./hf fortsetzen "$ID" --text "Prüfe den Sonderfall." --bestaetigt` sendet nach erneuter Prüfung einen Hinweis in genau dieses Gespräch. |
| Eine Sitzung hat eine Frage, einen Werkzeugbedarf oder einen Abschluss gemeldet | `./hf leitstand --einmal` verarbeitet die eindeutige Rückmeldung. Beantworte die Frage, bevor du eine neue Sitzung freigibst. |
| Der Prozess ist unterbrochen | `./hf wiederanlauf "$ID"` zeigt die lokale Einschätzung. Erst bei eindeutigem Ende oder abgebrochenem Start mit `--bestaetigt` die Übergabe sichern. |
| Das Modell soll wechseln | Den Stand sichern, die Sitzung schließen und das Zielmodell mit einem neuen privaten Profil freigeben. |

Es gibt keine automatische Suche nach dem letzten Gespräch eines Benutzerkontos. Gesprächsdateien und Anmeldungen wechseln nicht zwischen Profilen. [Beispiel mit Arbeitsschritt und Zeitgrenze](ARBEITSABLAUF.md)

## Wann wird gesichert?

1. Schon bei der Reservierung einer Arbeitersitzung entstehen der technische Stand und `Produkt/factory/Handoffs/HF-XXXXXXXX.md`. Im selben lokalen Zweig `factory/stand` liegt der Auftragsverlauf unter `Auftraege/`.
2. Der laufende Leitstand wartet nach jedem Durchlauf standardmäßig 30 Sekunden. Nach 20 Minuten oder ab 85 Prozent eines bekannten Limits sichert er einen Zwischenstand. Dabei prüft er das Monatsbudget von Projekt und Rolle, das Ratenlimit des Anbieters und den belegten Kontext getrennt. Bei einer Abrechnungssperre sichert er den Stand ohne weiteren Modellaufruf. Die Zeitgrenze gilt auch ohne Zähler. Vorgaben stehen in [betrieb.json](../betrieb.json).
3. Der bestätigte Start mit `./hf` entspricht `./hf leitstand --bestaetigt --anfordern`. Der Leitstand bittet erreichbare Arbeiter bei einer Warnung höchstens einmal je Sitzung um eine fachliche Übergabe. Ohne `--anfordern` wird nur technisch gesichert. Eine blockierte oder unbekannte Sitzung bleibt reserviert.
4. Eine eindeutige Rückmeldung enthält Ergebnis, Frage oder nächsten Schritt. Der Leitstand prüft die Herdr-Zuordnung, beendet den zugehörigen geschützten Prozess und sichert den Abschluss. Eine Frage setzt den Auftrag auf `WARTET` und gibt die Lane frei. Nach `HANDOFF` oder `FERTIG` kann ein weiterhin aktiver Auftrag seine Lane behalten.

Die Datei enthält Ziel, Rolle, Modell, letzten Commit, geänderte Dateinamen, Rückmeldung und offene Punkte. Ungesicherte Quelldateien bleiben im privaten Arbeitsklon. Ein laufender Schreibvorgang kann den Zwischenstand überholen. Bei der Übernahme werden Commit, Dateiliste, Rolle und bei offener Arbeit der Fingerabdruck erneut verglichen. Ignorierte lokale Dateien sind keine verlässliche Übergabe.

### Wie bleibt eine Meldung trotz Zeilenumbruch eindeutig?

OpenCode kann rechts eine Statusspalte anzeigen. Die Modellvermittlung kann dafür im privaten Sitzungsordner genau eine vollständige Protokollzeile aus der fertigen Antwort speichern. Der Leitstand gleicht diese Zeile mit der sichtbaren Rückmeldung der gebundenen Herdr-Pane ab. Er übernimmt nur den vollständigen Inhalt ohne die Statusspalte. Diese Abgleichdatei ist kein Gesprächsarchiv und löst allein keinen Schritt aus. Die Programme selbst können im privaten Sitzungsprofil eigene Verläufe ablegen. Schütze den Arbeitsrechner und seine Backups entsprechend.

## Vor einem geplanten Wechsel

Verwende die echte Auftragskennung. Die Befehle mit und ohne Anforderung sind Alternativen.

```sh
ID=HF-0123ABCD
./hf handoff "$ID" --notiz "Die Ausgabe stimmt. Der Test für leere Namen fehlt."
./hf handoff "$ID" --anfordern --bestaetigt
./hf zeige "$ID"
```

Warte auf die Abschlussmeldung. Wenn die CLI schon abgebrochen ist, prüfe die Pane und den Arbeitsstand. Verwende nur nach tatsächlicher Klärung `./hf abmelden "$ID" --beendet --notiz "Letzten erfolgreichen Schritt beschreiben"`. Ein ungeklärtes Prozessende verhindert die Freigabe. Geänderte Übergabedateien oder ein abweichender Klon stoppen die Übernahme. Prüfe jede Abweichung. Ein neuer manueller Handoff sichert den dann vorliegenden Zustand.

### Wohin wechseln?

Vor einer Übernahme zeigt `./hf brief "$ID" --uebernehmen lokal` die geplante Sitzung ohne Start. Für die anderen Wege ersetze `lokal` durch `codex` oder `openai`. Beim anschließenden Start kannst du mit `--grund "Rollenbudget erreicht"` die Ursache nennen. Der Leitstand hält Ausgangsmodell, Freigabe und Anlass im Projektjournal fest. Die [Zugangsregeln](ZUGAENGE.md) gelten auch nach dem Wechsel.

Die folgenden Variablen stehen für gültige Modell-IDs. Konfiguriere nur die gewünschten Wege. `HF_LOKAL_PORT` bezeichnet einen schon bereitgestellten, vertrauenswürdigen Dienst an `127.0.0.1` mit `/v1/chat/completions`. Der Betreiber muss selbst sicherstellen, dass dieser Dienst lokal rechnet und nicht weiterleitet.

```sh
./hf ersatz --lokal "local/$LOKALE_MODELL_ID"
./hf ersatz --openai "openai/$OPENAI_MODELL_ID"
./hf ersatz --codex "$CODEX_MODELL_ID"
```

| Gewünschte Übernahme | Befehl für genau eine neue Sitzung |
|---|---|
| OpenCode mit lokalem Modell | `./hf sitzung "$ID" --uebernehmen lokal --grund "Rollenbudget erreicht" --bestaetigt` |
| OpenCode über die OpenAI-API | `./hf sitzung "$ID" --uebernehmen openai --bestaetigt` |
| Codex über die OpenAI-API | `./hf sitzung "$ID" --uebernehmen codex --bestaetigt` |

Codex und OpenCode mit OpenAI nutzen hier denselben konfigurierten API-Zugang. Ein Wechsel der CLI allein schafft kein zusätzliches Kontingent. Die Factory überträgt kein persönliches Abonnement, kopiert keine Login-Daten und wechselt nie automatisch zu einem kostenpflichtigen Anbieter. Ist ein Limit schon erreicht, bleibt die technische Sicherung nutzbar, auch wenn keine letzte Modellantwort mehr kommt.

Die Rolle bleibt gleich. Nach einer Frage erst antworten und den Auftrag erneut starten. Für eine Übernahme braucht es eine abgeschlossene Arbeitersitzung, die passende Übergabe sowie eine erfolgreiche Last- und Kollisionsprüfung. Die Entwicklung arbeitet im selben Klon weiter. Alle anderen Rollen erhalten eine frische Lesekopie. Das Sitzungsprofil ist immer neu. Die Entscheidung ändert die Standardrolle und das reguläre Modell für den nächsten Auftrag nicht.

Ein Wechsel zu Codex in der Entwicklung nutzt `workspace-write` und die Skills in `$HOME/.agents/skills/`. Prüfrollen arbeiten mit `read-only` und Skills im jeweiligen Prüfklon. Codex läuft mit `--no-daemon`, `--ask-for-approval never` und eingeschränktem Ordnerzugriff. OpenCode nutzt `build` für Entwicklung und `plan` für lesende Rollen. Die äußere Prozessgrenze gilt unabhängig davon.

Der nächste Brief enthält die Aufgabe, Regeln, Dateien, Grenzen und den letzten Handoff. Ältere Hinweise und Entscheidungen erhalten zusammen bis zu 12.000 UTF-8-Bytes. Bei Auslassungen kann der Leitstand gezielt mit `./hf zeige "$ID"` nachsehen.

## Mit Code auf einen zweiten Rechner wechseln

1. Stelle auf beiden Rechnern dieselbe Factory-Version bereit. Am Ziel denselben direkten Projektordner registrieren. Ausgangscommit, Projektname und gespeichertes Remote-Ziel müssen passen. Bei rein lokalen Projekten zählen Name und Ausgangscommit. Die neue Git-Identität darf abweichen.
2. Beende die Arbeitersitzung. Sichere gewünschte Änderungen eines aktiven Auftrags mit `./hf festhalten "$ID" "Stand vor Übergabe"`. Ein schon sauberer Klon braucht keinen weiteren Commit. Pausiere einen aktiven Auftrag mit `./hf pause "$ID"`. Eine offene Frage kann offen bleiben.
3. Exportiere den sauberen Arbeitsklon in einen neuen Ordner und übertrage diesen geschützt.

```sh
./hf export "$ID" ./Uebergabe
```

4. Importiere im Hauptordner des Ziels. Ersetze `Produkt` durch den tatsächlichen Projektnamen.

```sh
./hf import ./Uebergabe Produkt
./hf liste
```

Frühere Urteile bleiben als Verlauf lesbar. Die Klärung und die Werkzeugentscheidungen werden aus den Fragen rekonstruiert. Offene Nacharbeit, gesetztes Zeitlimit und bereits verbrauchte Sitzungszeit reisen mit. Das Ziel bestimmt die Rollenbesetzung neu. Sitzungsprofile, Paketfreigaben, private HTML-Ansichten, Reservierungen und Warteschlangeneinträge werden nicht übertragen. Stelle fehlende Laufzeiten am Ziel erneut bereit.

Die Übernahme prüft Hashwerte, Git-Objekte und Abstammung. Eine offene Frage bleibt offen. Sonst beginnt der Auftrag wieder in `BEREIT`. Frühere Autoren bleiben erhalten. Für neue Commits gilt die Identität des Zielprojekts. Nacharbeit und fachliche Notizen bleiben erhalten. Freigaben, laufende Sitzungen, Rohtext des ursprünglichen Issues und GitHub-Sendeverbindungen werden nicht übertragen. Eine übertragene Issue-URL kann beim nächsten Leitstandslauf wieder beobachtet werden. Offene Fragen beantwortest du lokal oder verbindest sie ausdrücklich erneut mit GitHub.

**Verwende nur vertrauenswürdige Pakete.** Die unverschlüsselte Übergabe enthält `ticket.json` und `history.bundle` mit der von HEAD erreichbaren Git-Historie einschließlich früher gelöschter Dateien. Prüfsummen erkennen Übertragungsfehler. Sie bestätigen den Absender nicht. Ignorierte Dateien, andere Branches, externe LFS-Inhalte und Submodul-Repositories sind nicht Teil des Bundles. Die zentrale Skill-Bibliothek ist je Hauptordner separat zu pflegen. Arbeite nach der Übergabe nur auf einem Rechner weiter. Es gibt keine rechnerübergreifende Sperre.
