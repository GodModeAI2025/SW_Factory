# Übergabe und Anbieterwechsel

## Weiterarbeiten in derselben Factory

Der Leitstand überwacht aktive Sitzungen. Er unterscheidet den Zustand der Herdr-Pane, messbaren Tokenverbrauch, die Auslastung eines Kontextfensters und das Kontingent des momentan angemeldeten Codex-Kontos. Ein unbekannter Wert bleibt unbekannt. Die Laufzeit ist die Zeit seit der lokalen Reservierung.

| Befehl | Nutzen |
|---|---|
| `./hf statistik` | Aktive Leitungen und Arbeiter mit Rolle, CLI, Modellwahl und Pane |
| `./hf statistik --projekt App-A --verlauf` | Zusätzlich beendete Arbeitersitzungen des Projekts mit zuletzt verfügbaren Zählern |
| `./hf statistik --codex-abo` | Bei aktiven Codex-Sitzungen zusätzlich das aktuelle ChatGPT-Kontingent und bei bekannter Thread-ID verfügbare Schätzungen |
| `./hf handoff "$ID"` | Technischen Zwischenstand sofort lokal sichern |
| `./hf handoff "$ID" --notiz "Testfall für leere Namen fehlt"` | Gesicherten Stand um eine fachliche Notiz ergänzen |
| `./hf handoff "$ID" --anfordern --bestaetigt` | Nach der Sicherung zusätzlich den Arbeiter um eine abschließende Übergabe bitten |

Schon bei Reservierung einer Arbeitersitzung entsteht `Handoffs/HF-XXXXXXXX.md`. Dort stehen Ziel, Rolle, Commit, geänderte Dateien, offener Arbeitsstand, letzte Entscheidung, Rückmeldung und fachliche Historie. Die Factory hält ungesicherte Änderungen im selben Arbeitsklon und vergleicht bei der Übernahme ihren Fingerabdruck. Der Handoff enthält keine Kopie dieser Änderungen. Ein Kontrollpunkt ist keine Garantie, dass gerade geschriebene Dateien konsistent sind.

### Wann fordert der Leitstand einen Wechsel an?

- Die Vorgaben stehen in [betrieb.json](betrieb.json). Der Leitstand prüft standardmäßig nach jedem Durchlauf im Abstand von 30 Sekunden. Nach 20 Minuten, ab 85 Prozent gemeldetem Verbrauch eines gültigen Kontingentfensters oder ab 85 Prozent belegtem Kontext sichert er einen Zwischenstand. Beide Prozentgrößen haben verschiedene Quellen. Auch ohne messbare Quoten greift die Zeitgrenze.
- Der normale Start mit `./hf` umfasst nach Bestätigung diese Aufsicht. Im expliziten Modus entspricht das `./hf leitstand --bestaetigt --anfordern --codex-abo`. Bei einem erreichbaren Arbeiter bittet er einmal je Sitzung um einen sicheren Haltepunkt. Bei gesperrtem oder unbekanntem Zustand sichert er nur technisch und meldet das Problem. Ein pauschaler Abo-Wechsel findet nicht statt.
- Der Arbeiter meldet Ergebnis, Rückfrage oder Übergabe in einer im Sitzungsbrief gekennzeichneten Zeile. Die Factory akzeptiert sie nur bei passendem Empfänger und ruhender, bereiter Sitzung. So können auch lesende Arbeiter einen Handoff liefern. Ein aktiver, unbekannter oder mehrdeutiger Zustand gibt keine Schreib-Lane zur Übernahme frei.
- Nach einem abrupten Abbruch die Pane kontrollieren. Erst nach tatsächlichem Stillstand mit `./hf abmelden "$ID" --beendet --notiz "Letzter sicherer Stand …"` abschließen. Hat sich danach die Arbeitskopie geändert, zuerst prüfen und einen neuen Zwischenstand mit `./hf handoff "$ID"` festhalten. Generierte Handoff-Dateien nicht von Hand bearbeiten.

### Ersatzmodell auswählen

Setze nur Modell-IDs ein, die du selbst in OpenCode eingerichtet und geprüft hast. Der Name „lokal“ ist deine Zuordnung. Prüfe den tatsächlichen Endpunkt und dessen Datenverarbeitung. Der Aufruf installiert keinen Modellserver und wechselt keinen Login.

```sh
./hf ersatz --lokal "$LOKALE_MODELL_ID" --openai "$OPENAI_MODELL_ID"
./hf sitzung "$ID" --uebernehmen lokal --bestaetigt
```

Wähle genau einen Weg. Für OpenAI über OpenCode verwende `--uebernehmen openai` mit einer ID in der Form `openai/Modell`. Für die Codex-CLI genügt `--uebernehmen codex`. Ohne explizite Vorgabe durch `./hf ersatz --codex "$CODEX_MODELL"` gilt die Codex-Kontovorgabe. Abrechnung und Freischaltung können je Anbieter unterschiedlich sein. Eine Auswahl garantiert kein zweites Abonnement.

Die Rolle bleibt erhalten. Der neue Brief trägt die ursprüngliche Aufgabe, aktuelle Grenzen und den letzten Zwischenstand. Ältere Hinweise und Entscheidungen erhalten zusammen bis zu 12.000 UTF-8-Bytes. Bei Auslassungen verweist der Brief auf die vollständige Kartei. Vor der Übernahme müssen die bisherige Beauftragung beendet, die Dateien unverändert und die Lastprüfung erfolgreich sein. Eine Rückfrage benötigt zuerst eine Antwort und eine erneute Reservierung.

Ein Entwickler mit Codex erhält beim ausdrücklichen Wechsel `workspace-write` und `on-request` im bisherigen Arbeitsklon. Der Brief enthält die ausgewählten Regeln und den Pfad zur separaten Skill-Kopie. Sie wird hier nicht in den bestehenden Arbeitsklon eingepflanzt. Die übrigen Codex-Rollen laufen in eigenen, lesenden Prüfklonen mit nativen Skills. OpenCode verwendet bei Übernahme der Entwicklung build, sonst plan in einem separaten Klon. Der Planmodus ist keine Betriebssystem-Sandbox. Die reguläre Rollenzuordnung bleibt unverändert.

### Herkunft der Messwerte

Herdr liefert den Prozesszustand und je nach Agent optionale Felder. Bei eindeutiger Sitzungs-ID und passendem Verzeichnis kann die Factory aus dem lokalen OpenCode-Sitzungseintrag ausschließlich numerische Verbrauchsspalten lesen. Bei geändertem Schema oder fehlender Bindung entfällt diese Quelle. Der Wert cost ist ein gemeldeter Kostenwert und kein Kontostand. Die Factory exportiert dafür keine Chatverläufe.

Die optionale Codex-Abfrage verwendet die lesenden App-Server-Methoden `account/rateLimits/read` und bei passender Thread-ID `account/usage/read`. Die Zahlen beziehen sich auf das aktuelle Konto der aufrufenden Umgebung. Die am weitesten ausgeschöpfte gültige Frist ist ausschlaggebend. reset ist, falls vorhanden, ein Unix-Zeitstempel. API-Guthaben und Kontingente anderer Anbieter werden daraus nicht berechnet. Es wird kein Guthaben zum Zurücksetzen verbraucht.

## Einen Auftrag auf einem zweiten Rechner fortsetzen

1. Stelle auf dem Zielrechner die Factory bereit. Registriere denselben direkten Projektordner. Ausgangscommit und gespeichertes Remote-Ziel müssen übereinstimmen. Die am Ziel registrierte Person darf eine andere sein. Für rein lokale Projekte zählen Projektname und Ausgangscommit.
2. Warte auf einen eindeutigen Abschluss oder bestätige das tatsächliche Ende einer unterbrochenen Sitzung. Sichere gewünschte Änderungen im Auftragsklon als lokalen Commit. Pausiere einen aktiven Auftrag mit `./hf pause "$ID"`. Eine offene Frage kann offen bleiben. Für den Export muss der Arbeitsklon bereits existieren.
3. Ersetze die Beispiel-ID und wähle einen neuen Ordner außerhalb der Projekte. Das Elternverzeichnis muss existieren.

```sh
./hf export HF-7A09C234 ./Uebergabe
```

4. Kopiere den vollständigen Ordner geschützt zum Zielrechner. Nutze das Beispiel im dortigen Hauptordner mit dem richtigen Projektnamen.

```sh
./hf import ./Uebergabe App-A
./hf liste
```

Die Übernahme prüft Hashwerte, Git-Objekte und Abstammung. Eine offene Frage bleibt offen. Sonst beginnt der Auftrag wieder in BEREIT. Offene Nacharbeit und Sitzungsnotizen bleiben erhalten. Die ursprüngliche Issue-URL bleibt gebunden. Der Leitstand kann bei passendem Profil die verknüpfte Diskussion wieder beobachten. Der Text des ursprünglichen GitHub-Issues, Anmeldungen, Sendeverbindungen und Freigaben werden nicht übertragen. Eine offene Frage kannst du lokal beantworten oder bewusst wieder mit GitHub verbinden. Bei einem neuen Absender prüfe zuvor, ob die Frage bereits veröffentlicht wurde.

**Nur eigene, vertrauenswürdige Pakete verwenden.** Die Übergabe enthält `ticket.json` und `history.bundle` mit der von HEAD erreichbaren Git-Historie, einschließlich früher gelöschter Dateien. Sie ist unverschlüsselt. Prüfsummen erkennen Übertragungsfehler, bestätigen aber keinen Absender. Ignorierte Dateien, andere Branches, externe LFS-Inhalte und Submodul-Repositories sind nicht Teil des Bundles. Die zentrale Skill-Bibliothek ist je Hauptordner separat zu pflegen. Arbeite nach der Übergabe nur auf einem Rechner weiter. Es gibt keine rechnerübergreifende Sperre.
