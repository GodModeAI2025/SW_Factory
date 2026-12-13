"""Herdr transports suggestions. Only a separate operator confirmation can apply one."""

import hashlib
import json
import re
import select
import sys
import time

import adr_review
import budget
import control
import decisions
import herdr_link as link
import jobs
import knowledge
import ledger
import project_profiles
import skill_library as library
import workers
import teams
from jobs import require

GUIDE = adr_review.GUIDE + """
Du hast keinen direkten Zugriff auf hf oder Herdr. Schlage jeweils einen Schritt als einzelne Zeile vor.
Format HF_PLAN KANAL NUMMER AKTION DATEN HF_ENDE. Verwende als KANAL den Sitzungscode unten und als NUMMER eine
neue aufsteigende ganze Zahl ab 1. Kein Markdown. Nach der Zeile auf Rückmeldung warten. Keine Befehle vorschlagen.
NEU erwartet ["Projekt","Titel","Ziel",["pfad/datei"],["simulator","port:9000"]]. Nenne alle geteilten Ressourcen, sonst [].
Die Factory klärt bei NEU vier Punkte einzeln. Zeige jeweils eine offene Frage mit Empfehlung und Begründung.
START und HANDOFF erwarten nur die Auftragskennung. Die Meta kann DELEGIEREN mit der Auftragskennung vorschlagen.
EINREIHEN erwartet die Kennung. Der Leitstand reserviert erst bei freien Ressourcen. Das startet kein Modell.
WEITER erwartet Kennung und kurzen Hinweis für eine bereite Sitzung ohne Abschlussmeldung im selben Auftrag.
ARBEIT erwartet die Kennung und eine Rolle aus architekt, entwickler, tester, reviewer oder dem Team des Auftrags.
WECHSEL erwartet die Kennung, codex, lokal oder openai und einen kurzen Grund nach gesicherter Übergabe.
Keine Logins, Tokens oder Kontowechsel anfordern. Bei einer Sperre den Stand sichern und auf Freigabe warten.
FRAGE und FESTHALTEN erwarten Kennung und Text. ANTWORT erwartet die vollständige Fragekennung und den Antworttext.
Freigabe, Prüfung der Lanes, I/O und Ausführung liegen ausschließlich beim Leitstand. Nur übermittelte Daten verwenden.
Sitzungscode """


def read(s):
    if not s.get("channel"):
        return None
    content = link.terminal_text(s, 70)
    pattern = (
        r"(?m)^[ \t│•●]*HF_PLAN " + re.escape(s["channel"]) + r" ([1-9][0-9]{0,7}) ([^\r\n]{1,2048}?) HF_ENDE[ \t│]*$"
    )
    rows = [
        (int(n), jobs.line(text, 2048)) for n, text in re.findall(pattern, content) if int(n) > s.get("processed", 0)
    ]
    if not rows:
        return None
    latest = rows[-1]
    require(all(n < latest[0] or (n, body) == latest for n, body in rows), "Mehrdeutige Leitungsanfrage.")
    return latest


def parse(board, s, text):
    action, _, payload = text.partition(" ")
    if action in knowledge.ACTIONS:
        return knowledge.prepare(board, s, action, payload)
    if action == "NEU":
        spec = json.loads(payload)
        require(isinstance(spec, list) and len(spec) in (4, 5), "Auftragsdaten prüfen.")
        name, title, goal, paths = spec[:4]
        require(not s["project"] or s["project"] == name, "Fremdes Projekt.")
        profile = project_profiles.load(board.main, name)
        args = ["neu", name, jobs.line(title), "--ziel", jobs.line(goal), "--klaeren"]
        for path in jobs.scope(paths):
            args.extend(["--datei", path])
        for resource in jobs.resource_names(spec[4] if len(spec) == 5 else []):
            args.extend(["--ressource", resource])
        return name, args, [profile, jobs.head(board.main / name), teams.assigned(board, name)[1]]
    key, _, value = payload.partition(" ")
    ticket = key.split("-Q")[0]
    require(re.fullmatch(jobs.ID, ticket), "Unzulässige Kennung.")
    t = board.get(ticket)
    name = t["profile"]["name"]
    require(not s["project"] or name == s["project"], "Fremdes Projekt.")
    require(key == ticket or action == "ANTWORT", "Auftragskennung prüfen.")
    if action == "START" and not value:
        args = ["start", key]
    elif action == "EINREIHEN" and not value:
        args = ["einreihen", key, "--bestaetigt"]
    elif action == "DELEGIEREN" and not value and not s["project"]:
        args = ["delegieren", key, "--bestaetigt"]
    elif action == "HANDOFF" and not value:
        args = ["handoff", key, "--anfordern", "--bestaetigt"]
    elif action == "WEITER":
        args = ["fortsetzen", key, "--text=" + jobs.line(value, 1200), "--bestaetigt"]
    elif action == "ARBEIT" and (value in teams.ROLES or value in teams.group(t)):
        args = ["sitzung", key, "--rolle", value, "--bestaetigt"]
    elif action == "WECHSEL":
        way, _, reason = value.partition(" ")
        require(way in ("codex", "openai", "lokal"), "Ungültiger Ersatzweg.")
        args = ["sitzung", key, "--uebernehmen", way, "--bestaetigt"]
        if reason:
            args.append("--grund=" + jobs.line(reason, 240))
    elif action in ("FESTHALTEN", "FRAGE", "ANTWORT"):
        if action == "ANTWORT":
            q = jobs.waiting(t, key)
            require(not q.get("persoenlich") and q.get("thema") != "review", "Diese Frage entscheidet die Person selbst.")
        args = [action.lower(), key, jobs.line(value)]
    else:
        raise ValueError("Keine zulässige Leitungsanfrage.")
    binding = [t["profile"], t["base"], t["status"], t["scope"], t["goal"], t["pending"], len(t["events"])]
    if t["clone"]:
        binding.append(jobs.head(board.checked(t)))
    return name, args, binding


def preview(board, name, args):
    if args[0] == "delegieren":
        current = control.read(control.location(board, name)[1])
        if current:
            return budget.current(current)
        return budget.plan_for(board, name, library.select([], "LEITUNG", "orchestrator"))
    if args[0] in ("sitzung", "handoff", "fortsetzen"):
        t = board.get(args[1])
        if args[0] in ("handoff", "fortsetzen"):
            require(t["session"], "Keine aktive Sitzung.")
            return budget.current(t["session"])
        if args[2] == "--rolle":
            return workers.plan_for(board, t, args[3])
        return workers.plan_for(board, t, replacement=args[3])


def requests(board):
    for session in control.leaders(board):
        try:
            row = read(session)
            if not row:
                continue
            decisions.current(board, session)
            counter, text = row
            name, args, scope = parse(board, session, text)
            require(budget.visible(board, session, name), "Dieses Projekt nur über lokale Leitung bearbeiten.")
            plan = preview(board, name, args)
            expected = budget.binding(plan) if plan else None
            if expected:
                scope.append(expected)
            value = [session["name"], counter, args, scope, jobs.head(board.main)]
            code = hashlib.sha256(ledger.text(value).encode()).hexdigest()[:12]
            data = dict(projekt=name, leitung=session["role"], vorschlag=text, code=code)
            if args[0] in knowledge.ACTIONS:
                data.update(knowledge.preview(args))
            if plan:
                data["start"] = budget.describe(plan)
                if plan["zugang"]["rest"] == 0:
                    data["hinweis"] = "Budget erschöpft. Kein weiterer API-Aufruf."
                    data.pop("code")
                elif plan["zugang"]["art"] == "API":
                    data["hinweis"] = "Modellkosten möglich."
            yield session, counter, args, expected, data
        except (ValueError, RuntimeError, OSError, TypeError, KeyError, RecursionError):
            yield (
                session,
                None,
                None,
                None,
                dict(leitung=session["name"], hinweis="Leitungsanfrage nicht eindeutig. Keine Freigabe."),
            )


def pending(board):
    return [item[-1] for item in requests(board)]


def approve(board, code, accept, reason=None):
    import factory

    require(re.fullmatch("[0-9a-f]{12}", code), "Den vollständigen Freigabecode verwenden.")
    with jobs.lock(board.home / "leitung.lock"):
        found = [x for x in requests(board) if x[-1].get("code") == code]
        require(len(found) == 1, "Vorschlag abgelaufen, unbekannt oder bereits entschieden.")
        leader, index, args, expected, _ = found[0]
        path = control.location(board, leader["project"])[1]
        require(reason is None or (not accept and args[0] == "ADR_QS"), "Grund nur bei Ablehnung einer ADR-Freigabe.")
        if args[0] in knowledge.ACTIONS:
            result = knowledge.decide(board, leader, args, code, accept, reason)
            leader["processed"] = index
            ledger.write(path, ledger.text(leader))
            return result
        leader["processed"] = index
        ledger.write(path, ledger.text(leader))
    if not accept:
        return dict(abgelehnt=code)
    # Arguments are constructed above from typed fields. No text is ever passed to a shell.
    try:
        request = factory.parser().parse_args(["--hauptordner", str(board.main), *args])
    except SystemExit:
        raise ValueError("Unzulässige Felder im Vorschlag.") from None
    request.freigabe = code
    request.erwartet = expected
    return factory.run(request)


def wait(board, seconds):
    deadline = time.monotonic() + seconds
    if not sys.stdin.isatty():
        time.sleep(seconds)
        return
    while time.monotonic() < deadline:
        if not select.select([sys.stdin], [], [], max(0, deadline - time.monotonic()))[0]:
            return
        text = sys.stdin.readline()
        if not text:
            time.sleep(max(0, deadline - time.monotonic()))
            return
        match = re.fullmatch(r"(ja|nein) ([0-9a-f]{12})(?: (.{1,500}))?", text.strip())
        if text.strip() == "aktualisieren ja":
            try:
                print(knowledge.refresh(board, True), flush=True)
            except (ValueError, RuntimeError, OSError) as exc:
                print("Angehalten ·", exc, flush=True)
            return
        if not match:
            print("Freigaben im Leitstand mit ja CODE oder nein CODE.", flush=True)
            continue
        try:
            result = approve(board, match[2], match[1] == "ja", match[3])
            print("Entscheidung verarbeitet.", flush=True)
            if isinstance(result, dict) and "angenommen" in result and "datei" in result:
                print("ADR gespeichert ·", result["datei"], flush=True)
                print("Veraltete Leitungen neu starten mit »aktualisieren ja«. Modellkosten möglich.", flush=True)
        except (ValueError, RuntimeError, OSError) as exc:
            print("Angehalten ·", exc, flush=True)
        return
