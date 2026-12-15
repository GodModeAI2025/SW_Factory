[![Herdr Factory · Viele Projekte. Ein Leitstand.](docs/assets/cover.svg)](https://godmodeai2025.github.io/SW_Factory/)

# Herdr Factory

Steuere **OpenCode und Codex über Herdr**. Du gibst ein Ziel vor und entscheidest über Vorschläge. Jedes Projekt behält sein Git, seinen Autor und seine Übergaben. Die Factory startet beim bestätigten Aufruf nur den Meta-Orchestrator. Weitere Sitzungen kommen bei Bedarf hinzu.

**[Film ansehen · 1:04](https://godmodeai2025.github.io/SW_Factory/#film)** · [Interaktive Startseite](https://godmodeai2025.github.io/SW_Factory/) · [Systemkarte in Archify](https://godmodeai2025.github.io/SW_Factory/architektur/) · [Handbuch](docs/README.md) · [Prüfprotokoll](docs/PRUEFUNG.md) · [ZIP von main](https://github.com/GodModeAI2025/SW_Factory/archive/refs/heads/main.zip)

## Lokal ausprobieren

Für die Demo genügen Git, Bash und Python ab 3.10. Wähle einen Ordner außerhalb anderer Git-Repositories.

```sh
git clone https://github.com/GodModeAI2025/SW_Factory.git
cd SW_Factory
./hf demo --wahl 1
```

Die Demo simuliert die Modellarbeit. Git, Tests und die Prüfung des Patches laufen in temporären Projekten. Auf dem Mac geht das auch per Doppelklick auf **Demo starten.command**.

## So hängt die Factory zusammen

[![Der Leitstand nimmt Freigaben, Vorschläge und Antworten entgegen. Er veranlasst die Startprüfung, hält Übergaben fest und bereitet die Abnahme vor.](docs/architektur/factory.svg)](https://godmodeai2025.github.io/SW_Factory/#architektur)

[**Bausteine anklicken und Quellcode ansehen**](https://godmodeai2025.github.io/SW_Factory/#architektur) · [Zwei Projekte und sechs Rollen ausprobieren](https://godmodeai2025.github.io/SW_Factory/#ordner) · [Archify offline laden](https://godmodeai2025.github.io/SW_Factory/architektur/archify.zip)

1. **Planen.** Die Meta behält den Überblick. Die Projektleitung koordiniert einen konkreten Auftrag. Im Leitstand bestätigst du einen Vorschlag mit `ja CODE` oder verwirfst ihn mit `nein CODE`.
2. **Prüfen.** Vor dem Start prüft die Factory Dateien, Ressourcen, CPU, Speicher und I/O. Der Leitstand zeigt dir auch Modell, Denkstufe, Budgetname und verbleibende Anfragen. Maximal zwei Aufträge laufen parallel.
3. **Arbeiten.** Jede Arbeits-CLI erhält eine isolierte Kopie, ein privates HOME und die ausgewählten Skills. Rückfragen und Übergaben bleiben im jeweiligen Projekt unter `factory/` auf dem lokalen Zweig `factory/stand`.
4. **Abnehmen.** Test, unabhängiges Urteil und deine Abnahme müssen denselben Commit betreffen. Anschließend kannst du einen Patch erzeugen. Das Einspielen und Veröffentlichen bleiben eigene Schritte.

[**Einen Auftrag in sieben Schritten begleiten**](https://godmodeai2025.github.io/SW_Factory/#auftrag) · [Alle Befehle zum Beispiel](docs/ARBEITSABLAUF.md)

Der Leitstand klärt neue Aufträge der Leitung mit vier einzelnen Fragen. Er zeigt fehlende Pflichtrollen, wartet auf freie Arbeitsplätze und meldet den beobachteten Arbeitsschritt. Du kannst eine Laufzeit freigeben, ein Zeitlimit setzen und Änderungen vor der Abnahme nebeneinander prüfen. Offene Muss- oder Soll-Befunde gehen zur Nacharbeit. Nach zwei Rückgaben entscheidest du, wie es weitergeht.

## Wie aus einem Vorschlag eine Regel wird

Meta und Projektleitung vergleichen mit [github-prior-art](00-Skills/github-prior-art/SKILL.md) zuerst vorhandene Lösungen. Eine öffentliche GitHub-Recherche braucht deine Bestätigung. Sie läuft im Leitstand. Die Modellprozesse behalten ihre Zugriffsgrenzen.

Meldet die Entwicklung eine neue Architekturentscheidung, prüft die Meta Alternativen, Folgen und Nachweise. Du kannst sie freigeben oder mit Begründung zurückgeben. Der laufende Leitstand meldet auch separat angelegte ADR-Dateien. Mit `./hf adr --aktiv` siehst du die geltenden Regeln für die Factory und jedes Projekt.

[**Beide Entscheidungen ausprobieren**](https://godmodeai2025.github.io/SW_Factory/#adr) · [Vorlage](01-ADRs/ADR-0000-vorlage.md) · [Ablauf, Recherche und Befehle](docs/ENTSCHEIDUNGEN.md)

## Für eigene Projekte einrichten

```sh
./hf einrichten ../MeineProjekte
cd ../MeineProjekte
./hf doctor
./hf scan .
```

Für eine geführte Einrichtung im Paket genügen `./hf einrichten` oder **Einrichten.command**. Der neue Hauptordner bekommt ein eigenes lokales Factory-Git. Darin kannst du Projekte mit verschiedenen Konten als direkte Unterordner verwalten.

Geschützte Modellstarts brauchen **macOS**, einen funktionierenden Prozessschutz, Herdr, OpenCode, Codex und konfigurierte Modellzugänge. Cloud-APIs können Kosten verursachen. Opus und Sonnet laufen über OpenCode. Für GitHub Issues benötigst du zusätzlich `gh`. [Einrichtung, Modelle und erste Sitzung](docs/README.md)

## Wer bezahlt den Auftrag?

Du kannst pro Projekt einen eigenen API-Zugang wählen und die Zahl der Anfragen pro Monat und Rolle begrenzen. Die Meta hat ein eigenes Budget. Im lokalen Modellmodus laufen alle Rollen über deinen Modellserver. Die Cloud-Meta erhält dann keine Meldungen aus diesem Projekt.

Für eine persönliche Rückfrage kannst du eine geprüfte Textvorlage selbst in Claude Code oder Codex verwenden. Die Factory übernimmt keine persönlichen Logins. Manche Abos bieten separates Guthaben für dein verknüpftes API-Konto. Danach können weitere Kosten anfallen.

**[Budget im Browser ausprobieren](https://godmodeai2025.github.io/SW_Factory/#zugang)** · [Zwei Projekte mit eigenen Zugängen einrichten](docs/ZUGAENGE.md) · [Abo und API unterscheiden](docs/ZUGAENGE.md#was-ein-abo-abdecken-kann)

## Wo finde ich was?

| Du möchtest … | Einstieg |
|---|---|
| ein Projekt registrieren oder einen Auftrag ausführen | [Handbuch](docs/README.md) · [Betriebskonzept](docs/KONZEPT.md) |
| Rollen, Modelle oder Regeln ändern | [Rollenmatrix](00-Skills/rollen.json) · [Skills](00-Skills/) · [Betriebsgrenzen](betrieb.json) · [ADRs](01-ADRs/) |
| mit mehreren GitHub-Konten arbeiten | [Issues, Rückfragen und Antworten](docs/GITHUB.md) |
| die Sitzung oder den Rechner wechseln | [Statistik, Handoffs und Übernahme](docs/TRANSFER.md) |
| verstehen, wie die Factory gebaut ist | [Wegweiser zum Code](src/README.md) · [Architektur und Pflege](docs/ARCHITEKTUR.md) |
| den Prüfstand nachvollziehen | [Tests](tests/) · [Ergebnisse und offene Live-Abnahme](docs/PRUEFUNG.md) · [Quellen](docs/QUELLEN.md) |

Der Zweig `main` enthält die vollständige Factory mit beiden Startern, Programm, Skills, ADRs, Handbuch, Website, Archify-Export, Werkzeugen und Tests. [So prüfst und sicherst du den Stand](src/README.md#vollständiges-quellpaket).

Deine Projekte behalten ihr eigenes Git. Veröffentliche aus einem Arbeitsbereich nur bewusst ausgewählte Zweige. Ein Push aller Zweige kann auch ein Projektjournal übertragen.

## Lizenz

Privates Forschungs- und Schulungsprojekt. Der eigene Quellcode und die Dokumentation der Herdr Factory stehen unter der [MIT-Lizenz](LICENSE). Die Projekte, die du mit der Factory verwaltest, behalten ihre eigenen Lizenzen.

Für den [Archify-Viewer und die eingebettete Schrift](docs/ARCHITEKTUR.md#einbettung-und-lizenzen) sowie die [Filmmusik von Mixkit](https://mixkit.co/license/) gelten die jeweiligen Lizenzbedingungen.

## Nutzung und Haftung

Mit der Veröffentlichung meiner Beiträge übernehme ich **keine Garantie** für Fehlerfreiheit, Sicherheit oder Eignung für einen bestimmten Zweck. Ich verpflichte mich damit auch nicht zu Support, Wartung oder Updates.

Bei **leichter Fahrlässigkeit** hafte ich nur für die Verletzung wesentlicher Vertragspflichten. Wesentlich sind Pflichten, die eine ordnungsgemäße Durchführung des Vertrags erst ermöglichen und auf deren Einhaltung die andere Vertragspartei regelmäßig vertrauen darf. Der Ersatz ist dann auf den bei Vertragsschluss vorhersehbaren, vertragstypischen Schaden begrenzt.

Diese Grenzen gelten **nicht** bei Vorsatz, grober Fahrlässigkeit, Schäden aus der Verletzung von Leben, Körper oder Gesundheit, arglistig verschwiegenen Mängeln oder im Umfang einer übernommenen Garantie. Dieselben Regeln gelten für das Verhalten meiner gesetzlichen Vertreter und Erfüllungsgehilfen.

Zwingende gesetzliche Ansprüche, insbesondere aus der Produkthaftung, bleiben unberührt. Diese Hinweise ändern keine Lizenz und erweitern meine Haftung nicht.

[Impressum](https://godmodeai2025.github.io/MarkZimmermann/#haftung)
