"""One local skills library, one snapshot per Herdr session."""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from setup_factory import ROOT

DEFAULT = ROOT / "00-Skills"
LEADERS = ("meta", "orchestrator")
MODES = {
    "meta": ("opencode", "plan"),
    "orchestrator": ("opencode", "plan"),
    "architekt": ("opencode", "plan"),
    "entwickler": ("opencode", "build"),
    "tester": ("codex", "test"),
    "reviewer": ("codex", "review"),
}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
EFFORTS = ("standard", "low", "medium", "high", "xhigh", "max")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "Doppelter Schlüssel in rollen.json.")
    return result


def read_config(folder):
    f = folder / "rollen.json"
    require(
        not folder.is_symlink() and f.is_file() and not f.is_symlink(), "Zentrale rollen.json fehlt oder ist verlinkt."
    )
    return json.loads(f.read_text(encoding="utf-8"), object_pairs_hook=unique)


def valid_models(mapping):
    require(isinstance(mapping, dict) and set(mapping) == {"opus", "sonnet"}, "Modellzuordnung fehlt.")
    for family, value in mapping.items():
        if value is not None:
            require(
                isinstance(value, str)
                and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./:@+-]+", value)
                and family in value.split("/", 1)[1].lower()
                and not value.startswith("-"),
                f"Erwartet wird eine vollständige OpenCode-ID für {family} im Format Anbieter/Modell.",
            )


def models(folder, opus=None, sonnet=None, codex=None, efforts=()):
    cfg = read_config(folder)
    require(any((opus, sonnet, codex, efforts)), "Modell oder Denkstufe angeben.")
    for family, value in (("opus", opus), ("sonnet", sonnet)):
        if value is not None:
            cfg["modelle"][family] = value
    valid_models(cfg["modelle"])
    assigned = {}
    for item in efforts:
        role, _, level = item.partition("=")
        require(role in MODES and role not in assigned and level in EFFORTS, "Denkstufe als rolle=stufe angeben.")
        if MODES[role][0] == "codex":
            require(level != "max", "Für Codex höchstens xhigh konfigurieren.")
        cfg["rollen"][role]["denkstufe"] = assigned[role] = level
    if codex is not None:
        validate_replacement("codex", codex)
        for role in ("tester", "reviewer"):
            cfg["rollen"][role]["modell"] = codex
        cfg["ersatz"]["codex"] = codex
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as out:
        json.dump(cfg, out, ensure_ascii=False, indent=2)
        out.write("\n")
    os.replace(out.name, folder / "rollen.json")
    return cfg["modelle"] | ({"denkstufen": assigned} if assigned else {})


def read_skill(folder, name):
    require(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name), "Ungültiger Skill-Name.")
    path = folder / name
    require(not path.is_symlink() and path.is_dir(), f"Skill fehlt oder ist verlinkt: {name}")
    files = {}
    total = 0
    for p in sorted(path.rglob("*")):
        require(not p.is_symlink(), f"Verlinkte Ressource in {name}.")
        if p.is_dir() or p.name == ".DS_Store":
            continue
        rel = p.relative_to(path)
        require(
            p.is_file()
            and (str(rel) == "SKILL.md" or rel.parts[0] in {"references", "scripts", "assets", "agents"})
            and not any(x.startswith(".") for x in rel.parts),
            f"Unzulässige Ressource in {name}.",
        )
        total += p.stat().st_size
        require(total <= 8 * 1024 * 1024, f"Skill über 8 MiB: {name}")
        files[str(rel)] = p.read_bytes()
    text = files.get("SKILL.md", b"").decode("utf-8").replace("\r\n", "\n")
    match = re.fullmatch(r"---\n(.*?)\n---\n(.+)", text, re.S)
    require(match and match[2].strip(), f"Ungültige SKILL.md für {name}.")
    names = re.findall(r"^name:[ \t]*(.*)$", match[1], re.M)
    desc = re.findall(r"^description:[ \t]*(.*)$", match[1], re.M)
    require(
        len(names) == len(desc) == 1
        and names[0].strip().strip("\"'") == name
        and desc[0].strip()
        and match[2].replace("\n", "").isprintable(),
        f"Name, Beschreibung oder Text von {name} ungültig.",
    )
    return files, match[2].strip()


def select(files, status, role=None, extra=(), directory=None):
    folder = Path(directory) if directory else DEFAULT
    cfg = read_config(folder)
    valid_models(cfg["modelle"])
    state = "GETESTET" if status in ("GETESTET", "GEPRUEFT", "ABGENOMMEN") else "AKTIV"
    role = role or cfg["standard"][state]
    require(role in MODES and set(cfg["rollen"]) == set(MODES), "Unbekannte oder fehlende Rolle.")
    require((role in LEADERS) == (status == "LEITUNG"), "Leitungs- und Arbeitsrollen sind getrennt.")
    r = cfg["rollen"][role]
    kind, mode = MODES[role]
    require((r["cli"], r["modus"]) == (kind, mode), f"Ungültige CLI oder Modus für {role}.")
    require((role != "reviewer" if state == "AKTIV" else kind == "codex"), "Rolle passt nicht zum Auftragsstand.")
    model = r["modell"]
    effort = r.get("denkstufe", "standard")
    require(effort in EFFORTS and not (kind == "codex" and effort == "max"), "Ungültige Denkstufe für " + role)
    if kind == "opencode":
        require(model in cfg["modelle"], "Unbekannte Modellfamilie.")
        resolved = cfg["modelle"][model]
    else:
        require(model is None or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/+-]*", model), "Ungültiges Codex-Modell.")
        resolved = model
    require(
        isinstance(r["skills"], list) and r["skills"] and isinstance(cfg["immer"], list) and "hf-basis" in cfg["immer"],
        "Grundregel oder Rollen-Skills fehlen.",
    )
    selected = cfg["immer"] + r["skills"]
    require(("github-prior-art" in selected + list(extra)) == (role in LEADERS),
            "github-prior-art gehört zur Meta und jeder Projektleitung.")
    endings = {Path(f).suffix.lower() for f in files}
    for name, extensions in cfg["dateitypen"].items():
        require(
            isinstance(extensions, list) and all(isinstance(s, str) and s.startswith(".") for s in extensions),
            "Ungültige Dateitypen.",
        )
        if endings.intersection(extensions):
            selected.append(name)
    snapshot, instructions = {}, []
    other_roles = {name for item in cfg["rollen"].values() for name in item["skills"]} - set(r["skills"])
    require(not other_roles.intersection(selected + list(extra)), "Skill ist einer anderen Rolle zugeordnet.")
    for name in dict.fromkeys(selected + list(extra)):
        snapshot[name], body = read_skill(folder, name)
        instructions.append(f"[{name}]\n{body}")
    checksum = hashlib.sha256()
    for name, contents in snapshot.items():
        for path, data in contents.items():
            checksum.update(f"{name}/{path}\0".encode() + hashlib.sha256(data).digest())
    return dict(
        role=role,
        kind=kind,
        mode=mode,
        model=model,
        denkstufe=effort,
        resolved=resolved,
        skills=list(snapshot),
        digest=checksum.hexdigest(),
        instructions="\n".join(instructions),
        snapshot=snapshot,
    )


def stage(plan, target):
    require(target.is_dir() and not target.is_symlink(), "Ungültiger Sitzungsordner.")
    parent = target / ".agents" if plan["kind"] == "codex" else target
    base = parent / "skills"
    require(not parent.is_symlink() and not base.is_symlink(), "Verlinktes Skill-Ziel.")
    for name in plan["skills"]:
        require(not (base / name).exists() and not (base / name).is_symlink(), f"Skill existiert bereits: {name}")
    if plan["kind"] == "opencode":
        # OpenCode attempts to initialize this file. Keep the skill snapshot read-only.
        with (target / ".gitignore").open("x", encoding="utf-8") as file:
            file.write("*\n")
    for name, files in plan["snapshot"].items():
        dest = base / name
        dest.mkdir(parents=True, mode=0o700)
        for rel, data in files.items():
            p = dest / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(data)
    if plan["kind"] == "codex" and (target / ".git").is_dir():
        # Only the disposable review clone should ignore its injected, untracked skills.
        info = target / ".git/info"
        info.mkdir(exist_ok=True)
        with (info / "exclude").open("a", encoding="utf-8") as f:
            for name in plan["skills"]:
                f.write(f"\n/.agents/skills/{name}/\n")
    return target


def replacements(folder, lokal=None, openai=None, codex=None, efforts=()):
    cfg = read_config(folder)
    data = cfg["ersatz"]
    require(any((lokal, openai, codex, efforts)), "Ersatzmodell oder Denkstufe angeben.")
    levels = cfg.setdefault("ersatz_denkstufe", {"lokal": "standard", "openai": "rolle", "codex": "rolle"})
    changed = set()
    for pair in efforts:
        key, _, level = pair.partition("=")
        require(key in levels and key not in changed, "Denkstufe als weg=stufe angeben.")
        changed.add(key)
        require(level in (*EFFORTS, "rolle") and level != "max", "Unzulässige Denkstufe für den Ersatzweg.")
        levels[key] = level
    for key, value in {"lokal": lokal, "openai": openai, "codex": codex}.items():
        if value is not None:
            validate_replacement(key, value)
            data[key] = value
    import ledger

    ledger.write(folder / "rollen.json", ledger.text(cfg))
    return data | ({"denkstufen": levels} if changed else {})


def validate_replacement(key, value):
    prefixes = {"codex": "", "lokal": r"(?:local|lokal|ollama)/", "openai": "openai/"}
    require(
        key in prefixes
        and isinstance(value, str)
        and re.fullmatch(prefixes[key] + r"[a-zA-Z0-9][a-zA-Z0-9._:+@-]{0,150}", value),
        "Ersatzmodell fehlt oder passt nicht. Erst ./hf ersatz einrichten.",
    )


def replacement_effort(cfg, provider, plan):
    level = cfg.get("ersatz_denkstufe", {}).get(provider, "standard" if provider == "lokal" else "rolle")
    if level == "rolle":
        level = plan["denkstufe"]
    require(level in EFFORTS and level != "max", "Ersatzweg unterstützt hier maximal xhigh. Denkstufe prüfen.")
    return level


def local(plan):
    cfg = read_config(DEFAULT)
    value = cfg["ersatz"]["lokal"]
    validate_replacement("lokal", value)
    return dict(plan, kind="opencode", mode="build" if plan["role"] == "entwickler" else "plan",
                model="lokal", resolved=value, denkstufe=replacement_effort(cfg, "lokal", plan))


def takeover(plan, provider):
    require(provider in ("lokal", "openai", "codex") and plan["role"] not in LEADERS, "Ungültiger Ersatzweg.")
    if provider == "lokal":
        return dict(local(plan), replacement=provider)
    cfg = read_config(DEFAULT)
    value = cfg["ersatz"][provider]
    validate_replacement(provider, value)
    return dict(
        plan,
        kind="codex" if provider == "codex" else "opencode",
        mode="build" if plan["role"] == "entwickler" else "plan",
        model=provider,
        denkstufe=replacement_effort(cfg, provider, plan),
        resolved=value,
        replacement=provider,
    )


def overview(op, main):
    import ledger

    cfg = read_config(DEFAULT)
    for key in MODES:
        select(
            list("a" + ext for exts in cfg["dateitypen"].values() for ext in exts),
            "LEITUNG" if key in LEADERS else "GETESTET" if key == "reviewer" else "AKTIV",
            key,
        )
    if op == "rollen":
        return cfg
    names = sorted(p.name for p in DEFAULT.iterdir() if p.is_dir())
    for name in names:
        read_skill(DEFAULT, name)
    if op == "sichern":
        ledger.save_rules(main, names)
    return dict(ordner=str(DEFAULT), skills=names)
