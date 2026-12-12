// Erzeugt mit tools/docs.py aus der Architekturkarte und den mitgelieferten Regeln.
const FACTORY = {
  repo: {
    "url": "https://github.com/GodModeAI2025/SW_Factory",
    "revision": "3e026b7467827f3e63e84839d8dd0a4cb76bd259"
  },
  viewer: {
    "start": 42,
    "end": 238460,
    "sha256": "251993a7f91c36db0e07d198119dadf49f53de82d9640f461c9bf461a4258bcd"
  },
  regeln: {
    "handoff_nach_minuten": 20,
    "handoff_ab_verbrauch_prozent": 85,
    "takt_sekunden": 30,
    "issue_sekunden": 120
  },
  rollen: {
    "meta": {
      "cli": "opencode",
      "modell": "opus",
      "denkstufe": "high",
      "modus": "plan",
      "skills": [
        "hf-meta"
      ]
    },
    "orchestrator": {
      "cli": "opencode",
      "modell": "opus",
      "denkstufe": "high",
      "modus": "plan",
      "skills": [
        "hf-orchestrator"
      ]
    },
    "architekt": {
      "cli": "opencode",
      "modell": "opus",
      "denkstufe": "high",
      "modus": "plan",
      "skills": [
        "hf-architektur"
      ]
    },
    "entwickler": {
      "cli": "opencode",
      "modell": "sonnet",
      "denkstufe": "medium",
      "modus": "build",
      "skills": [
        "hf-entwicklung"
      ]
    },
    "tester": {
      "cli": "codex",
      "modell": null,
      "denkstufe": "high",
      "modus": "test",
      "skills": [
        "hf-tests"
      ]
    },
    "reviewer": {
      "cli": "codex",
      "modell": null,
      "denkstufe": "high",
      "modus": "review",
      "skills": [
        "hf-review"
      ]
    }
  },
  immer: [
    "hf-basis"
  ],
  dateitypen: {
    "hf-python": [
      ".py",
      ".pyi"
    ],
    "hf-swift": [
      ".swift",
      ".xctestplan",
      ".pbxproj"
    ],
    "hf-web": [
      ".js",
      ".jsx",
      ".ts",
      ".tsx",
      ".html",
      ".css",
      ".vue",
      ".svelte"
    ]
  },
  bausteine: [
    {
      "id": "start",
      "type": "frontend",
      "label": "Dein Terminal",
      "sublabel": "./hf im Hauptordner",
      "explanation": "Du siehst vor dem Start der Meta, welches Modell und welcher Zugang vorgesehen sind. Bei einem Vorschlag bestätigst du mit »ja CODE« genau den geprüften Schritt. Wenn sich der Modellzugang ändert, brauchst du eine neue Freigabe.",
      "sources": [
        {"path": "hf", "line": 17, "end_line": 23, "label": "Startvorschau im Hauptordner"},
        {"path": "src/proposals.py", "line": 152, "end_line": 172, "label": "Eine Freigabe prüfen"},
        {"path": "src/budget.py", "line": 212, "end_line": 218, "label": "Modell und Denkstufe an die Freigabe binden"}
      ],
      "row": 0,
      "col": 1
    },
    {
      "id": "leitung",
      "type": "backend",
      "label": "Orchestratoren",
      "sublabel": "Meta und Projektleitung",
      "explanation": "Die Meta sieht die für sie freigegebenen Projekte. Rein lokale Projekte meldet der Leitstand nur an eine lokale Meta. Die Projektleitung startet auf Wunsch im Ordner factory/ ihres Projekts. Beide Leitungen schlagen Schritte vor.",
      "sources": [
        {"path": "src/control.py", "line": 145, "end_line": 166, "label": "Meta oder Projektleitung wählen"},
        {"path": "src/control.py", "line": 167, "end_line": 193, "label": "Übersicht und Projektauftrag trennen"},
        {"path": "src/proposals.py", "line": 114, "end_line": 145, "label": "Vorschläge im Leitstand sammeln"}
      ],
      "row": 0,
      "col": 0
    },
    {
      "id": "leitstand",
      "type": "backend",
      "label": "Leitstand",
      "sublabel": "Steuert Herdr",
      "explanation": "Der Leitstand zeigt dir Vorschläge und beobachtet die Sitzungen. Bei knappem Budget oder nach Ablauf des Zeitfensters sichert er den Stand. Solange noch eine Anfrage möglich ist, kann er den Arbeiter zusätzlich um eine fachliche Übergabe bitten.",
      "sources": [
        {"path": "src/watch.py", "line": 201, "end_line": 235, "label": "Leitstand und Takt"},
        {"path": "src/watch.py", "line": 21, "end_line": 48, "label": "Sitzung beobachten und Übergabe anfordern"},
        {"path": "src/supervision.py", "line": 217, "end_line": 238, "label": "Zeit und bekannte Limits prüfen"}
      ],
      "row": 1,
      "col": 1
    },
    {
      "id": "issues",
      "type": "external",
      "label": "GitHub Issues",
      "sublabel": "Optional je Projekt",
      "explanation": "Du kannst eine Frage mit einem Issue verknüpfen. Der Leitstand prüft das GitHub-Konto und liest passende Antworten. Bei einem Widerspruch bleibt die Frage offen. Persönliche Rückfragen sind vom Versand ausgeschlossen.",
      "sources": [
        {"path": "src/issue_ops.py", "line": 9, "end_line": 17, "label": "Projekt und GitHub-Konto abgleichen"},
        {"path": "src/issue_ops.py", "line": 20, "end_line": 42, "label": "Versand und persönliche Fragen trennen"},
        {"path": "src/issue_ops.py", "line": 45, "end_line": 64, "label": "Antworten für verknüpfte Fragen lesen"}
      ],
      "row": 0,
      "col": 2
    },
    {
      "id": "pruefung",
      "type": "security",
      "label": "Startprüfung",
      "sublabel": "Dateien, Last, Skills",
      "explanation": "Die Factory vergleicht Dateien und gemeinsame Ressourcen mit laufenden Aufträgen. Sie prüft CPU-Last, RAM, freien Speicher und I/O. Die Rolle legt CLI, Modell, Denkstufe und Skills fest. Anschließend gelten die Zugangsregeln des Projekts.",
      "sources": [
        {"path": "src/board.py", "line": 120, "end_line": 152, "label": "Konflikte vor dem Start erkennen"},
        {"path": "src/capacity.py", "line": 114, "end_line": 132, "label": "Messwerte mit den Grenzen vergleichen"},
        {"path": "src/skill_library.py", "line": 119, "end_line": 152, "label": "Rolle, Modell und Skills bestimmen"}
      ],
      "row": 2,
      "col": 0
    },
    {
      "id": "arbeit",
      "type": "backend",
      "label": "Arbeitskopie",
      "sublabel": "Pro Auftrag getrennt",
      "explanation": "Die Entwicklung arbeitet in einer eigenen Kopie mit dem Projektnamen. Architektur, Test und Review lesen separate Kopien. Jede Sitzung bekommt ein privates HOME und die ausgewählten Skills. Rückfragen gehen über Herdr an den Leitstand.",
      "sources": [
        {"path": "src/workers.py", "line": 70, "end_line": 105, "label": "Arbeitsordner und Skills vorbereiten"},
        {"path": "src/workers.py", "line": 118, "end_line": 168, "label": "Prüfen, sichern und Herdr beauftragen"},
        {"path": "src/session_runner.py", "line": 228, "end_line": 259, "label": "Sitzung, HOME und Modellweg binden"}
      ],
      "row": 2,
      "col": 1
    },
    {
      "id": "modell",
      "type": "cloud",
      "label": "Modellzugang",
      "sublabel": "API oder lokales Modell",
      "explanation": "Die Vermittlung erlaubt nur die ausgewählte Modellverbindung. OpenCode erreicht Anthropic, OpenAI oder einen lokalen Server. Codex nutzt die OpenAI-API. Jeder API-Versuch zählt gegen das Projekt- und das Rollenlimit. Persönliche Logins bleiben außen vor.",
      "sources": [
        {"path": "src/model_bridge.py", "line": 19, "end_line": 53, "label": "Zugelassene Modellwege"},
        {"path": "src/model_bridge.py", "line": 158, "end_line": 181, "label": "Denkstufe und Ausgabe begrenzen"},
        {"path": "src/budget.py", "line": 167, "end_line": 185, "label": "API-Versuch vor dem Versand reservieren"}
      ],
      "row": 2,
      "col": 2
    },
    {
      "id": "journal",
      "type": "database",
      "label": "Projektjournal",
      "sublabel": "factory/stand",
      "explanation": "Der Leitstand hält Aufträge und Übergaben im jeweiligen Projekt unter factory/ fest. Bei einem Modellwechsel stehen dort auch Grund und Freigabe. Git führt das Journal auf dem eigenen lokalen Zweig factory/stand. Der Codezweig bleibt unverändert.",
      "sources": [
        {"path": "src/project_journal.py", "line": 218, "end_line": 255, "label": "Journal und lokalen Zweig aktualisieren"},
        {"path": "src/journal_git.py", "line": 11, "end_line": 15, "label": "Zweig und erlaubte Dateien"},
        {"path": "src/workers.py", "line": 122, "end_line": 144, "label": "Modellwechsel und Freigabe festhalten"}
      ],
      "row": 1,
      "col": 0
    },
    {
      "id": "abnahme",
      "type": "frontend",
      "label": "Abnahme",
      "sublabel": "Ein geprüfter Commit",
      "explanation": "Die Factory bindet Testergebnis und positives Review an denselben Commit. Du nimmst genau diesen Stand ab. Danach kann der Leitstand einen Patch schreiben. Ob du ihn übernimmst oder veröffentlichst, entscheidest du separat.",
      "sources": [
        {"path": "src/board.py", "line": 170, "end_line": 193, "label": "Test an den Commit binden"},
        {"path": "src/board.py", "line": 195, "end_line": 218, "label": "Review und lokale Abnahme bis zum Patch"}
      ],
      "row": 1,
      "col": 2
    }
  ],
  verbindungen: [
    {"id": "leitung-leitstand", "from": "leitung", "to": "leitstand", "label": "Vorschlag", "variant": "default", "fromSide": "bottom", "toSide": "top", "path": "M151 127 V160 Q151 171 162 171 H441 Q452 171 452 182 V212"},
    {"id": "start-leitstand", "from": "start", "to": "leitstand", "label": "Freigabe", "variant": "emphasis", "fromSide": "bottom", "toSide": "top", "route": "straight", "path": "M490 127 V212"},
    {"id": "issues-leitstand", "from": "issues", "to": "leitstand", "label": "Antwort", "variant": "dashed", "fromSide": "bottom", "toSide": "top", "path": "M829 127 V160 Q829 171 818 171 H539 Q528 171 528 182 V212"},
    {"id": "leitstand-pruefung", "from": "leitstand", "to": "pruefung", "label": "Auftrag", "variant": "emphasis", "fromSide": "bottom", "toSide": "top", "path": "M490 307 V339 Q490 350 479 350 H162 Q151 350 151 361 V392"},
    {"id": "pruefung-arbeit", "from": "pruefung", "to": "arbeit", "label": "Start", "variant": "emphasis", "path": "M267 440 H373"},
    {"id": "arbeit-modell", "from": "arbeit", "to": "modell", "label": "Anfrage", "variant": "default", "path": "M606 440 H712"},
    {"id": "leitstand-journal", "from": "leitstand", "to": "journal", "label": "Übergabe", "variant": "default", "path": "M374 260 H268"},
    {"id": "leitstand-abnahme", "from": "leitstand", "to": "abnahme", "label": "Test und Review", "variant": "default", "path": "M606 260 H712"}
  ],
};
