#!/usr/bin/env python3
"""Herdr Factory · lokale Zustände, Sitzungen und Entscheidungen."""

import json
import os
import subprocess as sp
import sys
import time
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("Python ab 3.10 erforderlich.")
sys.dont_write_bytecode = True

import budget
import diff_view
import control
import knowledge
import ledger
import project_journal as journal
import project_profiles as profiles
import proposals
import session_runner
import skill_library as library
import supervision
import watch
import workflow
import time_limit
import teams
import toolchain
import scheduling
from board import Board
from interface import display, parser
from issue_ops import github, poll, send
from jobs import (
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
from setup_factory import ROOT as HERE
from workers import brief, launch, plan_for, resume

__all__ = ["Board", "TestFailed", "clean", "checkout", "git", "head", "brief", "require", "run", "parser", "display"]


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
        "leitstand", "adr", "recherche",
        "vorschlaege",
        "freigeben",
        "ablehnen",
        "statistik",
        "handoff",
        "ersatz",
        "zugang",
        "team",
        "umgebung",
        "werkzeug",
        "laufzeit",
        "zeitlimit",
        "warteschlange", "einreihen", "austragen", "wiederanlauf",
        "persoenlich",
        "sichern",
        "journal",
        "projekte",
        "check",
        "projekt",
        "modelle",
        "sitzung",
        "fortsetzen",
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
    if op in ("adr", "recherche"):
        return knowledge.command(b, a)
    if op in ("freigeben", "ablehnen"):
        return proposals.approve(b, a.code, op == "freigeben", getattr(a, "grund", None))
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
        models = library.replacements(library.DEFAULT, a.lokal, a.openai, a.codex, a.denkstufe)
        ledger.commit(main, ["00-Skills/rollen.json"], "Ersatzmodelle eingerichtet")
        return models
    if op == "zugang":
        return budget.configure(b, a)
    if op == "team":
        return teams.configure(b, a)
    if op == "umgebung":
        return toolchain.inspect(b, a.projekt, a.pruefen)
    if op == "warteschlange":
        return scheduling.queue(b, a.bestaetigt)
    if op == "wiederanlauf":
        return scheduling.recovery(b, a.key, a.bestaetigt)
    if op == "modelle":
        models = library.models(library.DEFAULT, a.opus, a.sonnet, a.codex, a.denkstufe)
        ledger.commit(main, ["00-Skills/rollen.json"], "Modelle eingerichtet")
        return models
    if op in ("rollen", "skills", "sichern"):
        return library.overview(op, main)
    if op == "demo":
        from demo import demo

        return demo(sys.modules[__name__], a.wahl, a.interaktiv and not a.json, a.json)
    if op == "doctor":
        return session_runner.doctor(main, a.projekt)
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
        return b.summary(own)
    if op == "neu":
        return b.add(a.projekt, a.titel, a.ziel, a.datei, resources=a.ressource, clarify=a.klaeren)
    if op == "issue":
        from issue_bridge import read_issue

        with github(profiles.load(main, a.projekt), a.repo):
            issue = read_issue(a.repo, a.nummer)
        return b.add(a.projekt, issue["title"], a.ziel, a.datei, issue=issue, resources=a.ressource, clarify=a.klaeren)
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
        if op == "zeitlimit":
            return time_limit.configure(b, t, a.minuten, a.bestaetigt)
        if op in ("melden", "delegieren"):
            return control.lead(b, t["profile"]["name"] if op == "delegieren" else None, confirm=True, t=t,
                                expected=getattr(a, "erwartet", None))
        if op == "handoff":
            require(not a.anfordern or a.bestaetigt, "Anfrage mit --bestaetigt bestätigen.")
            if getattr(a, "erwartet", None):
                require(t["session"], "Sitzung beendet.")
                budget.confirm(budget.current(t["session"]), a.erwartet)
            return supervision.handoff(b, t, "Manueller Stand", a.notiz, a.anfordern)
        if op == "brief":
            b.profile(t)
            return brief(t, plan=plan_for(b, t, a.rolle, a.skill, a.uebernehmen)) if main else brief(t, a.rolle, a.skill)
        if op == "abmelden":
            return supervision.finish(b, t, a.notiz)
        if op == "fortsetzen":
            return resume(b, t, a.text, getattr(a, "erwartet", None))
        require(not t["session"], "Sitzung und Pane prüfen, nach Ende mit abmelden --beendet freigeben.")
        if op == "archivieren":
            require(t["status"] not in ("ABGENOMMEN", "ARCHIVIERT"), "Auftrag bereits abgeschlossen.")
            t.pop("warteschlange", None)
            t.update(status="ARCHIVIERT")
            return b.save(t, "Archiviert ohne Freigabe")
        if op in ("einreihen", "austragen"):
            return scheduling.enqueue(b, t, remove=op == "austragen")
        if op == "start":
            return b.start(t)
        if op == "klaeren":
            workflow.clarify(t)
            return b.save(t, "Auftragsklärung begonnen")
        if op == "pause":
            require(t["status"] in ("AKTIV", "GETESTET", "GEPRUEFT"), "Kein pausierbarer Auftrag.")
            t.update(status="BEREIT", tested=None, review=None)
            return b.save(t, "Pausiert")
        if op == "sitzung":
            return launch(b, t, a.rolle, a.skill, a.uebernehmen,
                          reason=a.grund, approval=getattr(a, "freigabe", None), expected=getattr(a, "erwartet", None))
        if op == "frage":
            return b.question(t, a.text, a.option)
        if op == "werkzeug":
            return toolchain.request(b, t, a.name + " " + a.version + " " + supervision.shareable(a.grund))
        if op == "laufzeit":
            return toolchain.provide(b, t, a.bestaetigt, a.sha256)
        if op == "persoenlich":
            return supervision.personal(b, t, a.frage, a.bestaetigt, a.cli)
        if op == "antwort":
            if (t["pending"] or {}).get("persoenlich"):
                require(not hasattr(a, "freigabe"), "Persönliche Frage selbst mit ./hf antwort entscheiden.")
                supervision.shareable(a.text)
            return b.answer(t, a.key, a.text)
        if op == "senden":
            return send(b, t, a)
        if op == "festhalten":
            return control.commit_job(b, t, a.text)
        if op == "test":
            return b.test(t, a.befehl)
        if op == "vergleich":
            return diff_view.show(b, t)
        if op == "urteil":
            return b.review(t, a.sha, a.von, a.befund, a.ok, {k: getattr(a, k) for k in workflow.GRADES})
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
