"""Herdr transports suggestions. Only a separate operator confirmation can apply one."""

import hashlib
import json
import re
import select
import sys
import time

import control
import herdr_link as link
import jobs
import ledger
import project_profiles
from jobs import require

GUIDE = """
Du hast keinen direkten Zugriff auf hf oder Herdr. Schlage jeweils einen Schritt als einzelne Zeile vor.
Format HF_PLAN KANAL NUMMER AKTION DATEN HF_ENDE. Verwende als KANAL den Sitzungscode unten und als NUMMER eine
neue aufsteigende ganze Zahl ab 1. Kein Markdown. Nach der Zeile auf Rückmeldung warten. Keine Befehle vorschlagen.
NEU erwartet ["Projekt","Titel","Ziel",["pfad/datei"],["simulator","port:9000"]]. Nenne alle geteilten Ressourcen, sonst [].
START und HANDOFF erwarten nur die Auftragskennung. Die Meta kann DELEGIEREN mit der Auftragskennung vorschlagen.
ARBEIT erwartet die Kennung und eine Rolle aus architekt, entwickler, tester, reviewer.
WECHSEL erwartet die Kennung und codex, lokal oder openai nach gesicherter Übergabe.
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
    if action == "NEU":
        spec = json.loads(payload)
        require(isinstance(spec, list) and len(spec) in (4, 5), "Auftragsdaten prüfen.")
        name, title, goal, paths = spec[:4]
        require(not s["project"] or s["project"] == name, "Fremdes Projekt.")
        profile = project_profiles.load(board.main, name)
        args = ["neu", name, jobs.line(title), "--ziel", jobs.line(goal)]
        for path in jobs.scope(paths):
            args.extend(["--datei", path])
        for resource in jobs.resource_names(spec[4] if len(spec) == 5 else []):
            args.extend(["--ressource", resource])
        return name, args, [profile, jobs.head(board.main / name)]
    key, _, value = payload.partition(" ")
    ticket = key.split("-Q")[0]
    require(re.fullmatch(jobs.ID, ticket), "Unzulässige Kennung.")
    t = board.get(ticket)
    name = t["profile"]["name"]
    require(not s["project"] or name == s["project"], "Fremdes Projekt.")
    require(key == ticket or action == "ANTWORT", "Auftragskennung prüfen.")
    if action == "START" and not value:
        args = ["start", key]
    elif action == "DELEGIEREN" and not value and not s["project"]:
        args = ["delegieren", key, "--bestaetigt"]
    elif action == "HANDOFF" and not value:
        args = ["handoff", key, "--anfordern", "--bestaetigt"]
    elif action == "ARBEIT" and value in ("architekt", "entwickler", "tester", "reviewer"):
        args = ["sitzung", key, "--rolle", value, "--bestaetigt"]
    elif action == "WECHSEL" and value in ("codex", "openai", "lokal"):
        args = ["sitzung", key, "--uebernehmen", value, "--bestaetigt"]
    elif action in ("FESTHALTEN", "FRAGE", "ANTWORT"):
        if action == "ANTWORT":
            jobs.waiting(t, key)
        args = [action.lower(), key, jobs.line(value)]
    else:
        raise ValueError("Keine zulässige Leitungsanfrage.")
    binding = [t["profile"], t["base"], t["status"], t["scope"], t["goal"], t["pending"], len(t["events"])]
    if t["clone"]:
        binding.append(jobs.head(board.checked(t)))
    return name, args, binding


def requests(board):
    for session in control.leaders(board):
        try:
            row = read(session)
            if not row:
                continue
            counter, text = row
            name, args, scope = parse(board, session, text)
            value = [session["name"], counter, args, scope, jobs.head(board.main)]
            code = hashlib.sha256(ledger.text(value).encode()).hexdigest()[:12]
            data = dict(projekt=name, leitung=session["role"], vorschlag=text, code=code)
            if args[0] in ("sitzung", "delegieren", "handoff"):
                data["hinweis"] = "Modellkosten möglich. Codex nur eingeschränkt öffnen."
            yield session, counter, args, data
        except (ValueError, RuntimeError, OSError, TypeError, KeyError, RecursionError):
            yield (
                session,
                None,
                None,
                dict(leitung=session["name"], hinweis="Leitungsanfrage nicht eindeutig. Keine Freigabe."),
            )


def pending(board):
    return [item[-1] for item in requests(board)]


def approve(board, code, accept):
    import factory

    require(re.fullmatch("[0-9a-f]{12}", code), "Den vollständigen Freigabecode verwenden.")
    with jobs.lock(board.home / "leitung.lock"):
        found = [x for x in requests(board) if x[-1].get("code") == code]
        require(len(found) == 1, "Vorschlag abgelaufen, unbekannt oder bereits entschieden.")
        leader, index, args, _ = found[0]
        path = control.location(board, leader["project"])[1]
        leader["processed"] = index
        ledger.write(path, ledger.text(leader))
    if not accept:
        return dict(abgelehnt=code)
    # Arguments are constructed above from typed fields. No text is ever passed to a shell.
    try:
        request = factory.parser().parse_args(["--hauptordner", str(board.main), *args])
    except SystemExit:
        raise ValueError("Unzulässige Felder im Vorschlag.") from None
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
        match = re.fullmatch(r"(ja|nein) ([0-9a-f]{12})", text.strip())
        if not match:
            print("Freigaben im Leitstand mit ja CODE oder nein CODE.", flush=True)
            continue
        try:
            approve(board, match[2], match[1] == "ja")
            print("Entscheidung verarbeitet.", flush=True)
        except (ValueError, RuntimeError, OSError) as exc:
            print("Angehalten ·", exc, flush=True)
        return
