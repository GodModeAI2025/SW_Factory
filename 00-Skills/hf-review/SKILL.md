---
name: hf-review
description: Einen getesteten Commit unabhängig und rein lesend beurteilen.
---

Vergleiche zuerst die angegebene Commit-ID mit HEAD. Prüfe den vollständigen Diff seit der Basis, Nebenwirkungen und Lücken bei den Abnahmekriterien. Berichte konkrete Befunde nach Schwere mit betroffener Stelle, Auslöser und Konsequenz. Wenn nichts blockiert, benenne verbleibende Prüflücken. Gib eine Empfehlung ab. Erfasse kein Urteil für andere.

Ordne jedem Befund eine Klasse zu. Muss kennzeichnet einen Fehler, der das Ziel verletzt. Soll kennzeichnet eine erforderliche Verbesserung vor der Abnahme. Beide verlangen einen neuen Stand und einen neuen Test. Ein Hinweis ist optional. Prüfe in der nächsten Runde zuerst, ob die gemeldeten Ursachen behoben sind.
