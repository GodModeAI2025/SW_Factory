# Quellen zur Architektur

**Stand 12. Dezember 2026.** Die erste Beurteilung beruhte auf den beiden eingefügten Texten. Das ursprüngliche ZIP war nicht mehr verfügbar. Die Factory im Paket ist eine eigenständige Umsetzung.

## Maßgebliche Schnittstellen

- [Herdr 0.9.1](https://github.com/herdrdev/herdr/blob/v0.9.1/docs/next/website/src/content/docs/agent-automation.mdx) erklärt die Pane-ID und die Übergabe der CLI-Parameter. Der [Quelltext](https://github.com/herdrdev/herdr/blob/v0.9.1/src/app/agents.rs) dient zum Abgleich der bestätigten Startparameter.
- [OpenCode 1.18.9](https://github.com/anomalyco/opencode/blob/v1.18.9/packages/opencode/src/skill/index.ts) und [Modellwahl](https://opencode.ai/docs/models/) liefern die Grundlage für den Sitzungsordner und die Provider-IDs. [Codex](https://learn.chatgpt.com/docs/build-skills) erkennt Skills unter .agents/skills im Prüfklon.
- [Git-Konfiguration](https://git-scm.com/docs/git-config) und [Git-Bundle](https://git-scm.com/docs/git-bundle) erklären lokale Autoren und portable Git-Historie. Die [GitHub CLI](https://cli.github.com/manual/gh_auth_token) kann ein Konto gezielt auswählen. [GitHub-Kommentare](https://docs.github.com/en/rest/issues/comments) sind die Grundlage der Rückfragen.

## Was die zehn Projekte tatsächlich beitragen

Statisch geprüft wurden öffentlich sichtbare Projektbeschreibungen, ausgewählte Dateien und Lizenzhinweise. Die Projekte wurden nicht installiert. Unter diesen zehn fand sich kein belegter Komplettablauf für die hiesige CLI mit autorisierten GitHub-Antworten, sicherer Wiederaufnahme und anschließender Abnahme desselben Commits. Eine Aussage über sämtliche GitHub-Repositories wäre weitergehend.

| Quelle und Lizenzhinweis | Nützliches Prinzip | Warum hier nur ein Vorbild |
|---|---|---|
| [zach-source/claude-factory](https://github.com/zach-source/claude-factory#readme) · keine eindeutige Projektlizenz gefunden | Zentrale Ansicht für blockierte Aufträge und Rückfragen, Antworten zurück an den richtigen Lauf | Beads und eigener Dialog. Beobachten einer PR ist eine andere Aufgabe als das Einlesen autorisierter Issue-Antworten. |
| [romiluz13/mifal](https://github.com/romiluz13/mifal/blob/main/skills/team-lead/SKILL.md) · MIT | Teamleitung trennt Recherche von sichtbaren Arbeitsplätzen | Die [39 Skills](https://github.com/romiluz13/mifal#readme) umfassen auch Führung und Review. Die Prüfung eines Prüfberichts belegt noch keinen realen Testlauf. |
| [robi42/factory](https://github.com/robi42/factory#readme) · MIT | Claude plant und entwickelt, Codex prüft. Entscheidungen bleiben für spätere Schritte verfügbar. | Beads und feste Rollen. Kritische Entscheidungen sollen in dieser Referenz bei ausbleibender Antwort offenbleiben. |
| [alexhooi/herdr-orchestrate](https://github.com/alexhooi/herdr-orchestrate#readme) · MIT | Lesen intern, Umsetzung und Review in eigenen Panes | Eine lokale Prüfung deckt nicht automatisch die spätere Freigabe auf GitHub ab. |
| [esharif20/herdr-software-factory](https://github.com/esharif20/herdr-software-factory/blob/main/herdr/herdr-team/mods/orchestration/harness/lanes/land.sh) · MIT | Der geprüfte Commit zählt | Das Projekt setzt andere Modellrollen ein. Ein verpflichtender Wechsel zu Codex ist nicht belegt. |
| [mitaku/andon](https://github.com/mitaku/andon/blob/main/schema/question.schema.json) · Apache-2.0 | Fragen mit konkreten Optionen und Begründung | Eigener lokaler Arbeitsablauf mit Kanban und Containern. |
| [transparent-pegasus/herdr-orchestration](https://github.com/transparent-pegasus/herdr-orchestration/blob/main/skills/orchestration/roles.yaml) · MIT | Rollen können auf verschiedene Agenten verteilt werden | Bei fehlendem Prüfer bleibt die Entscheidung hier offen. Ein Ersatz durch den Entwickler wäre keine unabhängige Kontrolle. |
| [yigitkonur/herdr-conductor](https://github.com/yigitkonur/herdr-conductor#readme) · MIT | Vor dem Start festlegen, was ein Worker entscheiden darf | Die Funktionen für Hintergrundarbeit und Rückfragen unterscheiden sich zwischen Claude und Codex. |
| [aimpact-inc/repo-harness](https://github.com/aimpact-inc/repo-harness/blob/main/assets/skills/repo-harness-issue-flow/references/board.md) · MIT | Den betroffenen Auftrag parken, Entscheidung im Kontext dokumentieren | Lokales Profil braucht `hc`. Der [Rückkanal](https://github.com/aimpact-inc/repo-harness/blob/main/src/core/board/attention-inbox/owner-inbox.ts) erwartet Antworten im Koordinationskontext. |
| [gabrielmarcolino23z/herdr-orchestrator](https://github.com/gabrielmarcolino23z/herdr-orchestrator/blob/main/skill/orchestrator.md) · Apache-2.0 | Eine Ansprechperson pro Projekt und Prüfung in einer frischen Sitzung | Die [Voraussetzungen](https://github.com/gabrielmarcolino23z/herdr-orchestrator#readme) umfassen Herdr-App und `hc`. |

Zusätzliche Verzeichnisse für weitere Projekte sind [awesome-herdr](https://github.com/yigitkonur/awesome-herdr) und [awesome-software-factories](https://github.com/varun1505/awesome-software-factories). Die Auswahl folgt dem dokumentierten Verhalten. Sterne und wechselnde Popularitätswerte wurden nicht gewichtet.


## Drei weitere Referenzen für die Betriebsregeln

| Quelle | Übernommene Idee und Abgrenzung |
|---|---|
| [Pulse · Parallel work](https://pssah4.github.io/pulse/concepts/parallel-work) und [Repository](https://github.com/pssah4/pulse) | Geplante Dateien vor dem Schreiben reservieren, den blockierenden Auftrag nennen und eine veraltete Zuordnung nicht übernehmen. Hier gilt die Sperre pro lokaler Factory. Pulse beschreibt zusätzlich geteilte Git-Reservierungen zwischen Rechnern. |
| [Vault Operator · Checkpoints](https://pssah4.github.io/vault-operator/concepts/checkpoints) und [Repository](https://github.com/pssah4/vault-operator) | Prüfpunkte in einer getrennten Historie halten. Hier protokolliert das lokale Factory-Git Aufträge und Handoffs. Die Quellcode-Historie bleibt im Projekt und im Auftragsklon. Die Factory bietet kein pauschales Zurücksetzen beliebiger Dateien. |
| [T3 Code · Portable handoffs](https://github.com/pingdotgg/t3code/blob/main/docs/user/portable-handoffs.md), [Kontextauswahl](https://github.com/pingdotgg/t3code/blob/main/apps/server/src/orchestration-v2/ContextHandoffService.ts) und [Anbieterwechsel](https://github.com/pingdotgg/t3code/blob/main/apps/server/src/orchestration-v2/ProviderSwitchService.ts) | Ziel und jüngsten Stand bevorzugen, alte Historie begrenzen, einen Anbieterwechsel explizit vollziehen. Die Factory übergibt eine geprüfte technische Zusammenfassung und die eigenen Notizen. Sie kopiert keinen internen Chatverlauf in ein anderes Abonnement. |

Die drei Projekte wurden als Quellen untersucht. Für diese Factory ist keine Installation davon nötig.

## Messung und Sitzungsaufsicht

- [Apple iostat](https://github.com/apple-oss-distributions/system_cmds/blob/main/iostat/iostat.8) beschreibt die erste Ausgabe seit Systemstart und anschließende Intervalle. Die Factory verwendet das zweite Intervall. [Apple vm_stat](https://github.com/apple-oss-distributions/system_cmds/blob/main/vm_stat/vm_stat.1) liefert die Speicherseiten.
- [Linux PSI](https://docs.kernel.org/accounting/psi.html) erklärt den Anteil wartender Prozesse. Verwendet wird some mit dem Zehnsekundenmittel für I/O. Die Schwellen sind lokale Betriebsentscheidungen.
- [Codex App Server](https://developers.openai.com/codex/app-server/) dokumentiert die Kontingentabfrage. Das lokal erzeugte Protokollschema der Codex CLI 0.160.1 enthält zusätzlich account/usage/read mit optionaler threadId und threadUsage. Antworten sind abhängig vom Konto und Abrechnungsweg.
- [OpenCode CLI](https://opencode.ai/docs/cli/) bietet Statistiken. Das lokale Schema einer neu angelegten, leeren Datenbank der Version 1.18.9 enthielt die abgefragten Zählerspalten. Diese optionale lokale Abfrage kann sich mit der Version ändern.
