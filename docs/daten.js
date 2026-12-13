// Erzeugt mit tools/docs.py aus der Architekturkarte und den mitgelieferten Regeln.
const FACTORY = {
  repo: {
    "url": "https://github.com/GodModeAI2025/SW_Factory",
    "revision": "9f033a91b5f2406c36e9f02941a3c007958aa881"
  },
  viewer: {
    "start": 42,
    "end": 238481,
    "sha256": "5d0d11c357df9d5347cb1e96f7d456963c10b7f016445b421b2a6d183958a2e1"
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
      "explanation": "In Herdr startest du mit ./hf die Meta. Vor der Bestätigung siehst du Modell und Zugang. Mit »ja CODE« erlaubst du genau einen Vorschlag. Bei einem neuen Auftrag der Leitung klärst du Ziel, Grenzen, Sonderfall und Abnahme nacheinander.",
      "sources": [
        {"path": "hf", "line": 17, "end_line": 23, "label": "Startvorschau im Hauptordner"},
        {"path": "src/proposals.py", "line": 161, "end_line": 181, "label": "Eine Freigabe prüfen"},
        {"path": "src/budget.py", "line": 230, "end_line": 236, "label": "Modell und Denkstufe an die Freigabe binden"},
        {"path": "src/workflow.py", "line": 29, "end_line": 67, "label": "Den Auftrag in vier Fragen klären"}
      ],
      "row": 0,
      "col": 1
    },
    {
      "id": "leitung",
      "type": "backend",
      "label": "Orchestratoren",
      "sublabel": "Meta und Projektleitung",
      "explanation": "Die Meta behält die freigegebenen Projekte im Blick. Die Projektleitung koordiniert erforderliche Fachrollen und vermittelt Rückfragen. Rein lokale Projekte meldet der Leitstand ausschließlich einer lokalen Meta.",
      "sources": [
        {"path": "src/control.py", "line": 156, "end_line": 175, "label": "Meta oder Projektleitung wählen"},
        {"path": "src/control.py", "line": 176, "end_line": 207, "label": "Übersicht und Projektauftrag trennen"},
        {"path": "src/proposals.py", "line": 123, "end_line": 154, "label": "Vorschläge im Leitstand sammeln"},
        {"path": "src/teams.py", "line": 51, "end_line": 84, "label": "Zentrale und lokale Fachrollen einrichten"}
      ],
      "row": 0,
      "col": 0
    },
    {
      "id": "leitstand",
      "type": "backend",
      "label": "Leitstand",
      "sublabel": "Steuert Herdr",
      "explanation": "Der Leitstand prüft Vorschläge, verfolgt Arbeitsschritte und sammelt Rückmeldungen. Wird eine Grenze knapp, sichert er den Stand. Ein optionales Zeitlimit gilt für alle Arbeitersitzungen des Auftrags zusammen.",
      "sources": [
        {"path": "src/watch.py", "line": 213, "end_line": 247, "label": "Leitstand und Takt"},
        {"path": "src/watch.py", "line": 23, "end_line": 54, "label": "Sitzung beobachten und Übergabe anfordern"},
        {"path": "src/supervision.py", "line": 238, "end_line": 261, "label": "Zeit und bekannte Limits prüfen"},
        {"path": "src/activity.py", "line": 118, "end_line": 135, "label": "Fortschritt ohne Werkzeugtexte festhalten"},
        {"path": "src/time_limit.py", "line": 25, "end_line": 67, "label": "Arbeitszeit je Auftrag begrenzen"}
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
      "explanation": "Der Leitstand prüft Dateien, gemeinsam genutzte Ressourcen, freie Plätze, CPU, RAM und I/O. Ein bestätigter Warteschlangeneintrag bleibt bei einem Konflikt stehen. Der Modellstart braucht eine eigene Freigabe.",
      "sources": [
        {"path": "src/board.py", "line": 134, "end_line": 168, "label": "Konflikte vor dem Start erkennen"},
        {"path": "src/capacity.py", "line": 114, "end_line": 132, "label": "Messwerte mit den Grenzen vergleichen"},
        {"path": "src/skill_library.py", "line": 119, "end_line": 174, "label": "Rolle, Modell und Skills bestimmen"},
        {"path": "src/scheduling.py", "line": 26, "end_line": 55, "label": "Warteschlange vor jeder Vergabe neu prüfen"},
        {"path": "src/toolchain.py", "line": 173, "end_line": 195, "label": "Angeforderte Laufzeit bestätigen"}
      ],
      "row": 2,
      "col": 0
    },
    {
      "id": "arbeit",
      "type": "backend",
      "label": "Arbeitskopie",
      "sublabel": "Pro Auftrag getrennt",
      "explanation": "Für jeden Auftrag entsteht eine eigene Kopie unter dem Projektnamen. Test und Review arbeiten in Lesekopien. Jede Sitzung bekommt ein privates HOME, ausgewählte Skills und bei Bedarf eine geprüfte Laufzeit. Ein offenes Gespräch lässt sich im selben Terminal fortsetzen.",
      "sources": [
        {"path": "src/workers.py", "line": 88, "end_line": 130, "label": "Arbeitsordner und Skills vorbereiten"},
        {"path": "src/workers.py", "line": 146, "end_line": 199, "label": "Prüfen, sichern und Herdr beauftragen"},
        {"path": "src/session_runner.py", "line": 236, "end_line": 285, "label": "Sitzung, HOME und Modellweg binden"},
        {"path": "src/workers.py", "line": 202, "end_line": 239, "label": "Im gleichen Terminal fortsetzen"},
        {"path": "src/runtime_files.py", "line": 70, "end_line": 92, "label": "Freigegebene Werkzeuge kopieren"}
      ],
      "row": 2,
      "col": 1
    },
    {
      "id": "modell",
      "type": "cloud",
      "label": "Modellzugang",
      "sublabel": "API oder lokales Modell",
      "explanation": "Die Vermittlung lässt nur die gewählte Modellverbindung zu. Die Factory prüft dabei Rolle, Denkstufe und Budget. Cloud-APIs und lokale Modelle sind getrennt. Persönliche Fragen gibst du selbst an Claude Code oder Codex weiter.",
      "sources": [
        {"path": "src/model_bridge.py", "line": 19, "end_line": 53, "label": "Zugelassene Modellwege"},
        {"path": "src/model_bridge.py", "line": 142, "end_line": 181, "label": "Denkstufe und Ausgabe begrenzen"},
        {"path": "src/budget.py", "line": 181, "end_line": 200, "label": "API-Versuch vor dem Versand reservieren"},
        {"path": "src/supervision.py", "line": 29, "end_line": 53, "label": "Persönliche Rückfrage vorbereiten"}
      ],
      "row": 2,
      "col": 2
    },
    {
      "id": "journal",
      "type": "database",
      "label": "Projektjournal",
      "sublabel": "factory/stand",
      "explanation": "Auftrag, Fachrollen und Übergaben liegen im jeweiligen Projekt unter factory/ auf einem eigenen lokalen Git-Zweig. Der Leitstand hält den geprüften Stand und Modellwechsel fest. Nach einer Unterbrechung prüft er, ob die bisherige Sitzung beendet ist.",
      "sources": [
        {"path": "src/project_journal.py", "line": 224, "end_line": 267, "label": "Journal und lokalen Zweig aktualisieren"},
        {"path": "src/journal_git.py", "line": 11, "end_line": 17, "label": "Zweig und erlaubte Dateien"},
        {"path": "src/workers.py", "line": 151, "end_line": 173, "label": "Modellwechsel und Freigabe festhalten"},
        {"path": "src/teams.py", "line": 87, "end_line": 98, "label": "Ursprüngliche Vorgaben festhalten"},
        {"path": "src/scheduling.py", "line": 86, "end_line": 102, "label": "Unterbrochene Sitzung sichern"}
      ],
      "row": 1,
      "col": 0
    },
    {
      "id": "abnahme",
      "type": "frontend",
      "label": "Abnahme",
      "sublabel": "Ein geprüfter Commit",
      "explanation": "Du kannst Änderungen zeilenweise vergleichen. Muss und Soll führen zu Nacharbeit. Nach zwei Rückgaben entscheidest du, wie es weitergeht. Erst wenn Pflichtrollen, Test, unabhängiges Urteil und Abnahme zum Stand passen, ist der Patch verfügbar.",
      "sources": [
        {"path": "src/board.py", "line": 178, "end_line": 205, "label": "Test an den Commit binden"},
        {"path": "src/board.py", "line": 207, "end_line": 230, "label": "Review und lokale Abnahme bis zum Patch"},
        {"path": "src/workflow.py", "line": 76, "end_line": 101, "label": "Nacharbeit und Eskalation steuern"},
        {"path": "src/teams.py", "line": 117, "end_line": 132, "label": "Pflichtrollen für diesen Stand prüfen"},
        {"path": "src/diff_view.py", "line": 106, "end_line": 117, "label": "Private Vergleichsansicht erzeugen"}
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
