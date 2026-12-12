"""Reproduce the Archify export locally. Production and documentation checks never run Node."""

import hashlib
import io
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MAP = DOCS / "architektur"
ARCHIVE = MAP / "archify.zip"
VERSION = "3.3.5"
REPOSITORY = "https://github.com/GodModeAI2025/SW_Factory"
LICENSES = ("LICENSE", "LICENSE-MIT", "NOTICE", "THIRD_PARTY_NOTICES.md", "assets/JetBrainsMono-OFL.txt")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def inputs():
    names = ("hf", "AGENTS.md", "betrieb.json", "00-Skills/rollen.json", ".gitignore", "src/arbeitsbereich.gitignore")
    files = [ROOT / f for f in names]
    files.extend((ROOT / "src").glob("*.py"))
    files.extend((ROOT / "01-ADRs").glob("ADR-*.md"))
    files.extend((ROOT / "00-Skills").glob("*/SKILL.md"))
    require(all(p.resolve() == p for p in files), "Verlinkte Quellen sind nicht zulässig.")
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in sorted(files)}


def specification():
    spec = read(MAP / "factory.json")
    catalog = {}
    for part in ("basis", "ansicht", "navigation"):
        messages = read(ROOT / "tools/archify-de" / (part + ".json"))
        require(not catalog.keys() & messages.keys(), "Doppelte Übersetzung im Archify-Katalog.")
        catalog.update(messages)
    require(len(catalog) == 542, "Unvollständiger deutscher Archify-Katalog.")
    spec["meta"]["translations"] = catalog
    return spec


def evidence(spec, files):
    meta = spec["meta"]
    repo = meta["repository"]
    rev = repo["revision"]
    require(repo["url"] == REPOSITORY and re.fullmatch("[a-f0-9]{40}", rev), "Ungültiger Quellstand.")
    require(meta["output"] == "factory.html" and meta["locale"] == "de", "Ausgabevertrag prüfen.")
    ids = {c["id"] for c in spec["components"]}
    require(len(ids) == len(spec["components"]), "Doppelte Komponentenkennung.")
    for item in spec["components"]:
        require(item["explanation"] and item["sources"], "Baustein ohne Erklärung oder Beleg.")
        for source in item["sources"]:
            path = source["path"]
            require(path in files, f"Unbekannter Quellpfad {path}")
            lines = (ROOT / path).read_bytes().splitlines()
            require(1 <= source["line"] <= source["end_line"] <= len(lines), f"Zeilenbereich prüfen in {path}")
    for link in spec["connections"]:
        require({link["from"], link["to"]} <= ids, "Unbekanntes Ende einer Verbindung.")
    return rev


def verify_git(rev, files, *, required):
    def git(*args):
        return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, check=False)

    if not (ROOT / ".git").exists() or git("cat-file", "-e", rev + "^{commit}").returncode:
        require(not required, "Quellcommit fehlt. Bitte den vollständigen Git-Verlauf verwenden.")
        return
    status = git("diff", "--no-ext-diff", "--no-textconv", "--exit-code", rev, "--", *files)
    require(status.returncode == 0, "Quellcode weicht von der Revision der Architekturkarte ab.")
    require(set(git("ls-files", "--", *files).stdout.decode().splitlines()) == set(files), "Unversionierte Quellen.")


def manifest(spec, files, html, svg):
    return {
        "archify": VERSION,
        "revision": spec["meta"]["repository"]["revision"],
        "specification": digest(encode(spec)),
        "inputs": files,
        "factory.html": digest(html),
        "factory.svg": digest(svg),
    }


def pack(tool, spec, files, receipt, html, svg):
    require(receipt["ok"] and not receipt["diagnostics"], "Archify meldet Fehler oder Warnungen.")
    for stage in ("validate", "deliver", "check", "browser-check"):
        require(receipt["gates"][stage] == "pass", f"Archify-Prüfung fehlt für {stage}")
    require(receipt["quality"] == "showcase" and receipt["browserCheck"]["ran"], "Browserprüfung fehlt.")
    require(receipt["specification"]["sha256"] == digest(encode(spec)), "Abweichende Diagrammspezifikation.")
    require(receipt["artifact"]["sha256"] == digest(html), "Abweichender HTML-Export.")
    refs = receipt["repositoryReferences"]
    count = sum(len(c["sources"]) for c in spec["components"])
    require(refs["status"] == "verified" and refs["count"] == count, "Quellen nicht vollständig geprüft.")
    require(refs["revision"] == spec["meta"]["repository"]["revision"], "Falsche Revision.")
    data = {"factory.html": html, "factory.svg": svg, "manifest.json": encode(manifest(spec, files, html, svg))}
    data.update({name: (tool / name).read_bytes() for name in LICENSES})
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in data.items():
            require(b"/Users/" not in value and b"/private/var/" not in value, "Lokaler Pfad im Export.")
            archive.writestr(zipfile.ZipInfo(name), value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return stream.getvalue()


def check_archive(raw, spec, files):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = ["factory.html", "factory.svg", "manifest.json", *LICENSES]
        require(archive.namelist() == names, "Unerwartete Dateien im Archify-Download.")
        require(sum(entry.file_size for entry in archive.infolist()) < 4_000_000, "Ungewöhnliche Archivgröße.")
        require(archive.testzip() is None, "Defekter Download.")
        info = archive.getinfo("factory.html")
        require(info.header_offset == 0 and info.compress_type == zipfile.ZIP_DEFLATED, "Unbekanntes Viewer-Format.")
        html, svg = archive.read("factory.html"), archive.read("factory.svg")
        stamp = json.loads(archive.read("manifest.json"))
        changed = sorted(k for k in files.keys() | stamp["inputs"].keys() if files.get(k) != stamp["inputs"].get(k))
        if changed:
            affected = [c["label"] for c in spec["components"] if any(r["path"] in changed for r in c["sources"])]
            scope = ", ".join(affected) or "Regeln und Auswirkungen auf die gesamte Karte"
            raise ValueError(f"Geändert · {', '.join(changed)}. Bitte prüfen · {scope}. Siehe docs/ARCHITEKTUR.md.")
        require(stamp == manifest(spec, files, html, svg), "Archify-Ausgabe erneuern. Siehe docs/ARCHITEKTUR.md.")
        for c in spec["components"]:
            require(c["label"].encode() in svg and c["label"].encode() in html, "Baustein fehlt im Export.")
            for source in c["sources"]:
                fragment = f"{source['path']}#L{source['line']}-L{source['end_line']}"
                require(fragment.encode() in html, "Quellverweis fehlt · " + fragment)
        # First ZIP entry contains the unchanged viewer. Use the actual header lengths.
        offset = 30 + int.from_bytes(raw[26:28], "little") + int.from_bytes(raw[28:30], "little")
        return {"start": offset, "end": offset + info.compress_size, "sha256": digest(raw)}


def render(tool, spec, files):
    tool = tool.resolve(strict=True)
    require(read(tool / "skill-release.json")["version"] == VERSION, f"Archify {VERSION} erforderlich.")
    verify_git(evidence(spec, files), files, required=True)
    with tempfile.TemporaryDirectory(prefix="hf-archify-") as work:
        tmp = Path(work)
        (tmp / "candidate.json").write_bytes(encode(spec))
        command = [
            "node",
            tool / "bin/archify.mjs",
            "finalize",
            "architecture",
            "candidate.json",
            "factory.html",
            "--repo-root",
            ROOT,
            "--quality",
            "showcase",
            "--json",
        ]
        result = subprocess.run(command, cwd=tmp, stdout=subprocess.PIPE, timeout=180)
        receipt = json.loads(result.stdout)
        require(not result.returncode, "Archify · " + str(receipt.get("diagnostics", [])))
        subprocess.run(
            ["node", tool / "bin/export-svg.mjs", "factory.html", "factory.svg", "auto"],
            check=True,
            timeout=120,
            cwd=tmp,
        )
        return pack(tool, spec, files, receipt, (tmp / "factory.html").read_bytes(), (tmp / "factory.svg").read_bytes())
