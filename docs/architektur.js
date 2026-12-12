"use strict";

(() => {
  const menu = document.querySelector(".menu");
  const links = document.getElementById("links");
  function expand(on) {
    menu.setAttribute("aria-expanded", String(on));
    links.classList.toggle("open", on);
  }
  menu.hidden = false;
  menu.addEventListener("click", () => expand(!links.classList.contains("open")));
  document.addEventListener("click", event => {
    if (!menu.contains(event.target)) expand(false);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && links.classList.contains("open")) {
      expand(false);
      menu.focus();
    }
  });
  document.addEventListener("focusin", event => {
    if (!event.target.closest("nav")) expand(false);
  });

  const {bausteine, verbindungen, repo, regeln} = FACTORY;
  const map = document.getElementById("map");
  const heading = document.getElementById("component");
  const description = document.getElementById("description");
  const sources = document.getElementById("sources");
  const relations = document.getElementById("relations");
  const revision = document.getElementById("revision");
  const nodes = new Map(bausteine.map(node => [node.id, node]));
  const controls = new Map();
  const paths = new Map();
  const origin = repo.url + "/blob/" + repo.revision + "/";
  const position = node => node.row * 3 + node.col;
  const compact = {
    leitung: "Leitung", start: "Terminal", issues: "Issues", pruefung: "Prüfung",
    arbeit: "Kopie", modell: "Modell", journal: "Journal",
  };
  const order = [...bausteine].sort((a, b) => position(a) - position(b));
  const svgNS = "http://www.w3.org/2000/svg";

  revision.href = repo.url + "/tree/" + repo.revision;
  revision.textContent = "Quellstand " + repo.revision.slice(0, 8) + " ↗";
  document.querySelectorAll("[data-rule]").forEach(el => { el.textContent = regeln[el.dataset.rule]; });

  function element(tag, value) {
    const item = document.createElement(tag);
    if (value) item.textContent = value;
    return item;
  }

  function vector(tag, attributes) {
    const item = document.createElementNS(svgNS, tag);
    for (const [k, v] of Object.entries(attributes)) item.setAttribute(k, v);
    return item;
  }

  const diagram = vector("svg", {viewBox: "0 0 980 520", preserveAspectRatio: "none", "aria-hidden": "true"});
  const definitions = vector("defs", {});
  for (const kind of ["incoming", "outgoing", "other"]) {
    const marker = vector("marker", {id: kind, markerWidth: 7, markerHeight: 8, refX: 6, refY: 4, orient: "auto"});
    marker.append(vector("path", {d: "M0 0L6 4L0 8Z", fill: "var(--" + kind + ")"}));
    definitions.append(marker);
  }
  diagram.append(definitions);
  for (const edge of verbindungen) {
    const path = vector("path", {d: edge.path, fill: "none", "data-wire": edge.id});
    if (edge.variant === "dashed") path.setAttribute("stroke-dasharray", "7 6");
    paths.set(edge.id, path);
    diagram.append(path);
  }

  function choose(id, focus = false) {
    render(id);
    if (focus) controls.get(id).focus({preventScroll: true});
    try {
      history.replaceState(null, "", "#baustein-" + id);
    } catch {
      // Local file viewers may restrict history updates. The map still works.
    }
  }

  function step(event, node) {
    const moves = {ArrowUp: -3, ArrowDown: 3, ArrowLeft: -1, ArrowRight: 1};
    const delta = moves[event.key];
    if (!delta) return;
    event.preventDefault();
    const next = order[position(node) + delta];
    if (next && (Math.abs(delta) === 3 || next.row === node.row)) choose(next.id, true);
  }

  map.replaceChildren(diagram);
  for (const node of order) {
    const button = element("button");
    button.type = "button";
    button.className = "node";
    button.dataset.id = node.id;
    button.style.left = ((151 + node.col * 339) / 9.8) + "%";
    button.style.top = ((80 + node.row * 180) / 5.2) + "%";
    button.setAttribute("aria-controls", "description relations sources");
    const title = element("strong", node.label);
    if (compact[node.id]) {
      title.className = "long-name";
      const short = element("strong", compact[node.id]);
      short.className = "short-name";
      button.setAttribute("aria-label", node.label);
      button.append(short);
    }
    button.append(title, element("small", node.sublabel));
    button.addEventListener("click", () => choose(node.id));
    button.addEventListener("keydown", event => step(event, node));
    controls.set(node.id, button);
    map.append(button);
  }

  function render(id) {
    const node = nodes.get(id);
    heading.textContent = node.label;
    description.textContent = node.explanation;
    relations.replaceChildren();
    sources.replaceChildren();
    for (const [key, button] of controls) {
      button.setAttribute("aria-pressed", String(key === id));
      button.dataset.kind = key === id ? "active" : "other";
    }
    for (const edge of verbindungen) {
      const kind = edge.from === id ? "outgoing" : edge.to === id ? "incoming" : "other";
      const line = paths.get(edge.id);
      line.setAttribute("stroke", "var(--" + kind + ")");
      line.setAttribute("stroke-width", kind === "other" ? "2" : "3.2");
      line.setAttribute("marker-end", "url(#" + kind + ")");
      if (kind === "other") continue;
      const incoming = kind === "incoming";
      const target = nodes.get(incoming ? edge.from : edge.to);
      controls.get(target.id).dataset.kind = kind;
      const button = element("button");
      button.type = "button";
      button.dataset.kind = kind;
      const direction = incoming ? "Eingang" : "Ausgang";
      button.append(element("span", target.label), element("span", edge.label));
      button.setAttribute("aria-label", direction + " · " + target.label + " · " + edge.label + ". Baustein anzeigen");
      button.addEventListener("click", () => choose(target.id, true));
      relations.append(button);
    }
    for (const ref of node.sources) {
      const li = element("li");
      const link = element("a", ref.label + " ↗");
      link.href = origin + ref.path + "#L" + ref.line + "-L" + ref.end_line;
      link.title = ref.path + " · Zeilen " + ref.line + "–" + ref.end_line;
      li.append(link);
      sources.append(li);
    }
  }

  function route() {
    const name = location.hash.replace(/^#baustein-/, "");
    const direct = nodes.has(name);
    render(direct ? name : "leitstand");
    if (direct) document.getElementById("architektur").scrollIntoView({behavior: "instant"});
  }

  window.addEventListener("hashchange", route);
  route();
})();
