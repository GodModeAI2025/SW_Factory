"use strict";

const byId = id => document.getElementById(id);
const role = byId("role");
const project = byId("project");
const inputs = [byId("a"), byId("b")];
const names = inputs.map(el => el.value);
const reserved = new Set([
  ".", "..", ".git", "hf", "00-skills", "01-adrs", ".herdr-factory",
  "tests", "agents.md", "betrieb.json", ".gitignore", ".hf-root"
]);
const jobs = ["HF-A1830F10", "HF-B2041E70"];
const tasks = {
  meta: "Koordiniert freigegebene Projekte, vergleicht vorhandene Lösungen und legt dir neue Regeln zur Entscheidung vor.",
  orchestrator: "Koordiniert ein Projekt, prüft seine Regeln und schlägt bei Bedarf eine GitHub-Recherche vor.",
  architekt: "Liest den Ausgangsstand und schlägt eine Aufteilung der Arbeit vor.",
  entwickler: "Bearbeitet die vereinbarten Dateien in der eigenen Arbeitskopie.",
  tester: "Untersucht den Arbeitscommit in einer eigenen Lesekopie. Den Testbefehl startet der Leitstand separat.",
  reviewer: "Prüft den getesteten Commit unabhängig. Die Abnahme bleibt beim Menschen."
};

function draw() {
  const who = role.value;
  const meta = who === "meta";
  const lead = who === "orchestrator";
  const index = Number(project.value);
  const name = names[index];
  const id = jobs[index];
  const area = name + "/.git/herdr-factory/";
  const worker = area + "session-" + id.toLowerCase() + "-" + who + "-436fac/";
  const info = FACTORY.rollen[who];
  const kind = info.cli === "codex" ? "Codex" : "OpenCode";
  const family = info.modell || info.modus;
  const agent = kind + " · " + family.charAt(0).toUpperCase() + family.slice(1);
  const skills = [...FACTORY.immer, ...info.skills];
  let pwd, profile, limit;

  if (meta) {
    pwd = "./";
    profile = ".herdr-factory/zustand/session-hf-meta-8aca111c/";
    limit = "Die Meta liest ihre AGENTS.md. Sie kann weder Projektdateien noch andere Sitzungsprofile öffnen.";
  } else if (lead) {
    pwd = name + "/factory/";
    profile = area + "session-hf-orchestrator-cd2a82f0/";
    limit = "Die Projektleitung darf das eigene Journal lesen. Für Code, GitHub und die anderen Projekte braucht sie den Leitstand.";
  } else {
    pwd = (who === "entwickler" ? area + id + "/" : worker + "arbeit/") + name + "/";
    profile = worker;
    const ext = index === 0 ? ".py" : ".swift";
    for (const [skill, endings] of Object.entries(FACTORY.dateitypen)) {
      if (endings.includes(ext)) skills.push(skill);
    }
    limit = "Gesperrt bleiben der Originalordner, das Projekt " + names[1 - index] + " und die zentrale Skill-Bibliothek.";
  }
  project.disabled = meta;
  byId("order").textContent = meta ? "Hauptordner" : lead ? "Projekt" : id;
  byId("agent").textContent = agent;
  byId("effort").textContent = info.denkstufe;
  byId("task").textContent = tasks[who];
  byId("pwd").textContent = pwd;
  byId("home").textContent = profile + "home/";
  byId("skills").textContent = skills.join(" · ");
  byId("limit").textContent = limit;
  document.querySelectorAll("[data-project]").forEach(el => {
    el.textContent = names[Number(el.dataset.project)];
  });
  document.querySelectorAll("[data-group]").forEach(el => {
    const chosen = !meta && el.dataset.group === project.value;
    el.classList.toggle("selected", chosen);
    el.querySelector("button").setAttribute("aria-pressed", String(chosen));
  });
  Array.from(project.options).forEach((el, i) => { el.textContent = names[i]; });
}

function rename() {
  const proposed = inputs.map(el => el.value.normalize("NFC"));
  const keys = proposed.map(name => name.toUpperCase().toLowerCase());
  const clash = keys[0] === keys[1];
  const invalid = proposed.map((s, i) => clash || !s || s.trim() !== s ||
    reserved.has(keys[i]) || /[\/\\\p{C}]/u.test(s));
  inputs.forEach((el, i) => el.setAttribute("aria-invalid", String(invalid[i])));
  byId("error").textContent = invalid.some(Boolean)
    ? "Nutze zwei unterschiedliche, freie Ordnernamen ohne Schrägstrich und ohne Leerzeichen am Rand." : "";
  if (invalid.some(Boolean)) return;
  names.splice(0, 2, ...proposed);
  draw();
}

inputs.forEach(el => el.addEventListener("input", rename));
[role, project].forEach(el => el.addEventListener("change", draw));
document.querySelectorAll("[data-pick]").forEach(el => el.addEventListener("click", () => {
  project.value = el.dataset.pick;
  if (role.value === "meta") role.value = "orchestrator";
  draw();
}));
document.querySelectorAll(".copy").forEach(button => button.addEventListener("click", async () => {
  const code = button.parentElement.querySelector("code");
  try {
    await navigator.clipboard.writeText(code.textContent);
    button.textContent = "Kopiert";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    button.textContent = "Markiert · jetzt kopieren";
  }
  setTimeout(() => { button.textContent = "Kopieren"; }, 2600);
}));
draw();

const routes = [...document.querySelectorAll("[data-route]")];
for (const choice of routes) {
  choice.addEventListener("click", () => {
    for (const option of routes) {
      option.setAttribute("aria-pressed", String(option === choice));
      byId(option.dataset.route).hidden = option !== choice;
    }
  });
}
const projectMeter = byId("project-meter");
const roleMeter = byId("role-meter");
const initialRole = roleMeter.value;
const otherRoles = projectMeter.value - initialRole;
byId("example-effort").textContent = FACTORY.rollen.entwickler.denkstufe;

function showBalance(used) {
  roleMeter.value = used;
  projectMeter.value = used + otherRoles;
  for (const [prefix, meter] of [["project", projectMeter], ["role", roleMeter]]) {
    byId(prefix + "-value").textContent = meter.value + " / " + meter.max;
    meter.textContent = meter.value + " von " + meter.max;
  }
  const left = Math.min(roleMeter.max - used, projectMeter.max - projectMeter.value);
  byId("consume").disabled = left === 0;
  byId("balance").textContent = left === 0 ? "Rollenlimit erreicht" :
    "Noch " + (left === 1 ? "eine Anfrage" : left + " Anfragen") + " für die Entwicklung";
  byId("budget-note").textContent = left === 0
    ? "Die nächste API-Anfrage ist gesperrt. Der Leitstand sichert den Stand. Sechs Projektanfragen bleiben für andere Rollen verfügbar."
    : "Das Rollenlimit greift zuerst. Probiere aus, was bei der letzten Anfrage passiert.";
}
byId("consume").addEventListener("click", () => showBalance(roleMeter.value + 1));
byId("restore").addEventListener("click", () => showBalance(initialRole));
showBalance(initialRole);
