"""Zulässige Meldungen im Leitstand. Der Vorschlag selbst führt keinen Auftrag aus."""

import json

import adr_review
import adr_scan
import budget
import control
import decision_log as log
import decisions
import jobs
import prior_art
import project_profiles as profiles
from jobs import require

ACTIONS = (*prior_art.ACTIONS, "ADR_ENTWURF", "ADR_QS", "ADR_ZURUECK")


def prepare(board, leader, action, payload):
    budget.live(leader)
    values = json.loads(payload)
    require(isinstance(values, list) and values, "JSON-Liste erwartet.")
    if action in ("ADR_QS", "ADR_ZURUECK"):
        data = adr_review.review(board, leader, action, values)
        name = data["entwurf"]["projekt"]
    else:
        name, *values = values
        require(name is None or (isinstance(name, str) and name), "Projekt oder null erforderlich.")
        require(not leader["project"] or name == leader["project"], "Fremder Geltungsbereich.")
        if action in ("RECHERCHE", "QUELLE"):
            require(leader["zugang"]["art"] != "lokal", "Keine externe Suche durch eine lokal gebundene Leitung.")
        require(budget.visible(board, leader, name), "Lokal gebundenes Projekt.")
        if action == "ADR_ENTWURF":
            data = adr_review.draft(name, values, dict(rolle=leader["role"], sitzung=leader["name"]))
        else:
            data = prior_art.prepare(board, name, action, values)
    identity = profiles.load(board.main, name) if name else None
    return name, [action, name, data], [identity, leader["adr_stand"]]


def preview(args):
    action, name, data = args
    label = {
        "ADR_QS": "Regel verbindlich freigeben",
        "ADR_ZURUECK": "Entwurf zur Überarbeitung zurückgeben",
        "ADR_ENTWURF": "Nur zur QS einreichen",
        "RECHERCHE": "Öffentliche Suchwörter an GitHub senden",
        "QUELLE": "Öffentlichen Commit und Lizenzbeleg bei GitHub abrufen",
        "BEFUND": "Nur Bewertung im Git dokumentieren",
    }
    details = {k: v for k, v in data.items() if k != "profilstand"}
    return dict(entscheidung=label[action], geltung=("Projekt " + name if name else "Gesamte Factory"),
                vorlage=details)


def describe(row):
    data = row["vorlage"]
    lines = [f"\n{row['entscheidung']} · {row['geltung']} · {row['leitung']}"]
    if "anfrage" in data:
        lines += [f"  {data['methode']} · {data['ziel']} · {data['umfang']}", "  Versand · " + data["anfrage"]]
    elif "quelle" in data:
        lines.append("  " + data["quelle"]["baum"] + " · " + data["modus"])
        lines += ["  " + key + " · " + data[key] for key in ("eignung", "pflichten", "offen", "hinweis")]
    else:
        item = data.get("entwurf", data)
        lines += ["  " + k + " · " + v for k, v in item["inhalt"].items()]
        lines += ["  " + k + " · " + v for k, v in data.get("meta_qs", {}).items()]
        lines.append("  Herkunft · " + json.dumps(item["ursprung"], ensure_ascii=False))
        lines.append("  SHA-256 · " + item["sha256"])
    return "\n".join(lines + ["  ja " + row["code"] + "  /  nein " + row["code"]])


def decide(board, leader, args, code, accept, reason):
    action, project, data = args
    decisions.current(board, leader)
    if action in ("ADR_QS", "ADR_ZURUECK"):
        if not accept and action == "ADR_ZURUECK":
            return dict(abgelehnt=code, status="Entwurf bleibt offen")
        return adr_review.decide(board, data, leader, code, accept, reason)
    if not accept:
        return dict(abgelehnt=code)
    if action == "ADR_ENTWURF":
        return adr_review.register(board.main, data)
    return prior_art.execute(board, project, action, data, code)


def monitor(board):
    yield from adr_scan.overview(board)
    for leader in control.leaders(board):
        try:
            decisions.current(board, leader)
        except (RuntimeError, ValueError, OSError):
            yield dict(id="regelstand-" + leader["name"], projekt=leader["project"],
                       hinweis="Leitung gesperrt. ADR-Stand prüfen, danach ./hf adr --aktualisieren --bestaetigt")


def refresh(board, confirm):
    result = []
    for session in list(control.leaders(board)):
        project = session["project"]
        current = log.digest(decisions.leadership(board, session))
        if session.get("adr_stand") == current:
            continue
        row = dict(rolle=session["role"], projekt=project, bisher=session["name"], start="Neustart freigeben")
        if confirm:
            control.lead(board, project, end=True, replace=session["name"])
            row["start"] = control.lead(board, project, confirm=True)["name"]
        result.append(row)
    return result


def command(board, args):
    if args.action == "recherche":
        if args.projekt:
            profiles.load(board.main, args.projekt)
        return prior_art.records(board.main, args.projekt)
    require(not args.bestaetigt or args.aktualisieren, "Nur --aktualisieren verwendet --bestaetigt.")
    if args.aktualisieren:
        return refresh(board, args.bestaetigt)
    if args.aktiv:
        return decisions.inventory(board.main)
    if args.einreichen:
        with jobs.lock(board.home / "leitung.lock"):
            return adr_scan.submit(board, args.einreichen)
    return list(adr_scan.overview(board, history=True))
