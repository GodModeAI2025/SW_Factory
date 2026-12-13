"use strict";

(() => {
  const box = document.getElementById("rundgang");
  const steps = [
    {
      label: "Auftrag klären", state: "Wartet auf dich",
      title: "Was soll bei einem fehlenden Betrag im Export stehen?",
      text: "Du möchtest ein leeres Feld. Ein echter Betrag von 0,00 soll sichtbar bleiben. Die Leitung klärt Ziel, Grenzen, Sonderfall und Abnahme nacheinander.",
      proof: "Jede Antwort kommt ins Projektjournal. Erst nach der vierten Antwort lässt sich ein Arbeitsplatz reservieren.",
      command: "./hf antwort HF-A1830F10-Q1 'Fehlende Beträge als leeres Feld exportieren.'"
    },
    {
      label: "Team ansehen", state: "Bereit",
      title: "Wer prüft die Zahlen?",
      text: "Für Rechnung war die Fachrolle zahlencheck schon vor Auftragseingang als Pflichtrolle eingerichtet. Sie übernimmt das Modell und die Leserechte der Review-Rolle und bekommt den ausgewählten Python-Skill.",
      proof: "Die Besetzung steht im Auftrag. Spätere Änderungen am Team gelten für neue Aufträge.",
      command: "./hf team --projekt Rechnung"
    },
    {
      label: "Platz reservieren", state: "Eingereiht",
      title: "Zwei Aufträge brauchen dieselbe Datei.",
      text: "Ein anderer Auftrag bearbeitet noch export.py. Der Leitstand wartet mit dieser Reservierung und prüft unabhängig davon die übrigen Projekte. Vor dem Start misst er auch Speicher, CPU-Last und I/O.",
      proof: "Sobald der Platz frei ist, kann der bestätigte Leitstand reservieren. Der Modellstart braucht eine eigene Freigabe.",
      command: "./hf warteschlange"
    },
    {
      label: "Laufzeit prüfen", state: "Rückfrage",
      title: "Für die Tests fehlt Python 3.12.",
      text: "Die Entwicklung meldet Version und Grund. Du kannst ein geprüftes Paket im Projekt bereitstellen, eine vorhandene Version nachweisen oder einen anderen Weg vereinbaren.",
      proof: "Der Befehl zeigt den Ablageort und nach dem Einfügen die Prüfsumme. Die Freigabe gilt nur für diesen Auftrag.",
      command: "./hf laufzeit HF-A1830F10"
    },
    {
      label: "Fortschritt lesen", state: "Aktiv",
      title: "Schritt 3 von 5 · Tests ausführen",
      text: "Der Leitstand erkennt Schritte aus Aufgabenlisten, Werkzeugaufrufen oder einer kurzen Rollenmeldung. Du siehst die Tätigkeit neben Laufzeit und Verbrauch. Fehlen Angaben, bleibt der Fortschritt offen.",
      proof: "Eine gemeldete Testaktivität ist noch kein erfolgreicher Prüflauf. Der Leitstand prüft den Commit separat.",
      command: "./hf statistik --projekt Rechnung --verlauf"
    },
    {
      label: "Arbeit übergeben", state: "Übergabe",
      title: "Das Anfragenbudget wird knapp.",
      text: "Die Factory sichert den Stand in Rechnung/factory/. Im gleichen offenen Gespräch kannst du einen Hinweis geben. Für einen Wechsel beendet die bisherige Sitzung zuerst ihre Arbeit.",
      proof: "Ein anderes Modell erhält einen neuen Brief und ein eigenes Profil. Dieser Befehl sichert den aktuellen Stand lokal.",
      command: "./hf handoff HF-A1830F10"
    },
    {
      label: "Ergebnis abnehmen", state: "Geprüft",
      title: "Leere Felder bleiben leer. Null bleibt sichtbar.",
      text: "Im ersten Review fehlte der Test für 0,00. Nach der Korrektur haben der neue Commit, der Test und die Pflichtprüfung zusammengepasst. Nach zwei Rückgaben würdest du über die weitere Arbeit entscheiden.",
      proof: "Du prüfst die Commit-ID. Erst nach deiner Abnahme kannst du den Patch exportieren. Das Projekt bleibt auf seinem bisherigen Code-Stand.",
      command: "./hf zeige HF-A1830F10"
    }
  ];
  function element(tag, name, text) {
    const node = document.createElement(tag);
    node.className = name;
    if (text) node.textContent = text;
    return node;
  }
  function button(name, text, action) {
    const item = element("button", name, text);
    item.type = "button";
    item.addEventListener("click", action);
    return item;
  }
  let index = 0;
  const sidebar = element("div", "reise-schritte");
  sidebar.setAttribute("role", "group");
  sidebar.setAttribute("aria-label", "Station im Beispiel auswählen");
  const card = element("article", "reise-feld");
  const heading = element("div", "reise-kopf mono");
  const counter = element("span", "reise-nr");
  const state = element("span", "reise-status");
  heading.append(counter, state);
  const panel = element("div", "reise-inhalt");
  panel.id = "station";
  panel.setAttribute("aria-live", "polite");
  panel.setAttribute("aria-atomic", "true");
  const title = element("h3", "");
  const detail = element("p", "");
  const proof = element("p", "reise-beleg");
  const cmd = element("code", "reise-befehl");
  panel.append(title, detail, proof, cmd);
  const footer = element("div", "reise-steuerung");
  const back = button("reise-zurueck", "← Zurück", () => select(index - 1));
  const next = button("btn", "", () => select((index + 1) % steps.length));
  footer.append(back, next);
  card.append(heading, panel, footer);
  const choices = steps.map((step, n) => {
    const pick = button("reise-wahl", "", () => select(n));
    pick.setAttribute("aria-controls", panel.id);
    pick.setAttribute("aria-label", (n + 1) + " · " + step.label);
    pick.append(element("span", "reise-zahl", "0" + (n + 1)), element("span", "reise-text", step.label));
    sidebar.append(pick);
    return pick;
  });
  function select(n) {
    const step = steps[n];
    if (!step) return;
    index = n;
    choices.forEach((choice, i) => choice.setAttribute("aria-pressed", String(n === i)));
    counter.textContent = (n + 1) + "/" + steps.length + " · " + step.label;
    state.textContent = step.state;
    title.textContent = step.title;
    detail.textContent = step.text;
    proof.textContent = step.proof;
    cmd.textContent = step.command;
    back.disabled = n === 0;
    next.textContent = n + 1 === steps.length ? "Noch einmal ↺" : "Weiter →";
  }
  sidebar.addEventListener("keydown", event => {
    const delta = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[event.key];
    if (!delta) return;
    event.preventDefault();
    select((index + delta + steps.length) % steps.length);
    choices[index].focus();
  });
  select(0);
  box.append(sidebar, card);

  const demo = document.getElementById("adr-demo");
  const origin = element("div", "adr-weg");
  origin.append(element("p", "mono", "Beispiel · Rechnung"));
  const list = element("ol", "");
  const checkpoints = [
    ["Entwicklung", "Im Export weichen Summen um einen Cent ab. Das Team schlägt eine einheitliche Regel vor."],
    ["Projektleitung", "Der Skill github-prior-art prüft zuerst vorhandene Lösungen. Ganze Cent reichen hier aus. Eine Suche auf GitHub müsstest du separat bestätigen."],
    ["Meta", "Sie prüft die Projektregeln, vergleicht Alternativen und legt dir einen konkreten Test vor."]
  ];
  for (const [label, body] of checkpoints) {
    const item = element("li", "");
    item.append(element("strong", "", label), element("p", "", body));
    list.append(item);
  }
  origin.append(list);
  const panelAdr = element("article", "adr-feld");
  const decision = element("div", "adr-inhalt");
  decision.setAttribute("aria-live", "polite");
  decision.setAttribute("aria-atomic", "true");
  const badge = element("p", "mono adr-status");
  const rule = element("h3", "");
  const detailAdr = element("p", "");
  const evidence = element("p", "adr-probe");
  const location = element("code", "adr-befehl");
  decision.append(badge, rule, detailAdr, evidence, location);
  const actions = element("div", "adr-aktionen");
  const yes = button("btn main", "Freigeben", () => show("active"));
  const no = button("btn", "Zurückgeben", () => show("returned"));
  const reset = button("btn", "Erneut entscheiden ↺", () => show("pending"));
  actions.append(yes, no, reset);
  const hint = element("p", "adr-hinweis", "Simulation ohne Git- oder Modellzugriff");
  panelAdr.append(decision, actions, hint);
  demo.append(origin, panelAdr);
  const outcomes = {
    pending: [
      "Geprüft · Entscheidung offen", "Eurobeträge in Cent speichern",
      "Vorschlag für Rechnung. Eine ganze Zahl vermeidet Rundungsfehler beim Addieren. Vorhandene Beträge müssen einmalig umgerechnet werden.",
      "Prüfregel der Meta · Zehn Positionen zu je 0,10 € ergeben im Export genau 1,00 €.",
      "./hf vorschlaege"
    ],
    active: [
      "Freigegeben · Nur für Rechnung", "Die Regel gilt für dieses Projekt.",
      "Der Leitstand speichert die Entscheidung mit dem geprüften Inhalt im Projektjournal. Der Codezweig und das zweite Projekt bleiben unverändert.",
      "Beim nächsten Start erhalten die Meta, die zuständige Leitung und die Arbeiter die Regel. Ältere Leitungen müssen zuerst neu starten.",
      "Rechnung/factory/ADRs/ADR-5000-eurobetraege-in-cent-speichern.md"
    ],
    returned: [
      "Zurückgegeben · Regel inaktiv", "Wie behandeln wir Gutschriften?",
      "Dein Hinweis geht an die Meta und die Projektleitung. Das Team ergänzt einen Test für negative Beträge.",
      "Die neue Fassung durchläuft die Prüfung erneut. Der frühere Freigabecode gilt dafür nicht. Beide Projekte arbeiten mit ihren bisherigen Regeln.",
      "./hf adr"
    ]
  };
  function show(stage, focus = true) {
    const [label, heading, explanation, outcome, path] = outcomes[stage];
    demo.dataset.stage = stage;
    badge.textContent = label;
    rule.textContent = heading;
    detailAdr.textContent = explanation;
    evidence.textContent = outcome;
    location.textContent = path;
    yes.hidden = no.hidden = stage !== "pending";
    reset.hidden = !yes.hidden;
    if (focus) (yes.hidden ? reset : yes).focus({preventScroll: true});
  }
  show("pending", false);
})();
