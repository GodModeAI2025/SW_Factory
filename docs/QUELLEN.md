# Architektur und Effizienz im Quellenvergleich

Stand der Prüfung jeweils 12. Dezember 2026. Die Links führen zu den maßgeblichen Dokumentationen oder zu konkreten Implementierungen. Die Factory ist eine eigene Umsetzung. Welche Eigenschaften tatsächlich überprüft wurden, steht im [Prüfprotokoll](PRUEFUNG.md).

## Was lässt sich über Effizienz sagen?

Die [Anbieterregeln für Abos, API-Zugänge und Ausgaben](ZUGAENGE.md#was-ein-abo-abdecken-kann) sind getrennt von den lokalen Anfragenbudgets dokumentiert. [Denkstufen](ZUGAENGE.md#denkstufen) und Modellwahl lassen sich pro Rolle prüfen. Keine externe Preistabelle ist im Programm hinterlegt.

| Externer Befund | Konsequenz für die Factory | Wie man das nachprüft |
|---|---|---|
| Anthropic empfiehlt [einfache Abläufe und Parallelität bei unabhängigen Teilaufgaben](https://www.anthropic.com/engineering/building-effective-agents). | Nur die Meta wird initial beauftragt. Die Projektleitung entsteht bei Bedarf. Der Leitstand prüft überlappende Dateien und gemeinsame Ressourcen vor der Reservierung. | [Tests für Lanes und Auslastung](../tests/test_control.py) |
| [Kontext gezielt auswählen und verdichten](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) reduziert Ballast. | Grundregel, Rolle und passende Fach-Skills gehen in den Brief. Ältere Hinweise und Entscheidungen haben ein gemeinsames Bytebudget. Die vollständige Historie bleibt im Projekt. | [Skill-Auswahl](../src/skill_library.py) und [Übergabeprüfung](../tests/test_handover_policy.py) |
| GitHub [bevorzugt Ereignisse und unterstützt bedingte GET-Anfragen](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api). | Eine lokale Installation benötigt keinen öffentlich erreichbaren Webhook. Daher 120 Sekunden zwischen Issue-Abrufen, Zugangstrennung, Wiederverwendung je Durchlauf, ETags und Beachtung der Wartezeit. | [Cache-Tests](../tests/test_issue_cache.py) und [synthetischer Durchlauf](https://github.com/GodModeAI2025/SW_Factory/issues/1) |
| Ein Modellaufruf verursacht zusätzlich zu den Tokens Wartezeit. | Ohne relevante Zustandsänderung schickt die Aufsicht keine erneute Modellnachricht. Zähler sind in `statistik` sichtbar. | [Aufsicht](../src/watch.py) und [Effizienztests](../tests/test_efficiency.py) |

### Lokale Vorher-Nachher-Messung

Mit `python3 -B tests/measure.py` lässt sich der **aktuelle** Aufwand aus dem Paketordner messen. Zwei temporäre Projekte, acht Aufträge, vorgegebene freie Rechnerkapazität, echte Git-Unterprozesse, keine externen Dienste. Verglichen wurden zwei Entwicklungsstände vor und nach dem Zusammenfassen wiederholter Git-Abfragen. Die Zahlen beziehen sich auf diesen Aufbau.

| Vorgang | Git-Aufrufe vorher | Git-Aufrufe danach | Gemessene Zeit vorher → danach |
|---|---:|---:|---:|
| Journalstand sichern, Median aus vier Schreibvorgängen | 30 | 24 | 353 → 271 ms |
| Arbeitsplatz reservieren und Klon anlegen, Einzelwert | 70 | 60 | 849 → 701 ms |
| Start und anschließende Pause, beide Durchläufe | 104 | 88 | jeweils etwa 1,2 → 1,0 s |
| Leerer Aufsichtsdurchlauf, Median aus neun Aufrufen | 0 | 0 | 4,9 → 5,1 ms |

Das sind 20 Prozent weniger Git-Prozesse beim Sichern und rund 14 Prozent weniger beim Start. Der ruhende Durchlauf wurde nicht schneller. Laufzeiten hängen von Rechner, Last und Projektgröße ab. Bei einer Wiederholung unter paralleler Testlast blieben die Aufrufzahlen 24 und 60 gleich, die Zeiten stiegen auf 348 und 879 ms. Ein Aufsichtsdurchlauf mit aktiven Sitzungen, Hardwaremessung oder GitHub-Abrufen hat andere Kosten. Im separaten Test für einen Python-Entwickler umfasste die Auswahl 1.436 von 5.029 Bytes der zehn Skill-Texte. Das Verhältnis ist keine Messung der abgerechneten Tokens.

### Was von Microsoft TokenEconomizer passt

[Die untersuchte Fassung](https://github.com/microsoft/TokenEconomizer/blob/7993da53b42288263e2837c96707a2fc30f90066/README.md) nennt geringere mittlere Kosten bei fünf Kombinationen aus Agent und Modell auf 277 Aufgaben. Eigene Modellaufrufe und Cachepreise gehen in die Rechnung ein. Diese Ergebnisse lassen sich nicht auf beliebige Projekte der Factory übertragen.

- **Übernommenes Prinzip** · Auswahl nach Rolle und Aufgabe, Sitzungen ausdrücklich binden, den Aufwand für Nebenaufrufe und verfügbare Cachewerte mitzählen. Die [Architektur](https://github.com/microsoft/TokenEconomizer/blob/7993da53b42288263e2837c96707a2fc30f90066/docs/ARCHITECTURE.md) und die [Projektzuordnung](https://github.com/microsoft/TokenEconomizer/blob/7993da53b42288263e2837c96707a2fc30f90066/tokeneconomizer/plugin/paths.py) zeigen, warum eine gemeinsame Remote-URL keine eindeutige Sitzungskennung ist.
- **Sinnvolle Praxis für später** · Wiederkehrende Fehler aus mehreren abgeschlossenen Sitzungen zu kurzen, überprüfbaren Hinweisen verdichten. Bei neuer Gegenevidenz Hinweise wieder entfernen. Bei Wiederholung desselben Fehlers eine konkrete Alternative vorschlagen. Hier können Menschen das per ADR oder Skill pflegen. Es gibt keine automatische Auswertung privater Chats und kein zusätzliches Bewertungsmodell.
- **Grenze der Übertragbarkeit** · Das Projekt bezeichnet den OpenCode-Weg als experimentell. Seine Prüftabelle umfasst Codex 0.160.1, jedoch weder OpenCode 1.18.9 noch Claude Code 2.1.346. Das Entfernen von Werkzeugen ist für OpenCode dort nicht vorgesehen. Die Factory installiert weder das Plugin noch Hooks und trifft keine pauschale Sparzusage.

## Was begrenzt die Rechte?

Die [Empfehlungen von OWASP](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html) und [OpenAI zur Sicherheit von Agenten](https://developers.openai.com/api/docs/guides/agent-builder-safety/) sprechen für kleine Berechtigungen, strukturierte Übergaben und Bestätigung folgenreicher Schritte. Hier prüft der Leitstand die Sitzung und verarbeitet nur festgelegte Arten von Vorschlägen. Issue-Text bleibt Geschäftsdaten. Ein Kommentar erteilt keine technischen Rechte.

[Codex](https://developers.openai.com/codex/concepts/sandboxing/), [Claude Code](https://code.claude.com/docs/en/sandboxing) und [OpenCode](https://opencode.ai/docs/permissions/) haben unterschiedliche Schutzmechanismen. Für alle gestarteten Modellprozesse gilt deshalb dieselbe zusätzliche [macOS-Regel](../src/process_guard.py). Das [Codex-Beispiel für Seatbelt](https://github.com/openai/codex/blob/60faefe53919a4a4c4621b9b5e731ce7bc8b1770/codex-rs/sandboxing/src/seatbelt.rs) war ein technischer Vergleich. Die lokale Handbuchseite `man sandbox-exec` kennzeichnet das Betriebssystemwerkzeug als veraltet. Nur die geprüfte Plattform ist für geschützte Starts vorgesehen. Diese Lösung ist weder eine VM noch eine unabhängige Sicherheitszertifizierung.

## Schnittstellen und Versionen

- [Herdr · Agentensteuerung](https://herdr.dev/tui/docs/agent-automation/) und die konkreten [Agentenbefehle in 0.9.1](https://github.com/herdrdev/herdr/blob/v0.9.1/src/cli/agent.rs) erklären die Sitzungszuordnung. Die [Ausgabefunktion](https://github.com/herdrdev/herdr/blob/v0.9.1/src/cli.rs) liefert für das Lesen Terminaltext. Das JSON-Schema der internen Schnittstelle genügt nicht zum Ableiten des CLI-Ausgabeformats.
- [OpenCode-Skills in 1.18.9](https://github.com/anomalyco/opencode/blob/v1.18.9/packages/opencode/src/skill/index.ts), [Modellwahl](https://opencode.ai/docs/models/) und [Codex-Skills](https://developers.openai.com/codex/skills/) erklären die Orte und IDs. Der [Codex-Ordnerdialog in 0.160.1](https://github.com/openai/codex/blob/rust-v0.160.1/codex-rs/tui/src/onboarding/trust_directory.rs) und die [Konfiguration](https://developers.openai.com/codex/config-reference/) wurden mit der lokalen Oberfläche verglichen.
- Bei [Git-Worktrees](https://git-scm.com/docs/git-worktree) werden Teile der Git-Verwaltung geteilt. [Git clone](https://git-scm.com/docs/git-clone) mit `--no-local`, einem Zweig und ohne Tags vermeidet die lokale Übernahme geteilter Objekte. [Git commit-tree](https://git-scm.com/docs/git-commit-tree) und [update-ref](https://git-scm.com/docs/git-update-ref) erlauben die getrennte Journalhistorie mit Prüfung des vorherigen Stands. Die lokale [Ausnahmeliste](https://git-scm.com/docs/gitignore) schützt vor einem gewöhnlichen versehentlichen Hinzufügen der Ansicht.
- [Git-Konfiguration](https://git-scm.com/docs/git-config) und [Git-Bundle](https://git-scm.com/docs/git-bundle) erklären lokale Autoren und portable Git-Historie. Die [GitHub CLI](https://cli.github.com/manual/gh_auth_token) kann ein Konto gezielt auswählen. [GitHub-Kommentare](https://docs.github.com/en/rest/issues/comments) sind die Grundlage der Rückfragen.
- Die Messung verarbeitet [Anthropic-Ereignisse](https://platform.claude.com/docs/en/build-with-claude/streaming) und [OpenAI-Antworten](https://developers.openai.com/api/reference/resources/responses/streaming-events/response.completed/). [OpenAI-Ratenlimits](https://developers.openai.com/api/docs/guides/rate-limits/) und [Anthropic-Limits](https://platform.claude.com/docs/en/api/rate-limits) beschreiben Zeitfenster. Sie erlauben keine Aussage zum Ablauf eines persönlichen Abos. Die optionale Auskunft über [Codex App Server](https://developers.openai.com/codex/app-server/) bleibt vom geschützten API-Betrieb getrennt.
- [Apple iostat](https://github.com/apple-oss-distributions/system_cmds/blob/main/iostat/iostat.8) erklärt die erste Ausgabe seit Systemstart und weitere Intervalle. Die Factory verwendet das zweite Intervall. [Apple vm_stat](https://github.com/apple-oss-distributions/system_cmds/blob/main/vm_stat/vm_stat.1) liefert Speicherseiten. [Linux PSI](https://docs.kernel.org/accounting/psi.html) erklärt den Anteil wartender Prozesse. Verwendet wird `some` mit dem Zehnsekundenmittel für I/O. Die Schwellen sind lokale Betriebsentscheidungen.

### Fortschritt und Gesprächskontext

- [Anthropic · Streaming](https://platform.claude.com/docs/en/build-with-claude/streaming) und [OpenAI · Werkzeugaufrufe](https://developers.openai.com/api/docs/guides/function-calling/) beschreiben die Ereignisse, aus denen sich erkannte Werkzeugarten und vollständige Pläne auslesen lassen. Die Factory behandelt diese Angaben als Hinweise.
- [OpenCode · Werkzeuge](https://opencode.ai/docs/tools/) und [OpenCode · CLI](https://opencode.ai/docs/cli/) erklären Aufgabenlisten und Sitzungsoptionen. Die [Codex-CLI-Referenz](https://developers.openai.com/codex/cli/reference/) beschreibt das Fortsetzen über eine Sitzungskennung. Für `hf fortsetzen` bleibt die ursprüngliche CLI in ihrer geprüften Herdr-Pane geöffnet. Nach einem Prozessende verwendet die Factory eine überprüfte Übergabe in ein frisches Profil. Sie durchsucht keine persönlichen Gesprächsablagen.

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
| [Vault Operator · Checkpoints](https://pssah4.github.io/vault-operator/concepts/checkpoints) und [Repository](https://github.com/pssah4/vault-operator) | Prüfpunkte in einer getrennten Historie halten. Hier protokolliert der unabhängige lokale Zweig `factory/stand` des jeweiligen Projekts die Aufträge und Handoffs. Die Quellcode-Historie bleibt im Projekt und im Auftragsklon. Die Factory bietet kein pauschales Zurücksetzen beliebiger Dateien. |
| [T3 Code · Portable handoffs](https://github.com/pingdotgg/t3code/blob/main/docs/user/portable-handoffs.md), [Kontextauswahl](https://github.com/pingdotgg/t3code/blob/main/apps/server/src/orchestration-v2/ContextHandoffService.ts) und [Anbieterwechsel](https://github.com/pingdotgg/t3code/blob/main/apps/server/src/orchestration-v2/ProviderSwitchService.ts) | Ziel und jüngsten Stand bevorzugen, alte Historie begrenzen, einen Anbieterwechsel explizit vollziehen. Die Factory übergibt eine geprüfte technische Zusammenfassung und die eigenen Notizen. Sie kopiert keinen internen Chatverlauf in ein anderes Abonnement. |

Für die Nutzung der Factory muss keines dieser drei Projekte installiert werden.
