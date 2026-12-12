// Erzeugt mit tools/docs.py aus der Architekturkarte und den mitgelieferten Regeln.
const FACTORY = {
  repo: {
    "url": "https://github.com/GodModeAI2025/SW_Factory",
    "revision": "bcf04f6bf266e91c1bf21d6dcbfcb9ef810d575f"
  },
  viewer: {
    "start": 42,
    "end": 238392,
    "sha256": "c5e2465f4e6b4c2f4c814a6d43ce865cfca311472ed5acb31a5ac19879466675"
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
      "modus": "plan",
      "skills": [
        "hf-meta"
      ]
    },
    "orchestrator": {
      "cli": "opencode",
      "modell": "opus",
      "modus": "plan",
      "skills": [
        "hf-orchestrator"
      ]
    },
    "architekt": {
      "cli": "opencode",
      "modell": "opus",
      "modus": "plan",
      "skills": [
        "hf-architektur"
      ]
    },
    "entwickler": {
      "cli": "opencode",
      "modell": "sonnet",
      "modus": "build",
      "skills": [
        "hf-entwicklung"
      ]
    },
    "tester": {
      "cli": "codex",
      "modell": null,
      "modus": "test",
      "skills": [
        "hf-tests"
      ]
    },
    "reviewer": {
      "cli": "codex",
      "modell": null,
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
      "explanation": "Du startest den Leitstand in Herdr und bestätigst den Start der Meta. Für einen vorgeschlagenen Schritt gibst du »ja CODE« oder »nein CODE« ein. Der Code gilt nur für diesen einen Vorschlag.",
      "sources": [
        {"path": "hf", "line": 17, "end_line": 23, "label": "Start im Hauptordner"},
        {"path": "src/proposals.py", "line": 117, "end_line": 135, "label": "Eine Freigabe prüfen"}
      ],
      "row": 0,
      "col": 1
    },
    {
      "id": "leitung",
      "type": "backend",
      "label": "Orchestratoren",
      "sublabel": "Meta und Projektleitung",
      "explanation": "Die Meta bekommt eine Übersicht der registrierten Projekte. Erst bei Bedarf kommt die Leitung eines Projekts hinzu. Sie arbeitet in dessen Ordner factory/. Beide schlagen Schritte vor. Der Leitstand prüft und führt sie nach deiner Freigabe aus.",
      "sources": [
        {"path": "src/control.py", "line": 134, "end_line": 160, "label": "Meta oder Projektleitung wählen"},
        {"path": "src/control.py", "line": 162, "end_line": 183, "label": "Übersicht und Projektauftrag trennen"},
        {"path": "src/proposals.py", "line": 90, "end_line": 115, "label": "Vorschläge im Leitstand sammeln"}
      ],
      "row": 0,
      "col": 0
    },
    {
      "id": "leitstand",
      "type": "backend",
      "label": "Leitstand",
      "sublabel": "Steuert Herdr",
      "explanation": "Der Leitstand startet die Meta, zeigt dir Vorschläge und beobachtet Sitzungen. Bei einem knappen Limit oder nach Ablauf des Zeitfensters sichert er den Stand. Wenn die Sitzung antworten kann, fordert er zusätzlich eine fachliche Übergabe an.",
      "sources": [
        {"path": "src/watch.py", "line": 192, "end_line": 226, "label": "Leitstand und Takt"},
        {"path": "src/watch.py", "line": 20, "end_line": 46, "label": "Sitzung beobachten und Übergabe anfordern"},
        {"path": "src/supervision.py", "line": 169, "end_line": 184, "label": "Zeit und bekannte Limits prüfen"}
      ],
      "row": 1,
      "col": 1
    },
    {
      "id": "issues",
      "type": "external",
      "label": "GitHub Issues",
      "sublabel": "Optional je Projekt",
      "explanation": "Du kannst eine Frage mit einem Issue verknüpfen. Der Leitstand prüft das GitHub-Konto und liest passende Antworten. Bei einem Widerspruch bleibt die Frage offen. Die Arbeits-CLI erhält keinen GitHub-Zugang.",
      "sources": [
        {"path": "src/issue_ops.py", "line": 9, "end_line": 17, "label": "Projekt und GitHub-Konto abgleichen"},
        {"path": "src/issue_ops.py", "line": 44, "end_line": 63, "label": "Antworten für verknüpfte Fragen lesen"},
        {"path": "src/watch.py", "line": 131, "end_line": 145, "label": "Rückmeldungen zuordnen"}
      ],
      "row": 0,
      "col": 2
    },
    {
      "id": "pruefung",
      "type": "security",
      "label": "Startprüfung",
      "sublabel": "Dateien, Last, Skills",
      "explanation": "Die Factory vergleicht Dateien und gemeinsame Ressourcen mit laufenden Aufträgen. Sie prüft CPU-Last, RAM, freien Speicher und I/O. Fehlt ein Messwert oder ist eine Grenze erreicht, wartet der Auftrag. Die Rolle legt CLI, Modell und Skills fest.",
      "sources": [
        {"path": "src/board.py", "line": 120, "end_line": 152, "label": "Konflikte vor dem Start erkennen"},
        {"path": "src/capacity.py", "line": 114, "end_line": 132, "label": "Messwerte mit den Grenzen vergleichen"},
        {"path": "src/skill_library.py", "line": 108, "end_line": 143, "label": "Rolle, Modell und Skills bestimmen"}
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
        {"path": "src/workers.py", "line": 55, "end_line": 92, "label": "Arbeitsordner und Skills vorbereiten"},
        {"path": "src/workers.py", "line": 105, "end_line": 145, "label": "Prüfen, sichern und Herdr beauftragen"},
        {"path": "src/session_runner.py", "line": 181, "end_line": 207, "label": "Sitzung, HOME und Modellweg binden"}
      ],
      "row": 2,
      "col": 1
    },
    {
      "id": "modell",
      "type": "cloud",
      "label": "Modellzugang",
      "sublabel": "API oder lokales Modell",
      "explanation": "Ein lokaler Vermittler lässt nur die konfigurierte Modellverbindung zu. OpenCode kann Anthropic, OpenAI oder einen lokalen Endpunkt nutzen. Codex nutzt hier die OpenAI-API. Ein Wechsel setzt das Ende der bisherigen Sitzung und ein neues Profil voraus.",
      "sources": [
        {"path": "src/model_bridge.py", "line": 17, "end_line": 40, "label": "Zugelassene Modellwege"},
        {"path": "src/session_runner.py", "line": 193, "end_line": 207, "label": "Vermittler und Prozessschutz starten"},
        {"path": "src/workers.py", "line": 55, "end_line": 74, "label": "Übernahme vorbereiten"}
      ],
      "row": 2,
      "col": 2
    },
    {
      "id": "journal",
      "type": "database",
      "label": "Projektjournal",
      "sublabel": "factory/stand",
      "explanation": "Der Leitstand hält Aufträge und Übergaben im jeweiligen Projekt fest. Du findest sie unter factory/. Git führt den Stand auf dem eigenen lokalen Zweig factory/stand. Der Codezweig bleibt unverändert. Das Journal enthält keine vollständige Arbeitskopie.",
      "sources": [
        {"path": "src/board.py", "line": 90, "end_line": 97, "label": "Stand dem richtigen Projekt zuordnen"},
        {"path": "src/project_journal.py", "line": 237, "end_line": 254, "label": "Journal und lokalen Zweig aktualisieren"},
        {"path": "src/journal_git.py", "line": 11, "end_line": 15, "label": "Zweig und erlaubte Dateien"}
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
        {"path": "src/board.py", "line": 168, "end_line": 192, "label": "Test an den Commit binden"},
        {"path": "src/board.py", "line": 193, "end_line": 216, "label": "Review und lokale Abnahme bis zum Patch"}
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
