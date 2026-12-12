"""Laufzeitvorgaben aus dem Git-Baum. Keine Ausführung von Projektdateien oder Installationsbefehlen."""

import json
import re
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

import jobs
import ledger
import process_guard as guard
import runtime_files
from runtime_files import PROGRAMS
from jobs import require

VERSIONS = {".python-version": "python", ".nvmrc": "node", ".node-version": "node", ".java-version": "java"}
NAMES = (*VERSIONS, ".tool-versions", "package.json", "global.json", "pyproject.toml", "pom.xml")
VERSION = r"[0-9]{1,4}(?:\.[0-9]{1,5}){0,3}"


def declarations(file, raw):
    if file in VERSIONS:
        return [(VERSIONS[file], raw.strip())]
    if file == ".tool-versions":
        pairs = []
        for row in raw.splitlines():
            parts = row.partition("#")[0].split()
            if len(parts) == 2:
                name, value = parts
                pairs.append(({"nodejs": "node", "dotnet-core": "dotnet"}.get(name, name), value))
        return pairs
    if file in ("global.json", "package.json"):
        key, nested, name = ("sdk", "version", "dotnet") if file == "global.json" else ("engines", "node", "node")
        entry = json.loads(raw).get(key, {})
        return [(name, entry[nested])] if nested in entry else []
    if file == "pyproject.toml":
        section = re.search(r"(?ms)^\[project\][ \t]*\r?\n(.*?)(?:^\[|\Z)", raw)
        match = section and re.search(r"""(?m)^[ \t]*requires-python\s*=\s*['"]([^'"\n]+)['"]""", section[1])
        return [("python", match[1])] if match else []
    result = re.search(r"<(?:java.version|maven.compiler.release)>\s*(\d{1,3})\s*<", raw)
    return [("java", result[1])] if result else []


def detect(repo, rev):
    items = []
    entries = ledger.git_bytes(repo, "ls-tree", "-z", rev, "--", *NAMES)
    for entry in entries.split(b"\0")[:-1]:
        fields, path = entry.split(b"\t", 1)
        mode, _, oid = fields.decode().split()
        file = path.decode()
        if mode not in ("100644", "100755") or int(ledger.git(repo, "cat-file", "-s", oid)) > 131072:
            items.append(dict(datei=file, hinweis="Dateityp oder Größe prüfen."))
            continue
        try:
            raw = ledger.git_bytes(repo, "cat-file", "blob", oid).decode("utf-8")
            for name, value in declarations(file, raw):
                if name not in PROGRAMS:
                    continue
                version = str(value).strip().removeprefix("v")
                if not re.fullmatch(r"[0-9.,~<>^= *x|]{1,48}", version) or not re.search("[0-9]", version):
                    items.append(dict(datei=file, werkzeug=name, hinweis="Version manuell klären."))
                else:
                    items.append(dict(datei=file, werkzeug=name, version=version))
        except (ValueError, TypeError, RecursionError, AttributeError):
            items.append(dict(datei=file, hinweis="Versionsdatei prüfen."))
    return items


def compare(actual, target):
    if not actual or not re.fullmatch(VERSION, actual):
        return "nicht nachgewiesen"
    matches = []
    for condition in target.split(","):
        term = re.fullmatch(r"(>=|<=|==|>|<)?(" + VERSION + r")", condition.strip())
        if not term:
            return "manuell prüfen"
        required = tuple(map(int, term[2].split(".")))
        version = tuple(map(int, actual.split(".")))
        if not term[1]:
            matches.append(version[:len(required)] == required)
        else:
            a = version + (0,) * (4 - len(version))
            b = required + (0,) * (4 - len(required))
            matches.append({">=": a >= b, "<=": a <= b, "==": a == b, ">": a > b, "<": a < b}[term[1]])
    return "passt" if all(matches) else "abweichend"


def version(name, package=None):
    """Probe only the fixed command on the worker PATH in an empty, networkless test area."""
    guard.available()
    with tempfile.TemporaryDirectory(prefix="hf-version-") as temp:
        base = Path(temp).resolve()
        home, cwd = base / "home", base / "leer"
        home.mkdir()
        cwd.mkdir()
        if package:
            area, requested, digest = package
            runtime_files.stage(base, area, {name: requested}, {name: digest})
        env = guard.environment(home)
        path = shutil.which(PROGRAMS[name], path=env["PATH"])
        if not path:
            return None
        flags = ["-version"] if name == "java" else ["--version"]
        cmd = guard.command([path, *flags], cwd, home, "prueflauf")
        try:
            p = sp.run(cmd, cwd=cwd, stdin=sp.DEVNULL, env=env, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=8)
        except (sp.TimeoutExpired, OSError):
            return None
        result = re.search(r"\b(?:v)?(" + VERSION + r")\b", p.stdout[:300].decode("utf-8", "ignore"))
        return result[1] if p.returncode == 0 and result else None


def inspect(board, name, test):
    repo, _ = board.source(name)
    rev = jobs.head(repo)
    rows = detect(repo, rev)
    versions = {}
    if test:
        for item in rows:
            if "version" in item:
                tool = item["werkzeug"]
                if tool not in versions:
                    versions[tool] = version(tool)
                item.update(gefunden=versions[tool], ergebnis=compare(versions[tool], item["version"]))
    return dict(projekt=name, basis=rev, vorgaben=rows, geprueft=bool(test))


def parse(text):
    parts = text.split(maxsplit=2)
    require(len(parts) == 3 and parts[0] in PROGRAMS and re.fullmatch(VERSION, parts[1]),
            "Werkzeug mit Name, Version und Begründung angeben.")
    name, requested, reason = parts
    return name, requested, jobs.line(reason, 1200)


def request(board, t, text):
    import workflow

    name, requested, reason = parse(text)
    question = (f"{name} {requested} wird benötigt. {reason} "
                "Empfehlung · Stelle die Version im geschützten Arbeitsbereich bereit und antworte mit bereit. "
                "Für einen anderen Weg antworte mit Alternative und einer Begründung.")
    key = workflow.ask(t, question, topic="werkzeug")
    t["pending"]["werkzeug"] = dict(name=name, version=requested, grund=reason)
    return board.save(t, "Werkzeug angefragt " + key)


def decide(t, q, answer):
    item = q["werkzeug"]
    ready = answer.casefold() == "bereit"
    require(ready or answer.casefold().startswith("alternative ") and len(answer.split()) >= 2,
            "Mit bereit oder Alternative und Begründung antworten.")
    rules = t.setdefault("werkzeuge", {})
    t.get("pakete", {}).pop(item["name"], None)
    if ready:
        rules[item["name"]] = item["version"]
    else:
        rules.pop(item["name"], None)


def check(t, board=None):
    for name, target in t.get("werkzeuge", {}).items():
        require(name in PROGRAMS and bool(re.fullmatch(VERSION, target)), "Ungültige Werkzeuganforderung.")
        if approved := t.get("pakete", {}).get(name):
            folder = runtime_files.source(board.workspace(t), name, target)
            require(runtime_files.fingerprint(folder, name) == approved, "Freigegebene Laufzeit verändert.")
            continue
        require(compare(version(name), target) == "passt",
                f"{name} {target} fehlt im geschützten Suchpfad. Laufzeit prüfen oder Alternative vereinbaren.")


def provide(board, t, confirmation, digest):
    import workflow

    q = t.get("pending") or {}
    require(t["status"] == "WARTET" and q.get("thema") == "werkzeug", "Offene Werkzeugfrage erforderlich.")
    spec = q["werkzeug"]
    name, requested = spec["name"], spec["version"]
    area = board.workspace(t)
    target = runtime_files.source(area, name, requested)
    program = runtime_files.entry(target, name, PROGRAMS[name])
    if not confirmation:
        require(not digest, "Zum Bestätigen --bestaetigt und --sha256 gemeinsam angeben.")
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        checksum = runtime_files.fingerprint(target, name) if any(target.iterdir()) else None
        return dict(id=t["id"], frage=q["key"], ordner=str(target), programm=str(program), sha256=checksum,
                    hinweis="Nur eine geprüfte, eigenständige Laufzeit ohne persönliche Dateien ablegen. "
                            "Mit --sha256 und --bestaetigt die Versionsabfrage und die Verwendung freigeben.")
    require(digest and runtime_files.fingerprint(target, name) == digest, "Paket stimmt nicht mit der Prüfsumme überein.")
    actual = version(name, (area, requested, digest))
    require(compare(actual, requested) == "passt", "Laufzeit nicht bestätigt. Paket und Version prüfen.")
    workflow.answer(t, q["key"], "bereit", "lokal", None)
    t.setdefault("pakete", {})[name] = digest
    return board.save(t, "Laufzeit geprüft und für diesen Auftrag freigegeben · " + name + " " + actual)
