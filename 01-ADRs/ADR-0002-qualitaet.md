# ADR-0002 · Kurze Dateien und aussagekräftige Namen

Status · Angenommen
Datum · 2026-12-12
Geltung · Factory und registrierte Projekte

## Anlass und Entscheidung

- Höchstens 300 Zeilen je neuer oder geänderter Textdatei. Nach Verantwortlichkeit teilen, keine komprimierten Einzeiler zur Umgehung. Unveränderten Altbestand in Ruhe lassen. Laufzeitprotokolle der Factory zählen als Betriebsdaten.
- Keine auskommentierten Programmblöcke. Pflichtverhalten in ausführbarem Code und Tests abbilden. Kommentare erklären Gründe oder Grenzen. Ein Kommentar allein erfüllt keine Anforderung.
- Bestehende Namenskonventionen des Projekts beachten. Für neue Python-Module, Variablen und Funktionen snake_case verwenden, für Klassen PascalCase und für Konstanten UPPER_SNAKE_CASE. Aussagekräftige Verben und Fachbegriffe verwenden. Tests nach überprüfbarem Verhalten benennen.
- Zentrale Skills verwenden kleine Buchstaben und Bindestriche. Entscheidungen heißen ADR-NNNN-kurzer-name.md. Offene Widersprüche vor der Bearbeitung über die Projektleitung klären.

## Folgen und Prüfung

Die Prüfung der Zeilenzahl läuft am Git-Stand vor Test und Freigabe. Binärdaten werden dabei ausgelassen. Die Bewertung von Namen, auskommentierter Logik, Zusammenhalt und Testqualität ist Aufgabe des Reviews. Große, unteilbare Fremdformate erfordern eine geklärte Regeländerung vor der Bearbeitung.
