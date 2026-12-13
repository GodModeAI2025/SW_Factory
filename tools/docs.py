"""Build the portable German documentation or check it offline using only Python."""

import argparse
import ast
import json
import subprocess
import sys
import zipfile
from html import escape
from pathlib import Path

import archify as a

# Shared geometry for GitHub's static preview and the buttons on the landing page.
POSITIONS = (
    ("leitung", "start", "issues"),
    ("journal", "leitstand", "abnahme"),
    ("pruefung", "arbeit", "modell"),
)
WIRES = {
    "leitung-leitstand": ("M151 127 V160 Q151 171 162 171 H441 Q452 171 452 182 V212", 291, 160),
    "start-leitstand": ("M490 127 V212", 490, 176),
    "issues-leitstand": ("M829 127 V160 Q829 171 818 171 H539 Q528 171 528 182 V212", 682, 160),
    "leitstand-journal": ("M374 260 H268", 320, 247),
    "leitstand-abnahme": ("M606 260 H712", 659, 247),
    "leitstand-pruefung": ("M490 307 V339 Q490 350 479 350 H162 Q151 350 151 361 V392", 316, 338),
    "pruefung-arbeit": ("M267 440 H373", 320, 427),
    "arbeit-modell": ("M606 440 H712", 659, 427),
}


def drawing(spec):
    nodes = spec["components"]
    links = spec["connections"]
    a.require(len(nodes) == sum(map(len, POSITIONS)), "Anzahl der Bausteine im Layout prüfen.")
    for node in nodes:
        row, col = node["row"], node["col"]
        a.require(POSITIONS[row][col] == node["id"], "Anordnung in tools/docs.py und factory.json abgleichen.")
    a.require(len(links) == len(WIRES), "Verbindungen im Layout prüfen.")
    for link in links:
        key = link["id"]
        a.require(key == link["from"] + "-" + link["to"] and key in WIRES, f"Pfeil fehlt oder ist falsch · {key}")
    a.require(set(WIRES) == {c["id"] for c in links}, "Doppelte Verbindungen.")
    return nodes, links


def preview(spec):
    nodes, links = drawing(spec)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="980" height="520" viewBox="0 0 980 520" role="img">',
        "<title>Herdr Factory · Zuständigkeiten und Übergaben</title>",
        "<desc>Freigaben, Vorschläge und Antworten gehen an den Leitstand. Er prüft Aufträge und führt das Journal.</desc>",
        "<defs>",
        '<pattern id="grid" width="18" height="18" patternUnits="userSpaceOnUse">',
        '<circle cx="2" cy="2" r="0.9" fill="#263741"/></pattern>',
    ]
    colors = {"default": "#abc2d7", "emphasis": "#6af1cb", "dashed": "#c2b9ff"}
    for kind, color in colors.items():
        svg += [
            f'<marker id="{kind}" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto">',
            f'<path d="M0 0L6 3L0 6Z" fill="{color}"/></marker>',
        ]
    svg += [
        "</defs>",
        '<rect width="980" height="520" rx="20" fill="#0b141e"/>',
        '<rect width="980" height="520" rx="20" fill="url(#grid)"/>',
        '<g text-anchor="middle" font-family="Helvetica,Arial,sans-serif">',
    ]
    for link in links:
        line, x, y = WIRES[link["id"]]
        size = 12 if len(link["label"]) > 13 else 14
        kind = link["variant"]
        color = colors[kind]
        dash = ' stroke-dasharray="6 5"' if kind == "dashed" else ""
        svg += [
            f'<path d="{line}" stroke="{color}" stroke-width="2" fill="none" marker-end="url(#{kind})"{dash}/>',
            f'<text x="{x}" y="{y}" fill="{color}" stroke="#0b141e" stroke-width="7" paint-order="stroke" '
            f'font-size="{size}">{escape(link["label"])}</text>',
        ]
    for node in nodes:
        name = node["id"]
        focus = name == "leitstand"
        fill = "#123832" if focus else "#111f2b"
        stroke = "#69f1ca" if focus else "#354c60"
        color = "#7ff8d8" if focus else "#f2f9ff"
        x, y = 151 + 339 * node["col"], 80 + 180 * node["row"]
        svg += [
            f'<g id="{name}" transform="translate({x} {y})">',
            f'<rect x="-116" y="-47" width="232" height="94" rx="13" fill="{fill}" stroke="{stroke}" stroke-width="2"/>',
            f'<text y="-4" font-size="21" font-weight="bold" fill="{color}">{escape(node["label"])}</text>',
            f'<text y="23" font-size="16" fill="#c1d5e6">{escape(node["sublabel"])}</text>',
            "</g>",
        ]
    return ("\n".join(svg + ["</g>", "</svg>", ""])).encode()


def cover():
    art = (a.DOCS / "assets/factory.svg").read_text(encoding="utf-8")
    layers = art[art.index("  <defs>") : art.rindex("</svg>")]
    mark = (a.DOCS / "assets/logo.svg").read_text(encoding="utf-8")
    icon = mark[mark.index("  <path") : mark.rindex("</svg>")]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
  viewBox="0 0 1200 368" width="1200" height="368" role="img">
  <title>Herdr Factory · Viele Projekte. Ein Leitstand.</title>
  <desc>Meta und Leitstand koordinieren zwei getrennte Projekte mit eigenen Git-Repositories.</desc>
  <defs>
    <radialGradient id="backdrop" cx=".8" cy=".35" r=".7">
      <stop stop-color="#11313c"/><stop offset="1" stop-color="#090f17"/>
    </radialGradient>
  </defs>
  <rect width="1200" height="368" rx="22" fill="url(#backdrop)"/>
  <g transform="translate(62 63) scale(.85)">
{icon}
  </g>
  <g font-family="Helvetica,Arial,sans-serif">
    <text x="121" y="91" fill="#86f4d0" font-size="18" letter-spacing="3.1">LOKALE KI-ORCHESTRIERUNG</text>
    <text x="57" y="201" fill="#f3f7fa" font-size="86" font-weight="bold" letter-spacing="-4">Herdr Factory</text>
    <text x="62" y="273" fill="#bbeada" font-size="39" letter-spacing="-1">Viele Projekte. Ein Leitstand.</text>
  </g>
  <g transform="translate(660 -13) scale(.725)" fill="none">
{layers}
  </g>
</svg>
""".encode()


def references(spec):
    """Keep the three Archify references per component and resolve additional functions for the website."""
    extra = (
        ("start", "workflow", "clarify", "answer", "Den Auftrag in vier Fragen klären"),
        ("leitung", "teams", "configure", None, "Zentrale und lokale Fachrollen einrichten"),
        ("leitung", "decisions", "rules", "current", "Regeln pro Projekt an die Leitung binden"),
        ("leitung", "adr_review", "review", None, "QS der Meta und Geltung prüfen"),
        ("leitstand", "adr_scan", "found", None, "Separat angelegte ADRs entdecken"),
        ("leitstand", "knowledge", "decide", None, "Bestätigung im Leitstand auswerten"),
        ("issues", "prior_art", "search", "evidence", "Öffentlich suchen und Lizenzbeleg prüfen"),
        ("journal", "decision_log", "append", None, "Nachweis ins zuständige Git schreiben"),
        ("abnahme", "adr_review", "decide", None, "Entwurf freigeben oder zurückgeben"),
        ("leitstand", "activity", "save", None, "Fortschritt ohne Werkzeugtexte festhalten"),
        ("leitstand", "time_limit", "status", "warning", "Arbeitszeit je Auftrag begrenzen"),
        ("pruefung", "scheduling", "queue", None, "Warteschlange vor jeder Vergabe neu prüfen"),
        ("pruefung", "toolchain", "provide", None, "Angeforderte Laufzeit bestätigen"),
        ("arbeit", "workers", "resume", None, "Im gleichen Terminal fortsetzen"),
        ("arbeit", "runtime_files", "stage", "stage_for", "Freigegebene Werkzeuge kopieren"),
        ("modell", "supervision", "personal", None, "Persönliche Rückfrage vorbereiten"),
        ("journal", "teams", "snapshot", None, "Ursprüngliche Vorgaben festhalten"),
        ("journal", "scheduling", "recovery", None, "Unterbrochene Sitzung sichern"),
        ("abnahme", "teams", "outstanding", "check", "Pflichtrollen für diesen Stand prüfen"),
        ("abnahme", "diff_view", "show", None, "Private Vergleichsansicht erzeugen"),
    )
    nodes = {c["id"]: dict(c, sources=c["sources"].copy()) for c in spec["components"]}
    for key, module, first, last, label in extra:
        path = f"src/{module}.py"
        tree = ast.parse((a.ROOT / path).read_text(encoding="utf-8"))
        functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        start = [n for n in functions if n.name == first]
        end = [n for n in functions if n.name == (last or first)]
        a.require(key in nodes and len(start) == len(end) == 1, "Quellverweis prüfen · " + label)
        nodes[key]["sources"].append(dict(path=path, line=start[0].lineno, end_line=end[0].end_lineno, label=label))
    return dict(spec, components=list(nodes.values()))


def script(spec, viewer):
    nodes, links = drawing(references(spec))
    roles = a.read(a.ROOT / "00-Skills/rollen.json")
    limits = a.read(a.ROOT / "betrieb.json")
    settings = ("handoff_nach_minuten", "handoff_ab_verbrauch_prozent", "takt_sekunden", "issue_sekunden")
    data = {
        "repo": spec["meta"]["repository"],
        "viewer": viewer,
        "regeln": {k: limits[k] for k in settings},
        "rollen": roles["rollen"],
        "immer": roles["immer"],
        "dateitypen": roles["dateitypen"],
        "bausteine": nodes,
        "verbindungen": [dict(link, path=WIRES[link["id"]][0]) for link in links],
    }
    # Keep one record per source, role or edge. Never embed credentials or resolved local model IDs.
    lines = [
        "// Erzeugt mit tools/docs.py aus der Architekturkarte und den mitgelieferten Regeln.",
        "const FACTORY = {",
    ]
    for key, value in data.items():
        rendered = json.dumps(value, ensure_ascii=False, indent=2)
        if key == "bausteine":
            for node in nodes:
                for source in node["sources"]:
                    old = json.dumps(source, ensure_ascii=False, indent=2).replace("\n", "\n      ")
                    rendered = rendered.replace(old, json.dumps(source, ensure_ascii=False))
        if key == "verbindungen":
            rendered = "[\n" + ",\n".join("  " + json.dumps(item, ensure_ascii=False) for item in value) + "\n]"
        lines.append(f"  {key}: " + rendered.replace("\n", "\n  ") + ",")
    return ("\n".join(lines + ["};", ""])).encode()


def build(mode="check", tool=None, strict=False):
    spec = a.specification()
    files = a.inputs()
    pin = a.evidence(spec, files)
    a.evidence(references(spec), files)
    drawing(spec)
    raw = a.render(tool, spec, files) if tool else a.ARCHIVE.read_bytes()
    viewer = a.check_archive(raw, spec, files)
    a.verify_git(pin, files, required=strict)
    outputs = {
        a.DOCS / "assets/cover.svg": cover(),
        a.MAP / "factory.svg": preview(spec),
        a.DOCS / "daten.js": script(spec, viewer),
    }
    if tool:
        outputs[a.ARCHIVE] = raw
    for target, content in outputs.items():
        if target != a.ARCHIVE:
            a.require(len(content.splitlines()) <= 300, f"Dokumentation aufteilen · {target.name}")
        if mode == "check":
            a.require(
                target.read_bytes() == content,
                f"{target.name} veraltet. Bitte python3 tools/docs.py --write ausführen.",
            )
        else:
            target.write_bytes(content)
    return f"{len(spec['components'])} Bausteine · {len(spec['connections'])} Verbindungen · Quellstand {pin[:12]}"


def main():
    parser = argparse.ArgumentParser(description="Dokumentation der Herdr Factory prüfen oder aktualisieren")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--check", action="store_true", help="Dokumentation offline prüfen (Vorgabe)")
    options.add_argument("--write", action="store_true", help="Vorschau und Landingpage-Daten aktualisieren")
    options.add_argument("--archify", type=Path, help="Mit dem angegebenen Archify-Ordner alle Exporte erneuern")
    parser.add_argument("--require-history", action="store_true", help="Den belegten Git-Stand zwingend mitprüfen")
    args = parser.parse_args()
    try:
        mode = "write" if args.write or args.archify else "check"
        print(build(mode=mode, tool=args.archify, strict=args.require_history))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        sys.exit(f"Dokumentation prüfen · {error}")


if __name__ == "__main__":
    main()
