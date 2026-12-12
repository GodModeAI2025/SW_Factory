"""Zusätzliche Fachrollen erben Rechte, Modell und Budget ihrer Basisrolle."""

import json
import re

import jobs
import journal_git
import ledger
import project_journal as journal
import project_profiles as profiles
import skill_library as library
import toolchain
from jobs import require

ROLES = ("architekt", "entwickler", "tester", "reviewer")


def validate(group):
    require(isinstance(group, dict) and len(group) <= 16, "Je Leitung höchstens 16 Fachrollen.")
    for name, spec in group.items():
        require(isinstance(name, str) and library.NAME.fullmatch(name) and name not in library.MODES and len(name) <= 32,
                "Fachrolle als eigenen kurzen Namen in Kleinbuchstaben angeben.")
        require(isinstance(spec, dict) and set(spec) == {"rolle", "skills", "pflicht"}
                and spec["rolle"] in ROLES and type(spec["pflicht"]) is bool, "Basisrolle oder Pflichtangabe prüfen.")
        skills = spec["skills"]
        require(isinstance(skills, list) and 1 <= len(skills) <= 8
                and all(isinstance(s, str) and library.NAME.fullmatch(s) for s in skills)
                and len(set(skills)) == len(skills), "Ein bis acht verschiedene zentrale Skills angeben.")
        stage = "GETESTET" if spec["rolle"] == "reviewer" else "AKTIV"
        library.select([], stage, spec["rolle"], skills)
    return group


def assigned(board, name):
    with journal.locked(board.main, name) as (repo, folder, anchor):
        require(not ledger.safe(folder, "vorgang.json").exists(), "Unvollständiges Projektjournal.")
        tip = anchor.read_text(encoding="ascii").strip()
        require(bool(re.fullmatch(jobs.SHA, tip)), "Ungültiger Journalstand.")
        path = ledger.safe(repo, "factory/" + journal_git.TEAM)
        entry = ledger.git_bytes(repo, "ls-tree", "-z", tip, "--", "factory/" + journal_git.TEAM)
        if not entry:
            require(not path.exists(), "Unbekannte Teamdatei. Bitte prüfen.")
            return tip, {}
        require(entry.startswith(b"100644 blob ") and path.is_file() and path.stat().st_size <= 32768,
                "Teamdatei ungültig.")
        raw = path.read_bytes()
        require(journal_git.matches(raw, entry.split()[2].decode()), "Teamdatei separat verändert.")
        return tip, validate(json.loads(raw, object_pairs_hook=library.unique))


def configure(board, a):
    with jobs.lock(board.home / "team.lock"):
        config = library.read_config(library.DEFAULT)
        default = validate(config.get("team", {}))
        local = {}
        if a.projekt is not None:
            profile = profiles.load(board.main, a.projekt)
            rev, local = assigned(board, a.projekt)
        group = default if a.meta else local
        if a.name:
            require(a.bestaetigt, "Teamänderung mit --bestaetigt bestätigen.")
            if a.entfernen:
                require(a.name in group and not (a.pflicht or a.rolle or a.skill), "Nur eine eigene Fachrolle entfernen.")
                del group[a.name]
            else:
                require(a.meta or a.name not in default, "Zentrale Fachrolle hat Vorrang. Anderen Namen wählen.")
                if a.meta and a.name not in default:
                    for path in ledger.safe(board.main, ".herdr-factory/projekte").glob("*.json"):
                        require(a.name not in assigned(board, path.stem)[1], "Fachrolle bereits lokal vergeben.")
                group[a.name] = dict(rolle=a.rolle, skills=a.skill, pflicht=a.pflicht)
            validate(group)
            if a.meta:
                rel = "00-Skills/rollen.json"
                require(not ledger.git(board.main, "diff", "--name-only", "HEAD", "--", rel),
                        "Lokale Rollenänderungen zuerst prüfen und sichern.")
                config["team"] = group
                ledger.write(ledger.safe(board.main, rel), ledger.text(config))
                ledger.commit(board.main, [rel], "Zentrale Fachrollen aktualisiert")
            else:
                journal.save(board.main, profile, "Fachrollen aktualisiert", team=(rev, ledger.text(local)))
        else:
            require(not (a.pflicht or a.rolle or a.skill or a.entfernen), "Name der Fachrolle fehlt.")
        require(not default.keys() & local.keys(), "Doppelte Fachrolle. Lokale Umbenennung erforderlich.")
        return dict(projekt=a.projekt or "Meta", zentral=default, lokal=local)


def snapshot(board, t):
    config = library.read_config(library.DEFAULT)
    shared = validate(config.get("team", {}))
    revision, local = assigned(board, t["profile"]["name"])
    require(not shared.keys() & local.keys(), "Zentrale und lokale Fachrollen haben denselben Namen.")
    roles = {}
    for role in ROLES:
        mode = "GETESTET" if role == "reviewer" else "AKTIV"
        p = library.select(t["scope"], mode, role)
        roles[role] = {k: p[k] for k in ("kind", "model", "resolved", "mode", "denkstufe", "skills", "digest")}
    t["vorgaben"] = dict(factory=jobs.head(board.main), projektjournal=revision, rollen=roles, team=shared | local,
                         umgebung=toolchain.detect(t["repo"], t["base"]))


def group(t):
    return t.get("vorgaben", {}).get("team", {})


def select(t, role, extra):
    name = role if role in group(t) else None
    if name:
        rule = group(t)[name]
        role = rule["rolle"]
        extra = [*rule["skills"], *extra]
    plan = library.select(t["scope"], t["status"], role, extra)
    if name:
        plan["fachrolle"] = name
    return plan


def outstanding(t, roles=ROLES, head=None):
    if not group(t):
        return []
    rev = head or (t.get("tested") or {}).get("head")
    done = {
        session.get("fachrolle") for session in t.get("sessions", [])
        if session.get("ende") == "FERTIG" and session.get("submitted")
        and (session["role"] in ("architekt", "entwickler") or (rev and session["head"] == rev))
        and (session["role"] == "architekt" or session.get("durchgang") == len(t.get("pruefungen", [])))
    }
    return [k for k, rule in group(t).items() if rule["pflicht"] and rule["rolle"] in roles and k not in done]


def check(t, roles, head=None):
    missing = outstanding(t, roles, head)
    require(not missing, "Pflichtrolle noch offen · " + ", ".join(missing))
