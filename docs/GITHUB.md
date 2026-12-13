# Rückfragen über GitHub

Die lokale Demo läuft ohne Konto. Für GitHub-Issues brauchst du die GitHub CLI mit einer gespeicherten Anmeldung für das jeweilige Projekt. Die [öffentliche Recherche](ENTSCHEIDUNGEN.md#vorhandene-lösungen-vergleichen) ist ein eigener, anonymer Lesezugriff nach deiner Bestätigung. Sie veröffentlicht keine Kommentare und gibt keine ADRs frei. Alle folgenden Beispiele laufen im Hauptordner. Ersetze die fiktiven Projekt-, Konto- und Auftragsdaten vor der Ausführung.

## Projekt und Konto verbinden

`Projektname` ist ein direkter Unterordner mit eigenem Git-Repository. Sein `origin` verweist auf `github.com/Beispielkonto/Projekt`. Die Git-Identität für lokale Commits, der Inhaber des Repositorys und der GitHub-Login können verschieden sein.

```sh
./hf projekt Projektname --autor "Alex Beispiel" --email alex@example.invalid --github LOGIN
```

Registriere jedes weitere Projekt mit seinen eigenen Daten. Die Factory fragt die [Zugangsdaten des angegebenen Kontos](https://cli.github.com/manual/gh_auth_token) ab und überprüft den [tatsächlichen Login](https://docs.github.com/en/rest/users/users#get-the-authenticated-user) vor dem Zugriff. Geerbte GitHub-Tokens werden verworfen. Nur die jeweiligen API-Unterprozesse erhalten den ausgewählten Zugang über [GH_TOKEN](https://cli.github.com/manual/gh_help_environment). Die globale Kontowahl bleibt unverändert. Fehlt die Anmeldung oder passt der Login nicht, stoppt der Zugriff.

## Auftrag übernehmen und Frage prüfen

```sh
./hf issue Projektname Beispielkonto/Projekt 19 --ziel "Der Export enthält beide Namen" --datei kontakt.py
```

Dieser Befehl liest ein [offenes Issue](https://docs.github.com/en/rest/issues/issues#get-an-issue) und legt einen lokalen Auftrag an. Pull Requests und geschlossene Tickets werden abgelehnt. Der Originaltext bleibt bis 64 KiB einschließlich Zeilenenden in `issue.body` erhalten. Formuliere alle wichtigen Anforderungen im Ziel. Der Brief übernimmt Titel, Ziel, Dateipfade und Entscheidungen. Die Beschreibung bleibt zur Prüfung im privaten Auftrag unter `Projektname/.git/herdr-factory/`. In das lokale Journal auf `factory/stand` gehen unter anderem Titel, Ziel, Issue-URL, Fragen, Antworten und Notizen ein. Sieh diese Texte vor einer bewussten Weitergabe durch. Es werden keine vollständigen Kommentarverläufe in das Factory-Git übernommen.

Setze die ausgegebene Auftragskennung ein und prüfe den vollständigen Fragetext.

```sh
ID=HF-7A09C234
./hf frage "$ID" "Welches Format soll der Export bekommen?" --option "PDF zum Lesen" --option "CSV zur Weiterverarbeitung"
./hf zeige "$ID"
```

## Veröffentlichen und antworten

**Dieser Schritt veröffentlicht einen echten [GitHub-Kommentar](https://docs.github.com/en/rest/issues/comments) und kann Benachrichtigungen auslösen.** Prüfe zuerst Repository, Nummer, Frage, Optionen und die entscheidungsbefugte Person. Verwende den tatsächlichen Login der antwortenden Person ohne `@`. Verwende bei weiteren Fragen die jeweils aktuelle Kennung.

```sh
./hf senden "${ID}-Q1" Beispielkonto/Projekt 19 --erlaube ENTSCHEIDER --bestaetigt
```

Die Person antwortet mit einem eigenen Kommentar aus genau einer Zeile, beispielsweise `/answer HF-7A09C234-Q1 PDF zum Lesen`. Ein allgemeines „Ja“, Zitate und Bot-Kommentare lösen keine Entscheidung aus. Die Antwort gilt als fachliche Entscheidung. Sie erteilt keine Berechtigung für Shell-Befehle, Push oder Merge.

```sh
./hf wache --einmal
```

Die Antwort ändert nur den Auftrag von `WARTET` zu `BEREIT`. Auch ein Text, der wie ein Befehl aussieht, startet keine CLI. Alternativ beantwortest du die Frage lokal mit `./hf antwort "${ID}-Q1" "PDF zum Lesen"`.

Für wiederholte Abrufe läuft `./hf wache --intervall 120` in einem eigenen Terminal im Vordergrund. Beende den Abruf mit Ctrl+C. Nach einer gültigen Antwort prüfst du den aktualisierten Brief mit `./hf brief "$ID"` und setzt den Auftrag mit `./hf start "$ID"` fort. Lokale Antworten bleiben lokal.

## Kontinuierliche Vermittlung im Leitstand

Der bestätigte Start über `./hf` betreut verknüpfte Issues automatisch im Vordergrund. Ein zusätzliches Terminal für wache ist dann überflüssig. Die Einzelabfrage `./hf leitstand --einmal` ist für eine Kontrolle bei angehaltenem Leitstand gedacht. Der Prüfungstakt steht unter `issue_sekunden` in [betrieb.json](../betrieb.json). Die Vorgabe sind 120 Sekunden. Bei hoher Last und vorgeschriebenen Wartezeiten kann sich die nächste Abfrage verzögern. Ein ausgeschalteter Rechner empfängt keine Meldungen.

Auch ohne offene Rückfrage beobachtet der Leitstand laufende Aufträge mit einer verknüpften Issue-URL. Das gilt nach dem Einlesen eines Issues und nach dem ausdrücklichen Senden einer Rückfrage. Er vergleicht Titel, Beschreibung und alle Kommentarseiten mit dem letzten Stand. Geschlossene oder nicht erreichbare Issues erscheinen als Prüfhinweis. Archivierte und abgenommene Aufträge scheiden aus. Unverknüpfte Issues des Kontos werden nicht gelesen.

Beim ersten Abruf übermittelt er einen Ausschnitt des neuesten Kommentars. Später weist er auf Änderungen und Löschungen hin und berücksichtigt bis zu fünf neue oder geänderte Kommentare mit je höchstens 420 Zeichen. Die aktive Projektleitung erhält nur Hinweise ihres Projekts. Die Meta erhält die übergreifende Übersicht. Ausschnitte können an den ausgewählten Modellanbieter gelangen. Verwende dafür nur freigegebene Projekte. Rohtexte von Issues und Sitzungsprotokolle werden nicht in die Factory-Historie kopiert.

Eine beschäftigte Leitung bekommt den aktuellen Stand nach Freiwerden. Bleibt ein Empfangsbeleg unklar, wiederholt die Factory den Versand an diese Sitzung nicht blind. Prüfe den Stand im Leitstand und verbinde die Leitung nach tatsächlichem Ende neu. Freie Kommentare bleiben Gesprächsstoff. Nur das oben beschriebene Antwortformat einer berechtigten Person ändert den fachlichen Status.

## Wenn die Frage offen bleibt

- Prüfe den Eintrag `fehler`. Die Factory liest [alle Kommentarseiten](https://cli.github.com/manual/gh_api). Sie verlangt dieselbe ursprüngliche Frage mit identischem Text, Kennung, Ziel, Kommentar-ID und Absender. Geänderte oder fehlende Fragen blockieren die Übernahme.
- Nur neuere Antworten zugelassener Nutzer zählen. Bei gleichem Text gilt die früheste gültige Kommentar-ID. Widersprechen sich Antworten, klärt den Konflikt im Issue und entfernt bei überholten Antworten das Präfix. Bereits übernommene Entscheidungen benötigen zur Änderung eine neue Frage.
- Nach Verbindungsabbruch zuerst im Issue prüfen. Derselbe Sender kann eine vorhandene identische Frage erneut verknüpfen. Gleichzeitige Sender können Duplikate erzeugen. Nach dem Import einer Übergabe werden keine bestehenden Sendeverbindungen automatisch aktiviert.
- Pro Frage einschließlich Optionen und pro Antwort gelten jeweils höchstens 4.000 Zeichen. Die Prüfung per Login erkennt Automatisierung unter persönlichen Konten nicht. Der [öffentliche Funktionstest](https://github.com/GodModeAI2025/SW_Factory/issues/1) mit synthetischen Daten benutzte ein Konto. In den lokalen Tests laufen die Grenzfälle mit simulierten Antworten, auch bei zwei unterschiedlichen Anmeldungen.

## Aufwand und Ausfallverhalten

Die laufende Aufsicht hält bis zu 128 Antworten im Speicher. Pro Durchlauf werden gleiche Lesewege für denselben Zugang wiederverwendet. Bei späteren Durchläufen gehen gültige ETags mit. Ein Status 304 bestätigt die bekannte Antwort. Eine fehlende oder unvollständige Antwort blockiert die Entscheidung. Der Zwischenspeicher endet beim Beenden des Leitstands. Er schreibt keine Zugänge in die Projektablage.

Der Leitstand berücksichtigt Wartezeiten und bricht bei mehr als 100 Kommentarseiten ab. Dann bleibt die Entscheidung offen. Für die laufende lokale Nutzung ist kein öffentlich erreichbarer Webhook nötig. Einzelne Befehle außerhalb dieser Aufsicht haben einen eigenen Lesevorgang. Details zur [Abwägung zwischen Webhooks und bedingten Abrufen](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) stehen bei GitHub.
