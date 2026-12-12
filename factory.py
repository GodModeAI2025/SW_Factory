#!/usr/bin/env python3
"""Herdr Factory · lokale Zustände, Sitzungen und Entscheidungen."""

import json
import os
import shutil
import subprocess as sp
import sys
import time
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Python ab 3.10 erforderlich.")
sys.dont_write_bytecode = True

import control
import ledger
import project_journal as journal
import project_profiles as profiles
import proposals
import skill_library as library
import supervision
import watch
from board import Board
from interface import display, parser
from issue_ops import github, poll, send
from jobs import (
    SLOTS,
    TestFailed,
    checkout,
    clean,
    head,
    lock,
    now,
    printable,
    require,
    root,
)
from ledger import git
from workers import brief, launch

__all__ = ["Board", "TestFailed", "clean", "checkout", "git", "head", "brief", "require", "run", "parser", "display"]

HERE = Path(__file__).resolve().parent


def doctor():
    import session_runner

    tools = session_runner.diagnosis()
    for program in ("git", "herdr", "opencode", "codex", "gh"):
        if not shutil.which(program):
            tools[program] = "nicht im Suchpfad"
            continue
        try:
            p = sp.run([program, "--version"], capture_output=True, timeout=8)
            tools[program] = (
                p.stdout.decode(errors="replace").strip().splitlines()[0] if p.returncode == 0 else "prüfen"
            )
        except (OSError, sp.TimeoutExpired, IndexError):
            tools[program] = "Version unklar"
    if shutil.which("herdr"):
        from herdr_link import protocol

        try:
            tools["herdr_schema"] = "Protokoll " + str(protocol()) + " · Antwortfelder vorhanden"
        except RuntimeError as err:
            tools["herdr_schema"] = str(err)
    return dict(
        python=sys.version.split()[0],
        **tools,
        in_herdr=bool(os.getenv("HERDR_ENV") == "1" and os.getenv("HERDR_PANE_ID")),
        slots=SLOTS,
    )


def scan(folder):
    result = []
    for p in sorted(Path(folder).expanduser().resolve().iterdir()):
        if p.is_symlink() or not (p / ".git").exists():
            continue
        try:
            data = dict(repo=str(root(p)), head=head(p), remote=bool(git(p, "remote")))
        except (ValueError, RuntimeError, OSError):
            data = dict(repo=str(p), fehler="Projekt ohne lesbaren Commit")
        result.append(data)
    return result


def run(a):
    op = a.action
    main = a.hauptordner.resolve(strict=True) if a.hauptordner else None
    if main:
        from setup_factory import check_root

        check_root(main)
        if op not in ("doctor", "rollen", "skills", "scan", "demo"):
            ledger.managed(main)
        require(not a.state, "Im Hauptordner entfällt --state.")
        meta = main / ".herdr-factory"
        require(not meta.is_symlink() and not (meta / "zustand").is_symlink(), "Verlinkte Kartei abgelehnt.")
        library.DEFAULT = main / "00-Skills"
    if op in (
        "meta",
        "orchestrator",
        "delegieren",
        "melden",
        "leitstand",
        "vorschlaege",
        "freigeben",
        "ablehnen",
        "statistik",
        "handoff",
        "ersatz",
        "sichern",
        "journal",
        "projekte",
        "check",
        "projekt",
        "modelle",
        "sitzung",
        "issue",
        "senden",
        "wache",
    ):
        require(main, "Für diese Funktion hf im Hauptordner verwenden.")
    b = Board(meta / "zustand", main) if main and op not in ("doctor", "rollen", "skills", "scan", "demo") else None
    own = control.check_caller(b, a) if b else None
    if op in ("meta", "orchestrator"):
        return control.lead(b, getattr(a, "projekt", None), confirm=a.bestaetigt, end=a.beendet)
    if op == "vorschlaege":
        return proposals.pending(b)
    if op in ("freigeben", "ablehnen"):
        return proposals.approve(b, a.code, op == "freigeben")
    if op == "leitstand":
        return watch.desk(b, a)
    if op == "statistik":
        return supervision.overview(b, own or a.projekt, a.codex_abo, a.verlauf)
    if op == "projekte":
        return [
            profiles.load(main, path.stem)
            for path in sorted(ledger.safe(main, ".herdr-factory/projekte").glob("*.json"))
            if not own or path.stem == own
        ]
    if op == "journal":
        return journal.check(main, profiles.load(main, a.projekt), a.wiederherstellen)
    if op == "sichern" and a.projekt:
        return journal.save(main, profiles.load(main, a.projekt), "Projektleitung aktualisiert")
    if op == "projekt":
        require(not (a.wechsel and (a.neu or a.journal_uebernehmen)), "Wechsel und Neuanlage sind getrennt.")
        if a.wechsel:
            profile = profiles.change(main, a.name, a.autor, a.email, a.github, a.lokal, b)
        else:
            with lock(b.home / "profile.lock"):
                profile = profiles.register(
                    main, a.name, a.autor, a.email, a.github, local=a.lokal, create=a.neu, adopt=a.journal_uebernehmen
                )
        return profile
    if op == "ersatz":
        models = library.replacements(library.DEFAULT, a.lokal, a.openai, a.codex)
        ledger.commit(main, ["00-Skills/rollen.json"], "Ersatzmodelle eingerichtet")
        return models
    if op == "modelle":
        models = library.models(library.DEFAULT, a.opus, a.sonnet, a.codex)
        ledger.commit(main, ["00-Skills/rollen.json"], "Modelle eingerichtet")
        return models
    if op in ("rollen", "skills", "sichern"):
        cfg = library.read_config(library.DEFAULT)
        for key in library.MODES:
            library.select(
                list("a" + ext for exts in cfg["dateitypen"].values() for ext in exts),
                "LEITUNG" if key in library.LEADERS else "GETESTET" if key == "reviewer" else "AKTIV",
                key,
            )
        if op == "rollen":
            return cfg
        names = sorted(p.name for p in library.DEFAULT.iterdir() if p.is_dir())
        for name in names:
            library.read_skill(library.DEFAULT, name)
        if op == "sichern":
            ledger.save_rules(main, names)
        return dict(ordner=str(library.DEFAULT), skills=names)
    if op == "demo":
        from demo import demo

        return demo(sys.modules[__name__], a.wahl, a.interaktiv and not a.json, a.json)
    if op == "doctor":
        return doctor()
    if op == "scan":
        return scan(a.ordner)
    if not b:
        target = Path(a.state or HERE / "Zustand").resolve()
        require(
            target.parent.name != ".herdr-factory"
            and not (target.name == "herdr-factory" and target.parent.name == ".git"),
            "Verwaltete Aufträge über hf öffnen.",
        )
        b = Board(target)
    if op == "check":
        with lock(b.home / "slots.lock"):
            job = b.get(a.key) if a.key else None
            if job:
                require(not job["session"], "Die Sitzung läuft oder ist reserviert.")
                require(job["status"] in ("BEREIT", "AKTIV", "GETESTET"), "Auftrag derzeit nicht startbar.")
            return b.admit(job)
    if op == "liste":
        return [
            dict(
                id=t["id"],
                projekt=Path(t["repo"]).name,
                status=t["status"],
                title=t["title"],
                pending=t["pending"] if t["status"] == "WARTET" else None,
            )
            for t in b.all()
            if not own or t["profile"]["name"] == own
        ]
    if op == "neu":
        return b.add(a.projekt, a.titel, a.ziel, a.datei, resources=a.ressource)
    if op == "issue":
        from issue_bridge import read_issue

        with github(profiles.load(main, a.projekt), a.repo):
            issue = read_issue(a.repo, a.nummer)
        return b.add(a.projekt, issue["title"], a.ziel, a.datei, issue=issue, resources=a.ressource)
    if op == "import":
        return b.restore(a.quelle, a.projekt)
    if op == "wache":
        require(a.intervall >= 15, "Mindestens 15 Sekunden Abstand.")
        import github_reads

        if a.einmal:
            return poll(b)
        window = github_reads.Window()
        while True:
            with window.cycle():
                result = poll(b)
            print(now(), json.dumps(result, ensure_ascii=False), flush=True)
            time.sleep(a.intervall)
    key = a.key.split("-Q")[0] if op in ("antwort", "senden") else a.key
    b.path(key)
    if op == "zeige":
        return b.get(key)
    with lock(b.home / (key + ".lock")):
        t = b.get(key)
        if op in ("melden", "delegieren"):
            return control.lead(b, t["profile"]["name"] if op == "delegieren" else None, confirm=True, t=t)
        if op == "handoff":
            require(not a.anfordern or a.bestaetigt, "Anfrage mit --bestaetigt bestätigen.")
            return supervision.handoff(b, t, "Manueller Stand", a.notiz, a.anfordern)
        if op == "brief":
            b.profile(t)
            return brief(t, a.rolle, a.skill)
        if op == "abmelden":
            return supervision.finish(b, t, a.notiz)
        require(not t["session"], "Sitzung und Pane prüfen, nach Ende mit abmelden --beendet freigeben.")
        if op == "archivieren":
            require(t["status"] not in ("ABGENOMMEN", "ARCHIVIERT"), "Auftrag bereits abgeschlossen.")
            t.update(status="ARCHIVIERT")
            return b.save(t, "Archiviert ohne Freigabe")
        if op == "start":
            return b.start(t)
        if op == "pause":
            require(t["status"] in ("AKTIV", "GETESTET", "GEPRUEFT"), "Kein pausierbarer Auftrag.")
            t.update(status="BEREIT", tested=None, review=None)
            return b.save(t, "Pausiert")
        if op == "sitzung":
            return launch(b, t, a.rolle, a.skill, a.uebernehmen)
        if op == "frage":
            return b.question(t, a.text, a.option)
        if op == "antwort":
            return b.answer(t, a.key, a.text)
        if op == "senden":
            return send(b, t, a)
        if op == "festhalten":
            return control.commit_job(b, t, a.text)
        if op == "test":
            return b.test(t, a.befehl)
        if op == "urteil":
            return b.review(t, a.sha, a.von, a.befund, a.ok)
        if op == "abnehmen":
            return b.accept(t, a.sha)
        if op == "patch":
            return b.patch(t, a.ziel)
        if op == "export":
            return b.export(t, a.ziel)
        raise ValueError("Unbekannter Befehl.")


if __name__ == "__main__":
    os.umask(0o077)
    args = parser().parse_args()
    try:
        display(args, run(args))
    except (ValueError, RuntimeError, OSError, sp.SubprocessError, KeyError, TypeError, AttributeError) as err:
        sys.exit("Fehler · " + printable(str(err)))
    except KeyboardInterrupt:
        sys.exit("Angehalten. Status mit liste prüfen.")
