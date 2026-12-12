"""Projektgebundene GitHub-Aufgaben. Nur senden veröffentlicht einen Kommentar."""

import re
import shutil

from jobs import lock, question_text, require, waiting


def github(profile, repo):
    import issue_bridge

    require(
        profile and profile["login"] and profile["github"], "Im Hauptordner ein GitHub-Profil mit Login registrieren."
    )
    require(repo.lower() == profile["github"].lower(), "Ziel weicht vom Projektprofil ab.")
    require(shutil.which("gh"), "GitHub CLI (gh) installieren und das Projektkonto anmelden.")
    return issue_bridge.account(profile["login"])


def send(board, t, args):
    import issue_bridge

    q = waiting(t, args.key)
    require(not q.get("persoenlich"), "Persönliche Fragen bleiben im Projekt.")
    require(not q.get("github"), "Frage bereits verknüpft.")
    require(all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}", x) for x in args.erlaube), "Ungültiger GitHub-Login.")
    if "issue" in t:
        require(
            t["issue"]["url"].lower() == f"https://github.com/{args.repo}/issues/{args.issue}".lower(),
            "Ziel weicht vom eingelesenen GitHub-Issue ab.",
        )
    body = question_text(q)
    profile = board.profile(t)
    if board.main:
        import project_journal

        project_journal.check(board.main, profile)
    with github(profile, args.repo):
        comment = issue_bridge.publish(args.repo, args.issue, q["key"], body)
    t.setdefault("issue", {"url": f"https://github.com/{args.repo}/issues/{args.issue}"})
    q["github"] = dict(repo=args.repo, issue=args.issue, after=comment, allowed=args.erlaube)
    return board.save(t, "Frage auf GitHub verknüpft")


def poll(board):
    import issue_bridge

    result = []
    for item in board.all():
        if item["status"] == "ARCHIVIERT" or not (item["pending"] or {}).get("github"):
            continue
        key = item["id"]
        try:
            with lock(board.home / (key + ".lock")):
                t = board.get(key)
                q = waiting(t, item["pending"]["key"])
                with github(board.profile(t), q["github"]["repo"]):
                    reply = issue_bridge.read_answer(key=q["key"], question=question_text(q), **q["github"])
                if reply:
                    board.answer(t, q["key"], reply["text"], reply["author"], reply["id"])
                result.append(dict(id=key, status=t["status"]))
        except (RuntimeError, ValueError, OSError) as exc:
            result.append(dict(id=key, fehler=str(exc)))
    return result
