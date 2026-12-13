# Herdr Factory · Betriebskonzept

## Zusage und Grenzen

Eine Person koordiniert mehrere lokale Git-Projekte auf einem Mac. Auf Linux sind die lokale Git-Verwaltung und die Demo nutzbar. Geschützte Testläufe stehen dort ohne gleichwertige Prozessgrenze nicht zur Verfügung. Die geschützten Modellstarts setzen die geprüfte macOS-Prozessgrenze voraus. Sie arbeitet in Herdr und wählt die nächste Rolle. Codex und OpenCode sind die vorausgesetzten Modell-CLIs. Ein Modellkonto, ein GitHub-Login oder die Wahl eines konkreten Provider-Modells folgt aus einer Installation allein nicht. Der Betrieb umfasst einen lokalen Patch nach ausdrücklicher Abnahme. Die Factory führt weder Push, Rebase, PR, Merge, Portalaktionen noch globale Kontowechsel aus. Die Rollen starten nur nach ausdrücklichem Aufruf oder bestätigter Delegation. Es gibt keine unsichtbaren Dauerdienste.

## Ein Hauptordner pro Installation

Das Paket kann selbst als Hauptordner eingerichtet werden. Für einen vorhandenen Hauptordner legt die Einrichtung den Starter `hf`, ein lokales Factory-Git, eine Programmkopie, die Meta-Leitung, zentrale Skills und die lokale Verwaltung an. Die Einrichtung prüft die Voraussetzungen und stoppt bei Namenskollisionen, statt vorhandene Daten zu ersetzen. Die Projekte sind immer unmittelbare Unterordner des Hauptordners. Das Programm liegt im Hauptordner. Die Registrierung legt im jeweiligen Projekt einen eigenen Journalzweig, eine lokale Anzeige und einen privaten Betriebsordner an. Sie belässt Code-Zweig, Quelltext, Git-Index, Remotes und die vorhandene Identitätskonfiguration unverändert.

```text
Hauptordner/
  .git/               lokale Factory-Historie
  hf
  AGENTS.md            Einstieg für die Meta
  betrieb.json         Reserven und Übergabesituation
  01-ADRs/             globale Entscheidungen und Muster
  00-Skills/
    rollen.json
    hf-meta/SKILL.md
    hf-orchestrator/SKILL.md
    github-prior-art/SKILL.md
    hf-architektur/SKILL.md
    hf-entwicklung/SKILL.md
    hf-tests/SKILL.md
    hf-review/SKILL.md
    weitere Fach-Skills
  .herdr-factory/
    projekte/        lokale Identitätsprofile
    zustand/           Meta, Sperren, Zuordnungen und Zustellbelege
  App-A/
    .git/              Projekt-Git mit Code und eigenem Zweig factory/stand
      herdr-factory/   privat, mit Arbeitsklonen und Laufzeitdaten dieses Projekts
    factory/           lokale Ansicht von factory/stand
      AGENTS.md        Projektleitung
      Team.json        optionale Fachrollen des Projekts
      ADRs/            Entscheidungen dieses Projekts
      Pruefung/        eingereichte Entwürfe und Rückgaben
      Recherche/       geprüfte Suchaufträge, Quellen und Empfehlungen
      Auftraege/       je Auftrag ein fachlicher Stand mit Prüfverlauf
      Handoffs/        je begonnener Arbeitersitzung aktualisierte Übergabe
  App-B/               eigene, gleich aufgebaute Ablage
```

Der Starter prüft Python ab 3.10 und Git und fordert sie mit Installationshinweis an, wenn sie fehlen. Standardbibliothek und mitgelieferte Skripte reichen für den lokalen Kern. Für GitHub-Issues wird bei Bedarf `gh` mit einem passenden Konto angefordert. Für Live-Sitzungen werden die drei genannten CLIs und eine aktive Herdr-Umgebung geprüft. Die lokale Demo und die Rollenübersicht bleiben ohne Modellkonten nutzbar. Der Einrichtungsdialog bietet die Festlegung der konkreten Modelle und die Projektregistrierung an. Ohne diese Angaben bleiben die davon abhängigen Funktionen gesperrt.

## Versionierung und Start

Die Factory akzeptiert nur ihr eigenes gekennzeichnetes Git im Hauptordner. Die Installation in fremden oder übergeordneten Repositories stoppt. Das lokale Factory-Git versioniert Programm, Meta, gemeinsame Regeln und Skills. Jedes Projekt versioniert seine Leitungsdefinition, fachlichen Auftragsstände, Entscheidungen und Übergaben auf seinem eigenen Zweig. Arbeitsklone haben eigene Git-Historien. Das Haupt-Git erfasst keine Projektordner als Unterprojekte. Lokale Benutzerprofile, Rohtexte aus GitHub, Zugänge, Laufzeitsperren und Terminaldaten gehören nicht in die Factory-Historie. Freitext und Skills müssen frei von Geheimnissen bleiben. Eine neue Kopie der Factory-Historie ist kein laufender Arbeitsplatz. Für die Fortsetzung mit Code sind Projektregistrierung und Auftragsübergabe erforderlich.

Der Start über hf im Hauptordner öffnet nach Bestätigung nur die Meta. Im aufrufenden Terminal bleibt der Leitstand im Vordergrund aktiv. Die Meta startet im Hauptordner mit Leserecht für ihre AGENTS.md und bekommt eine Übersicht mit Auszügen. Die Projektordner sind ihr nicht direkt zugänglich. Jedes registrierte Projekt besitzt seine Leitungsdefinition in factory/AGENTS.md im Projekt. Der Projekt-Orchestrator startet auf Wunsch oder bei der ersten bestätigten Delegation für sein Projekt und arbeitet im eigenen Leitungsordner. Beide Leitungen planen mit OpenCode und standardmäßig Opus. Sie verbrauchen keine der beiden Arbeiter-Lanes. Leitungen dürfen keine weiteren Programme direkt beauftragen. Die Factory prüft die Starts auch dann, wenn der Mensch sie selbst auslöst.

Die Meta kann einen reservierten Auftrag an die passende Projektleitung geben. Die Projektleitung kann über Herdr an die Meta berichten. Nur der Leitstand bedient die Kartei, GitHub und die Herdr-Steuerung. Für weitere Nachrichten muss der gespeicherte Empfänger in Herdr übereinstimmen und bereit sein. Eine Leitungsnachricht erteilt keine Freigabe für eine Arbeitersitzung. Unklare Sitzungen bleiben bis zur Kontrolle und manuellen Abmeldung reserviert. Es gibt keinen direkten Nachrichtenweg zwischen zwei Projektleitungen.

## Bedienung von oben

Der Leitstand sammelt die Meldungen der gestarteten Sitzungen und prüft während seiner Laufzeit regelmäßig alle verknüpften Issues. Eindeutige, zur Sitzung gehörende Abschlussmeldungen ruhender Arbeiter können den Platz der Sitzung freigeben. Ein AKTIV-Auftrag behält seine Lane bis zum vorgesehenen Zustandswechsel. Eine fachliche Frage wechselt zu WARTET. Eine Pause zur Übergabe beendet die Beauftragung des Arbeiters. Der Leitstand beendet keine fremden Prozesse. Eine gemeldete Arbeitersitzung muss ihre eigene Schreibmöglichkeit vor einem Wechsel abgeben. Unklare Ausgaben, unbekannte Empfänger, Login- und Freigabedialoge werden als Ausnahme nach oben gemeldet. Eine Übersicht ist auch ohne laufenden Modellzugriff verfügbar.

Neue Issue-Aktivität ist ein Hinweis für die Leitung. Nur eine passende, explizite Antwort auf eine verknüpfte Frage einer zugelassenen Person ist eine Entscheidung. Sie erteilt keine technischen Rechte. Der Leitstand reicht neue Hinweise an die zuständige aktive Projektleitung und an die Meta weiter. Bei ausgelasteter Leitung bleibt der Hinweis vorgemerkt. Die Meldungen sind Daten und lösen keine Befehle, keine automatische Veröffentlichung und keine automatische Abnahme aus. Der Mensch kann Entscheidungen und Folgeaufträge über die Meta oder die Befehle des Hauptordners steuern. Neustart und Abbruch des Leitstands beenden keine laufenden Aufträge.

## Projektgrenze und Identitäten

Der Name eines direkten, nicht verlinkten Git-Projektordners bestimmt sein Profil. Ein Projekt kann registriert oder ausdrücklich als neuer lokaler Ordner mit eigenem Git-Repository und initialem Commit angelegt werden. Eine entfernte Git-Quelle wird durch die Einrichtung weder erzeugt noch geklont. Ein vorhandenes origin wird geprüft und gebunden. Ohne origin ist eine ausdrückliche lokale Registrierung möglich. Roh-URLs mit Zugangsdaten sind unzulässig.

Ein Profil bindet Ordner, Git-Autorname, E-Mail und Remote-Ziel. Bei GitHub kann das Profil zusätzlich einen eigenen Login für `gh` binden. Repository-Inhaber, Login und Autor sind unabhängig. Du kannst für Projekt A den Login Alice und für Projekt B den Login Bob wählen, auch wenn beide Repositories verschiedenen Inhabern gehören. Die Issue-Anbindung erfordert ein eindeutig zugeordnetes github.com-Ziel und einen gebundenen Login. Die getrennte öffentliche Recherche verwendet keine Projektkonten. Andere Remotes bleiben für lokale Arbeit möglich. SSH-Schlüssel, Aliase und spätere manuelle Pushes bleiben beim Benutzer.

Die Factory wechselt den ausgecheckten Code-Zweig des Projekts nicht. Der Arbeitsklon bekommt eine eigene lokale Git-Identität und einen eigenen Auftragszweig ohne Remote. Die Entwicklungsrolle erhält die Identitätswerte im eigenen Prozess. Nur der Leitstand übernimmt geprüfte Dateien in einen lokalen Arbeitscommit. Die Factory prüft die Projektbindung vor Nutzung und betrachtet die Identität als Vorgabe, nicht als kryptografischen Herkunftsnachweis. Änderungen am lokalen Profil oder Remote dürfen einen Auftrag nicht auf ein neues Konto umleiten. Vor GitHub-Aktionen wird das benannte Konto gesondert abgefragt und der effektive Login geprüft. Keine Tokens in Profil, Auftragsdatei, Befehlsargumenten oder Logs. Die Werte werden nur an den jeweiligen gh-Prozess gereicht.

Die Mehrprojektumgebung verwendet `hf` mit gebundener Kartei. Das direkte Python-Programm dient separat lokalen Einzelaufträgen, Tests und Demo. Es darf ohne Hauptordner keine echten Modell- oder GitHub-Aktionen auslösen. Übernommene Aufträge müssen im Ziel erneut an ein passendes lokales Projekt und den Basiscommit gebunden werden. Lokale Einstellungen, Berechtigungen und positive Freigaben werden nicht übertragen. Offene Fragen und offene Nacharbeit bleiben erhalten.

## Projektjournal und Grenzen der Trennung

Der lokale Zweig `factory/stand` beginnt ohne Elterncommit. Er enthält ausschließlich den Ordner `factory/` mit Kennung, Leitung, optionalem Team, Auftragsständen und Übergaben. Die Factory schreibt Git-Objekte unmittelbar und aktualisiert nur diese Referenz nach Prüfung des vorherigen Stands. Sie verwendet die Identität des Projekts. Das funktioniert auch bei vorgemerkter, nicht abgeschlossener Codearbeit. Der Journalzweig wird von der Factory nie ausgecheckt oder mit einem Code-Zweig zusammengeführt. Der reservierte Ordner ist für Code-Aufträge gesperrt. Es gibt keinen zusätzlichen Worktree.

Der Ordner `Projekt/factory/` ist eine lokale Ansicht. Die Factory ergänzt bei Bedarf die lokale Git-Ausnahmeliste unter `.git/info/exclude`. Fremde Ordner, bereits versionierte Codepfade, verlinkte Pfade, konkurrierende Zweigstände und manuelle Änderungen an erzeugten Dateien führen zu einem Stopp. Eine Wiederherstellung erzeugt ausschließlich fehlende Ansichtsdateien aus dem bestätigten Zweig. Bewusst bearbeitete Leitungstexte müssen im betreffenden Projekt gesichert werden. Ein fremder oder ausgecheckter Journalzweig wird nie stillschweigend übernommen.

Die private Kartei mit Rohtexten, Arbeitsklonen, Sitzungen und Issue-Zwischenständen gehört jeweils in `Projekt/.git/herdr-factory/`. Im Hauptordner verbleiben private Zuordnungen, Profile, die Meta-Sitzung, Zustellbelege und gemeinsame Sperren. Kein Projekttext gehört ins zentrale Git. Der Leitstand liest die lokalen Karteien und kann der Meta projektübergreifend Zusammenfassungen, Rückfragen und Feedbackausschnitte übermitteln. Projektleitungen erhalten nur Nachrichten ihres Projekts. CLI-Protokolle der Modellanbieter liegen außerhalb der Verfügung der Factory. Die Prozessgrenze ist eine zusätzliche, verpflichtende Prüfung vor einer Modellbeauftragung.

Ein lokaler Zweig ist keine Freigabesperre. Ein manuelles Veröffentlichen aller Zweige kann das Journal mitnehmen. Es gibt keinen automatischen Upload. In einem frischen Klon kann eine bewusst bereitgestellte Journalhistorie nach Prüfung ausdrücklich übernommen werden. Ein Journal dokumentiert Arbeit und ersetzt keinen Arbeitsklon. Laufende Sitzungen, Konten und Freigaben werden aus der Historie nicht wieder aktiviert. Für die operative Übernahme eines Auftrags gibt es export und import. Bestehende Installationen mit zentraler Ablage behalten ihre alte Historie. Kein automatisches Löschen oder Umschreiben.

## Eine Quelle für Rollen und Skills

`00-Skills/rollen.json` bestimmt je Rolle CLI, Modellwahl, Modus und Skills. Hinzu kommen Grundregeln und Fach-Skills anhand der angegebenen Dateiendungen. Ein zusätzlicher zentraler Skill kann explizit gewählt werden. Die Matrix enthält die reguläre Zuordnung der Modellfamilien und getrennte, ausdrücklich wählbare Ersatzwege. Der Codex-Modellname muss für den geschützten Start ebenfalls festgelegt sein. Die tatsächliche OpenCode-ID im Format Anbieter/Modell wird bei der Einrichtung je Familie eingegeben oder später nachgetragen. Kein stiller Wechsel des Anbieters oder Modells. Die Factory kann die Verfügbarkeit auf dem Konto nicht garantieren.

| Rolle | CLI | Modell | Aufgabe |
|---|---|---|---|
| meta | OpenCode im Modus plan | Opus | Projekte und freie Kapazität überblicken |
| orchestrator | OpenCode im Modus plan | Opus | Nur das zugeordnete Projekt koordinieren |
| architekt | OpenCode im Modus plan | Opus | Lösungsweg, Risiken und offene Entscheidungen |
| entwickler | OpenCode im Modus build | Sonnet | Vereinbarte Änderungen im Arbeitsklon |
| tester | Codex mit lesender Sandbox | festgelegtes Modell | Testfälle und Lücken untersuchen, gefahrlos mögliche Prüfungen ausführen |
| reviewer | Codex mit lesender Sandbox | festgelegtes Modell | Diff und Befunde unabhängig prüfen |

Die sechs Grundrollen können durch benannte Fachrollen ergänzt werden. Die Meta definiert gemeinsame Vorgaben, jedes Projekt kann zusätzliche Rollen vereinbaren. Beim Anlegen werden Team, Git-Stände, Rollen, Skill-Prüfsummen und erkannte Laufzeiten festgehalten. Die Zuordnung der Fachrollen bleibt für diesen Auftrag bestehen. Modell- und Sicherheitsregeln sowie Zugänge werden bei einem neuen Start erneut geprüft.

Vor jedem Start liest die Factory die zentrale Auswahl neu. Sie prüft Namen, Pfade, Definitionen und Ressourcen. Nur ausgewählte Skills werden in ein frisches Sitzungsverzeichnis kopiert. Der Auftrag enthält außerdem ihre Anweisungen. Eine Prüfsumme, Namen, Rolle, CLI, Modell und Sitzungspfad bleiben am Start nachvollziehbar. Native Erkennung durch die CLI und Befolgung der Regeln durch ein Modell sind getrennt zu prüfen. Projektcode, Skripte und eigene Projektregeln müssen weiterhin geprüft werden.

## Ordner und Rechte der Modellprozesse

Die folgenden Namen sind Platzhalter. P ist der tatsächliche Name eines registrierten direkten Projektordners. A ist die Auftragskennung und S die einmalige Sitzungskennung. Für Entwicklung ist der Startordner `P/.git/herdr-factory/A/P/`. Für Architektur, Test und Review ist es jeweils `P/.git/herdr-factory/session-S/arbeit/P/`. Der letzte Ordner heißt in beiden Fällen genau wie das Projekt. Für zwei freigegebene Aufträge entstehen zwei getrennte Kopien mit demselben Namen. Es gibt keinen Wechsel des Quellzweigs.

Jede Sitzung bekommt ein privates HOME unter ihrem eigenen session-S/home. Im selben Sitzungsbereich liegen temporäre Dateien und die bereitgestellten Skills. OpenCode erhält einen eigenen OPENCODE_CONFIG_DIR mit skills/. Codex verwendet die ausgesuchten Skills im Prüfklon oder im eigenen HOME. Die Meta hat ihre Sitzung unter .herdr-factory/zustand, alle anderen unter P/.git/herdr-factory. Es gibt weder Verweise auf die zentrale Bibliothek noch Zugriff auf das persönliche HOME. Nur der Leitstand liest die Bibliothek und die vollständige Verwaltung.

Vor der Auftragsübergabe prüft die Factory die Betriebssystemgrenze. Unter macOS startet ein vertrauenswürdiger Starter in der neuen Herdr-Pane das Programm mit einer restriktiven Regel für den Prozess und seine Kinder. Freigegeben sind benötigte Systemprogramme und Bibliotheken, die eigene Laufzeit, die ausgewählten Skills und der zugeordnete Bereich. Nur die Entwicklung darf Quelltext in der Arbeitskopie schreiben. Deren Git-Verwaltung ist für Modellprozesse schreibgeschützt. Die Projektleitung liest das eigene Journal. Die Meta kann die Projektordner auch vom Hauptordner aus nicht öffnen. Verweise aus dem Arbeitsbereich erweitern die Rechte nicht. Ein herumgereichter Pfad, ein CLI-Modus, ein Startordner oder eine Anweisung allein reichen nicht. Ohne wirksame Grenze kein ungeschützter Ersatzstart. Die Regel schützt nicht vor dem Betreiber des Macs, kompromittierten Systemprogrammen oder einer eigenen, manuell gestarteten CLI.

Jede Modell-CLI erreicht im Netz ausschließlich eine lokale, für diese Sitzung reservierte Vermittlung. Die Vermittlung ist an ein bestimmtes Modell und eine feste Inferenzroute gebunden. Keine beliebigen URLs, Weiterleitungen, fremden Werkzeuge des Anbieters, GitHub- oder Herdr-Verbindungen. Freigeschaltet werden bewusst konfigurierte API-Zugänge für Anthropic oder OpenAI und ein fest eingerichteter lokaler, OpenAI-kompatibler Modellserver. Keine Weitergabe der Anbieter-Schlüssel an Arbeiter, keine Kopie eines persönlichen Login-Verzeichnisses, kein stiller Wechsel zwischen Abo und API. Ein vorhandener persönlicher CLI-Login allein genügt im geschützten Betrieb nicht. Ein fehlender Zugang wird vor dem Start gemeldet. Die Anfrage selbst kann Projektinhalt an das gewählte Modell übertragen.

Arbeiter melden über Herdr eine Frage, einen Werkzeugbedarf, einen Zwischenstand oder einen Abschluss. Der Leitstand ordnet die Meldung über die aktive Pane, Terminalkennung und einen Sitzungscode zu. Eine Frage stoppt die Arbeit. Die eigene Projektleitung und die Meta erhalten den Vorgang. Eine Antwort liefert eine Entscheidung im nächsten Arbeitsbrief, niemals zusätzliche Verzeichnisrechte. Auch Leitungen erhalten ihre Informationen über Herdr. Sie dürfen strukturierte Prüfungen und Folgeaufträge vorschlagen. Der Leitstand prüft die Projektbindung, die Rechnerlast und die Lanes. Neue kostenpflichtige Sitzungen benötigen eine eigene Bestätigung. Text aus Terminalmeldungen wird nie als Shell-Befehl eingesetzt.

Beim bestätigten Start öffnet der Leitstand Codex in einem eigenen Profil ohne gemeinsamen Hintergrunddienst. Die Projektkonfiguration ist als nicht vertrauenswürdig markiert. Er darf ausschließlich die vollständig erkannte Auswahl `Open restricted` für genau dieses Arbeitsverzeichnis einmal bestätigen. Ein Vertrauens-, Login- oder Berechtigungsdialog bleibt beim Menschen. Bei unklarer Zuordnung wird kein Auftrag versandt.

Herdr liefert beim Lesen Terminaltext. Ein Zeilenumbruch oder eine Statusspalte darf keine Entscheidung verändern. Die lokale Modellvermittlung darf für diesen Abgleich genau eine vollständige Protokollzeile der Sitzung im privaten Sitzungsbereich vorhalten. Sie speichert dafür keinen Chat. Eine umgebrochene Meldung wird nur übernommen, wenn der Inhalt im richtigen Herdr-Fenster vollständig sichtbar ist und übereinstimmt. Eine Modellantwort allein hat keine Wirkung. Die Freigabe neuer Schritte verbleibt beim Menschen.

## Startprüfung

### Modellzugang und Kosten

Jede Freigabe für eine Modellsitzung bezieht sich auf Rolle, Modell, Denkstufe, Zugangsweg und Budgetname. Für Meta und Projekte gelten separate Zugangsregeln. Das API-Profil bestimmt, welche Schlüssel der Leitstand verwendet. Der Budgetname dient der Anzeige. Die Abrechnung erfolgt über das jeweilige API-Konto. Vor dem Versand reserviert der Leitstand einen API-Versuch im Projekt und bei der beauftragten Rolle. So gilt die engere der beiden Grenzen auch bei gleichzeitigen Anfragen. Das Budget zählt Versuche im UTC-Monat. Den Geldbetrag kontrolliert der Anbieter.

Im Modus `lokal` verwenden auch Leitung, Test und Review das freigegebene lokale Modell über OpenCode. Eine Cloud-Meta erhält keine Projektmeldungen aus diesem Bereich. Ein Wechsel zu einer Cloud-API setzt eine neue Zugangsentscheidung voraus. Persönliche Rückfragen für selbst bedientes Claude Code oder Codex laufen über eine vom Menschen geprüfte Vorlage. Die Factory startet dabei keine CLI und überträgt keine Anmeldedaten. Die Projektleitung darf das lokale Journal mit Frage und Entscheidung lesen. Spätere Arbeitsaufträge erhalten nur die Entscheidung. [Einrichtung und Grenzen](ZUGAENGE.md)

### Lanes und Rechner

Vor einer Arbeitsreservierung, Delegation, Arbeitersitzung oder einem verwalteten Test prüft die Factory den konkreten Auftrag. Eine gemeinsame lokale Sperre verbindet Prüfung und Belegung. Ein eigener bereits belegter Platz zählt einmal. Doppelstarts bleiben verboten. Derselbe Projektordner oder dasselbe erkennbare Git-Ziel bilden eine Konfliktgruppe. Die Prüfung umfasst die geplanten Dateipfade einschließlich Großschreibung, Unicode und Unterpfaden. Benannte gemeinsame Ressourcen wie ein Simulator, Port oder eine Testdatenbank sperren sich auch über Projektgrenzen hinweg. Die Prüfung berücksichtigt erkennbare Abweichungen im Arbeitsklon. Nachträgliche Schritte außerhalb der Planung können trotzdem kollidieren. Vor Freigabe wird der tatsächliche Diff separat geprüft.

Auch ein Einstieg ohne konkreten Arbeitsauftrag, etwa die Meta oder eine reine Projektübersicht, benötigt genügend Rechnerreserven. Solche Einstiege vergeben keine Dateien. Jede neue Modellbeauftragung und jeder verwaltete Test prüfen Last je CPU, Arbeitsspeicher, freien Speicherplatz und I/O erneut. macOS verwendet vm_stat und das aktuelle iostat-Intervall. Linux nutzt MemAvailable und den I/O-Staudruck aus /proc/pressure/io. Das sind konfigurierbare Frühwarnwerte, keine Zusage künftiger Last. Fehlt ein Pflichtwert oder reicht eine Reserve nicht, wird keine Arbeit vergeben. Die Prüfungen und Sperren gelten pro Factory auf diesem Rechner. Die Demonstration und der separate lokale Einzelmodus starten keine Modelle.

### Werkzeuge und optionale Laufzeiten

Ausgewählte Versionsdateien am Stamm des festgelegten Commits liefern Hinweise. Die Factory startet beim Lesen keine Projektdateien. Ein bestätigter Werkzeugbedarf gilt vor dem nächsten Start. Der Betreiber kann eine passende Version im geschützten Basissuchpfad nachweisen, eine begründete Alternative festhalten oder ein separates lokales Paket prüfen. Ein konkretes Paket benötigt eine ausdrückliche Bestätigung seiner Prüfsumme und eine erfolgreiche Versionsabfrage im Prozessschutz. Die zugehörigen Sitzungen und Tests erhalten eigene schreibgeschützte Kopien. Verweise aus dem Paket sind verboten. Weder eine Werkzeugmeldung noch ein Issue kann eine Installation oder einen Download auslösen.

## Sitzungsaufsicht und Übergabe

Die Factory kennt Startzeit, Rolle, CLI, Modellwahl und Auftragsbindung. Herdr liefert den Zustand einer überprüften Pane. Verbrauchswerte gelten nur mit erkennbarer Quelle. Eine optionale Codex-Kontoabfrage durch den Leitstand betrifft das aktuell angemeldete ChatGPT-Konto. Sie steuert keine über API abgerechneten Sitzungen. Sie beweist weder das Restkontingent einer bestimmten Sitzung noch das Guthaben anderer Anbieter. Ein unbekannter Wert bleibt unbekannt.

Beim Start eines Arbeiters sichert die Factory bereits die technische Übergabe im Journalzweig des zugehörigen Projekts. Der Leitstand übernimmt die Aufsicht über laufende Arbeitersitzungen im Vordergrund. Bei knappem Projekt- oder Rollenbudget, knappem Ratenlimit oder Kontext, problematischem Zustand oder Ablauf des Zeitintervalls aktualisiert er den Stand. Mit dem bestätigten Start über `./hf` erlaubst du auch eine fachliche Übergabeanfrage pro Sitzung. Ohne `--anfordern` sichert `./hf leitstand` nur den technischen Stand. Ist der Zugang bereits gesperrt, braucht die Sicherung keinen Modellaufruf. Fachliche Hinweise des Arbeiters werden als Notiz übernommen. Das funktioniert auch bei einer nur lesenden Rolle. Bei einem abrupten Abbruch bleiben der lokale Arbeitsklon und der letzte gesicherte Stand verfügbar. Eine Übergabedatei allein enthält keinen ungesicherten Quellcode.

Ein Plan oder eine gültige Schrittangabe liefert Fortschrittsdaten. Werkzeugaufrufe geben Hinweise auf die Tätigkeit. Die Anzeige übernimmt feste Kategorien und Zahlen und trifft keine Testentscheidung. Ein bestätigter Hinweis kann das noch offene ursprüngliche Gespräch fortsetzen. Die Factory prüft die Bindung an Auftrag, Terminal, Regelstand, Modell und Budget sowie die Rechnerlast erneut. Sie sucht nie nach einer beliebigen letzten CLI-Sitzung.

Eine optionale Zeitgrenze umfasst alle verwalteten Arbeitersitzungen eines Auftrags. Sie zählt die Dauer dieser Sitzungen einschließlich ihrer Leerlaufzeit, ohne die Leitungen und den getrennten lokalen Prüfbefehl. Die laufende Aufsicht kann vor der Frist eine Übergabe anfordern. Bei Ablauf sperrt die Vermittlung neue Anfragen und der Sitzungsprozess beendet seine Prozessgruppe. Die technische Sicherung zu Beginn bleibt verfügbar, selbst wenn eine fachliche Antwort ausbleibt. Bei nicht nachgewiesenem Prozessende bleibt die Reservierung blockiert. Ein bestätigter Wiederanlauf sichert den Zwischenstand. Er startet kein Modell.

Erst nach eindeutigem Abschluss oder geprüfter manueller Abmeldung der vorherigen Sitzung kann der Mensch die Arbeit mit derselben Rolle und einer bestätigten Ersatzwahl fortsetzen. Codex, ein explizit konfiguriertes OpenAI-Modell in OpenCode oder ein eingerichtetes lokales OpenCode-Modell sind mögliche Wege. Die Ersatzwahl überschreibt keine Standardrolle. Der neue Brief hält Ziel und Dateigrenzen vollständig, priorisiert aktuelle Entscheidungen und den letzten Zwischenstand und verweist bei Platzmangel auf die vollständige Historie. Entwicklung behält ihren Arbeitsklon, prüfende Rollen erhalten getrennte Kopien. Auch für eine Ersatz-CLI bleibt die äußere Grenze verbindlich. Es erfolgt kein automatischer Wechsel eines Kontos oder kostenpflichtigen Anbieters.

## Ablauf und Freigabe

1. Einen Auftrag für ein registriertes Projekt mit Ziel und konkreten Dateipfaden anlegen, optional aus einem offenen GitHub-Issue. Die Beschreibung wird als lokaler Originaltext aufbewahrt. Neue Vorschläge der Leitung beginnen mit vier einzelnen Fragen zu Ziel, Grenzen, Sonderfall und Abnahme. Beim direkten Aufruf ist dieser Dialog optional. Während der Klärung besteht keine Reservierung. Der Brief enthält das ausdrücklich formulierte Ziel, Titel, Dateien und Entscheidungen.
2. Start reserviert einen von zwei lokalen Plätzen. Ein bewusst eingereihter Auftrag bleibt über Neustarts in der Warteschlange. Der bestätigte Leitstand reserviert freie Plätze in Eingangsreihenfolge und kann blockierte Einträge überspringen. Der Modellstart bleibt separat freizugeben. Bei einer Kollision bleibt der Auftrag bereit. Das ist eine Kontrolle der angegebenen Dateipfade, keine Vorhersage aller Merge-Konflikte. Pro Auftrag ist jeweils nur eine Sitzung möglich. AKTIV belegt einen Platz. Mit GETESTET wird der Platz frei. Eine nachfolgende Prüfsitzung reserviert ihn erneut bis zur Abmeldung. Bei Nacharbeit aus GETESTET oder GEPRUEFT führt pause über BEREIT und start zurück zu AKTIV. Dabei verfallen Test und positive Freigabe.
3. AKTIV erlaubt Architektur, dann Entwicklung als Standard. Verpflichtende Architekturbeiträge gehen der Entwicklung voraus. Vor dem Prüfbefehl müssen verpflichtende Entwicklungsbeiträge der aktuellen Runde vorliegen. Pflichtbeiträge aus Test und Review müssen bei einem positiven Urteil zum aktuellen Commit und zur aktuellen Runde passen. Jeder Pflichtbeitrag braucht eine bestätigte Fertigmeldung der jeweiligen Sitzung. Tester können einen sauberen, geänderten Commit bereits vor dem Pflicht-Test untersuchen. GETESTET erlaubt ausschließlich Tester als Standard oder Reviewer. Das bestätigte Sitzungsende kann eine Notiz für den nächsten Brief hinterlassen. Die übermittelte Nachricht belegt keine erledigte Arbeit. Die CLI schließt keine fremden Terminals.
4. Eine Entscheidung wird nach Abschluss des laufenden Arbeitsauftrags der Sitzung als offene Frage erfasst. Sie gibt den Platz frei. Die passende lokale oder autorisierte GitHub-Antwort führt zur nächsten offenen Frage oder zu BEREIT. Persönliche Rückfragen entscheidet der Mensch lokal. Bei einer Eskalation sind direkte menschliche Antworten und freigegebene Issue-Antworten möglich. Keine automatische Ausführung, kein Rechtegewinn, keine Änderung der globalen Kontowahl. Nur die explizite Funktion zum Senden veröffentlicht einen Kommentar. Beim Abruf müssen die ursprüngliche Frage, die absendende Identität, Kennung, Ziel und die Liste der zugelassenen Antwortenden zur Bindung passen. Der periodische Abruf läuft im Vordergrund. Unklare, fehlende oder veränderte Originalfragen und widersprüchliche Antworten bleiben offen.
5. Nach dem Abschluss der Entwicklung darf der Leitstand auf ausdrücklichen Aufruf die vereinbarten Dateien mit der Projektidentität lokal festhalten. Die Beendigung allein erzeugt keinen Commit. Die eigentliche Testschranke ist ein ausdrücklich gewählter lokaler Prüfbefehl an einem frischen Klon des vereinbarten Commits. Im verwalteten Betrieb wird dieser Test ohne Modell- und Netzwerkzugriff eingegrenzt. Ein erfolgreiches Kommando allein belegt keine Testabdeckung. Die Testrolle ersetzt diesen Schritt nicht. Git-Stand, Umfang und Commit werden kontrolliert. Ein manuell dokumentiertes Urteil einer unabhängigen Prüfung und eine getrennte menschliche Abnahme desselben Commits gehen der Patchausgabe voraus. Eine private Vergleichsansicht kann die geänderten Zeilen gegenüberstellen. Die Prüfung stuft Befunde als Muss, Soll oder Hinweis ein. Muss und Soll erfordern einen neuen Commit und einen neuen Test. Nach jeweils zwei Rückgaben ist eine menschliche Entscheidung erforderlich. Die Factory prüft Eingaben und Commit. Die Unabhängigkeit des menschlichen Urteils bleibt in der Verantwortung des Betreibers.
6. Ein Git-Bundle kann einen sauberen, bereits angelegten, nicht aktiven Arbeitsklon mit Historie übertragen. Die Betreiber vereinbaren, während einer Übergabe nur auf einem Rechner weiterzuarbeiten. Eine Sperre zwischen Rechnern besteht nicht. Die Zuordnung zum Projekt und der Basiscommit müssen am Ziel passen. Klärung, Werkzeugentscheidungen, Zeitverbrauch und Prüfverlauf bleiben nachvollziehbar. Gültige Freigaben, laufende Sitzungen, Paketbindungen, Reservierungen und GitHub-Sendeverbindungen verfallen. Am Ziel gelten dessen Vorgaben. Bei einem neuen Ausgangscommit ist ein neuer Auftrag nötig. Für rein lokale Projekte dient bei der Übergabe der Projektname zusammen mit dem Basiscommit als Zuordnung. Ferne Projekte werden zusätzlich an das Remote-Ziel gebunden.

## Verbindliche Git- und Entwicklungsregeln

Die gemeinsamen Regeln belegen den unteren Nummernbereich bis ADR-4999. Jedes Projekt kann eigene Entscheidungen von ADR-5000 bis ADR-9999 führen. Im Leitstand gehören Projekt und Nummer zusammen.

Der Hauptordner enthält die Vorlage und die verbindlichen Grundregeln für Git, Namen, Kommentare, Dateigrößen, Isolation und Modellzugänge. Die Meta erhält zusätzlich die freigegebenen Regeln ihrer sichtbaren Projekte. Projektleitung und Arbeitsrollen erhalten nur die gemeinsamen und die für ihr Projekt geltenden ADRs. Der Leitstand bindet jede Sitzung an diesen Stand.

Der [Entscheidungsweg](ENTSCHEIDUNGEN.md) beginnt mit einem Vorschlag aus der Entwicklung, einer Leitung oder einer separat gefundenen Datei. Die laufende Aufsicht sucht je Durchlauf in den vorgesehenen Ordnern. Fremde Dateien bleiben bis zur gesonderten Einreichung lokale Funde. Nur die Meta kann einen geprüften Entwurf zur Freigabe vorlegen. Erst die Bestätigung durch den Menschen aktiviert den vorgelegten Wortlaut. Die Rückgabe hält den Grund fest. Ein geänderter Vorschlag durchläuft die QS erneut. Widersprüche sind vor der Freigabe zu klären. Die fachliche Bewertung bleibt Aufgabe von Meta und Mensch.

Ein Wechsel erfordert das Ende der betroffenen Arbeitssitzungen. Der Leitstand blockiert veraltete Leitungen bis zum Neustart. Bei geändertem Regelstand muss ein laufender Auftrag vor der Abnahme erneut getestet werden. Die lokale Bindung an Git und Inhalt verhindert, dass eine fremde Journalhistorie oder eine Statuszeile neue Regeln in Kraft setzt.

Meta und Projektleitung nutzen den zentralen Skill github-prior-art für größere Vorhaben und Architekturfragen. Zuerst vergleichen sie das lokal verfügbare Material. Für eine öffentliche Suche zeigt der Leitstand die Suchwörter vor der Freigabe an. Nur er fragt GitHub lesend und ohne Anmeldung ab. Der Abruf einer bestimmten Version und ihres Lizenzbelegs sowie die Bewertung sind getrennte Entscheidungen. Im lokalen Modellmodus entfällt die externe Recherche. Eine Übernahme von Code oder Abhängigkeiten erfordert eine eigene Entscheidung.

Die Factory startet einen isolierten Auftragsklon auf ticket/HF-XXXXXXXX vom unveränderten Projekt-HEAD. Sie erzeugt keine geteilten Worktrees und bindet keine bereits vorhandenen verknüpften Worktrees als eigenständige Projekte ein. In jedem Arbeitsklon gelten der Autor und die E-Mail des Projektprofils. Bestehende Hauptzweige, weitere Worktrees, Remote-Ziele und globale Git-Einstellungen bleiben unverändert. Im Hauptordner lassen sich registrierte Projekte mit ihren getrennten Profilen anzeigen. Ein Identitätswechsel darf laufende Aufträge nicht umwidmen.

Im ausgelieferten Factory-Paket haben die Textdateien höchstens 300 Zeilen. Laufende Auftragsjournale sind Betriebsdaten. Bei Projektarbeit prüft die Factory diese Grenze für neue und geänderte Textdateien vor dem Test und bei der Freigabe. Unveränderte Altdateien werden nicht umgebaut. Kommentare erklären Entscheidungen. Auskommentierter Programmcode und nur im Kommentar beschriebene Pflichtlogik gehören nicht in die Lösung. Die inhaltliche Prüfung von Kommentaren und Namen bleibt Teil des Reviews.
