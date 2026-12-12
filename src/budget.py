"""Private monthly API request caps. One locked file per project and a separate one for Meta."""

import fcntl
import hashlib
import json
import re
import secrets
from contextlib import contextmanager, nullcontext
from pathlib import Path

import jobs
import ledger
import meter
import project_journal
import project_profiles
import skill_library as library
import time_limit
from jobs import require

DEFAULTS = dict(modus="rollen", profil="STANDARD", budgetname=None, anfragen=None, ausgabe=None, rollen={})
PROFILE = r"[A-Z][A-Z0-9_]{0,31}"
LIMIT = 10**9
MISSING = "Zugang fehlt. Vorhandene Sicherung prüfen oder einmalig mit ./hf zugang und --bestaetigt einrichten."


def folder(board, project):
    return board.home if project is None else project_journal.workspace(board.main, project)


def named(data):
    if not isinstance(data, dict) or "kostenstelle" not in data:
        return data
    require("budgetname" not in data, "Budgetname doppelt angegeben.")
    result = data.copy()
    result["budgetname"] = result.pop("kostenstelle")
    return result


def validate(rules, project):
    require(isinstance(rules, dict) and rules.keys() == DEFAULTS.keys(), "Unvollständige Zugangsregeln.")
    require(rules["modus"] in ("rollen", "lokal"), "Ungültiger Zugangsmodus.")
    require(isinstance(rules["profil"], str) and re.fullmatch(PROFILE, rules["profil"]), "Profil als Kurzname angeben.")
    label = rules["budgetname"]
    require(label is None or re.fullmatch(r"[\w. -]{1,60}", jobs.line(label, 60)) and label == label.strip(),
            "Budgetname mit höchstens 60 Zeichen angeben.")
    for key in ("anfragen", "ausgabe"):
        v = rules[key]
        require(v is None or type(v) is int and (0 if key == "anfragen" else 1) <= v <= LIMIT,
                "Ungültige Grenze für " + key)
    counts(rules["rollen"], project, LIMIT)


def counts(data, project, maximum):
    require(isinstance(data, dict) and all(
        k in library.MODES and (k == "meta") == (project is None)
        and type(v) is int and 0 <= v <= maximum for k, v in data.items()
    ), "Rollen und Anfragen des Zugangs prüfen.")


@contextmanager
def locked(area, project, create=False):
    require(area.is_dir() and area == area.resolve(), "Unklarer Budgetordner.")
    with ledger.safe(area, "zugang.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        path = ledger.safe(area, "zugang.json")
        month = jobs.now()[:7]
        if create and not path.exists():
            initial = dict(projekt=project, regeln=DEFAULTS, stand=secrets.token_hex(16), monat=month, verbraucht={})
            ledger.write(path, ledger.text(initial))
        require(path.is_file() and path.stat().st_nlink == 1, MISSING)
        state = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=library.unique)
        require(isinstance(state, dict) and set(state) == {"projekt", "regeln", "stand", "monat", "verbraucht"}
                and state["projekt"] == project, "Budget gehört nicht zu diesem Projekt.")
        require(isinstance(state["stand"], str) and re.fullmatch("[0-9a-f]{32}", state["stand"]),
                "Unklarer Stand der Zugangsregeln.")
        state["regeln"] = named(state["regeln"])
        validate(state["regeln"], project)
        counts(state["verbraucht"], project, 10**15)
        require(isinstance(state["monat"], str) and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", state["monat"])
                and state["monat"] <= month, "Budgetmonat prüfen.")
        if state["monat"] != month:
            state.update(monat=month, verbraucht={})
        yield path, state


def initialize(area, project):
    with locked(area, project, create=not (area / "zugang.lock").exists()):
        pass


def number(value):
    if value == "offen":
        return None
    require(re.fullmatch(r"[0-9]{1,10}", value), "Ganze Zahl oder offen angeben.")
    return int(value)


def configure(board, args):
    project = args.projekt
    if project is not None:
        project_profiles.load(board.main, project)
    changes = {key: getattr(args, key) for key in DEFAULTS if getattr(args, key, None) is not None}
    for key in ("anfragen", "ausgabe"):
        if key in changes:
            changes[key] = number(changes[key])
    limits = {}
    for pair in args.rolle:
        role, _, amount = pair.partition("=")
        require(role not in limits and role in library.MODES and (role == "meta") == (project is None),
                "Rollenlimit als rolle=anzahl angeben.")
        limits[role] = number(amount)
    require(not (limits or changes) or args.bestaetigt, "Zugangsänderung mit --bestaetigt bestätigen.")
    # A mode switch and a delivery to a cloud leader must never overlap.
    gate = jobs.lock(board.home / "leitung.lock") if args.bestaetigt else nullcontext()
    initialize_only = args.bestaetigt and not changes and not limits
    with gate, locked(folder(board, project), project, create=initialize_only) as (path, state):
        rules = state["regeln"]
        if changes or limits:
            previous = fingerprint(state)
            rules.update(changes)
            for role, limit in limits.items():
                if limit is None:
                    rules["rollen"].pop(role, None)
                else:
                    rules["rollen"][role] = limit
            validate(rules, project)
            if previous != fingerprint(state):
                state["stand"] = secrets.token_hex(16)
                ledger.write(path, ledger.text(state))
        role_limits = {role: remaining(state, role) for role in rules["rollen"]}
        return dict(projekt=project, **rules, monat=state["monat"], verbraucht=state["verbraucht"],
                    rest=remaining(state), rollen_rest=role_limits,
                    anbieter_guthaben="entfällt" if rules["modus"] == "lokal" else "unbekannt")


def remaining(state, role=None):
    rules, used = state["regeln"], state["verbraucht"]
    values = []
    if rules["anfragen"] is not None:
        values.append(rules["anfragen"] - sum(used.values()))
    if role in rules["rollen"]:
        values.append(rules["rollen"][role] - used.get(role, 0))
    return max(0, min(values)) if values else None


def fingerprint(state):
    # Keep the original digest for existing approvals when only the field spelling changes.
    rules = named(state["regeln"]).copy()
    rules["kostenstelle"] = rules.pop("budgetname")
    config = json.dumps([state["stand"], rules], sort_keys=True).encode()
    return hashlib.sha256(config).hexdigest()


def plan_for(board, project, plan):
    role = plan["role"]
    require((role == "meta") == (project is None), "Projekt und Rolle widersprechen sich.")
    with locked(folder(board, project), project) as (_, state):
        rules = state["regeln"]
        if rules["modus"] == "lokal":
            require(plan.get("replacement") in (None, "lokal"), "Dieses Projekt ist auf lokale Modelle begrenzt.")
            plan = library.local(plan)
        model = plan["resolved"]
        provider = "openai" if plan["kind"] == "codex" else (model or "").partition("/")[0]
        local = provider in ("local", "lokal", "ollama")
        access = dict(projekt=project, art="lokal" if local else "API", anbieter=provider or "offen",
                      profil=None if local else rules["profil"], budgetname=rules["budgetname"] or project or "Meta",
                      monat=state["monat"], rest=None if local else remaining(state, role),
                      ausgabe=None if local else rules["ausgabe"],
                      anbieter_guthaben="entfällt" if local else "unbekannt")
        if local and plan["model"] != "lokal":
            plan = dict(plan, denkstufe=library.replacement_effort(library.read_config(library.DEFAULT), "lokal", plan))
        return dict(plan, zugang=access, regel=fingerprint(state))


def ticket(board, project, plan):
    require(plan["zugang"]["rest"] != 0, "API-Budget erschöpft. Lokale Übernahme oder Budget prüfen.")
    return dict(area=str(folder(board, project)), project=project, role=plan["role"], rule=plan["regel"],
                profil=plan["zugang"]["profil"], effort=plan["denkstufe"], output=plan["zugang"]["ausgabe"])


def check(ticket, reserve=False):
    time_limit.check(ticket)
    project, role = ticket["project"], ticket["role"]
    with locked(Path(ticket["area"]), project) as (path, state):
        require(role in library.MODES and (role == "meta") == (project is None), "Falsche Budgetrolle.")
        rules = state["regeln"]
        require(fingerprint(state) == ticket["rule"], "Zugangsregeln geändert. Sitzung neu freigeben.")
        if ticket["profil"] is None:
            return {}
        require(rules["modus"] == "rollen" and rules["profil"] == ticket["profil"]
                and rules["ausgabe"] == ticket["output"], "Abweichender API-Zugang.")
        used = state["verbraucht"]
        if reserve:
            require(remaining(state, role) != 0, "API-Budget erschöpft.")
            used[role] = used.get(role, 0) + 1
            ledger.write(path, ledger.text(state))
        portions = [100 * value // limit if limit else 100 for value, limit in (
            (sum(used.values()), rules["anfragen"]), (used.get(role, 0), rules["rollen"].get(role))
        ) if limit is not None]
        return dict(rest=remaining(state, role), prozent=min(100, max(portions, default=0)), monat=state["monat"])


def available(ticket):
    require(check(ticket).get("rest") != 0, "API-Budget erschöpft. Lokale Übernahme oder Budget prüfen.")


def live(session):
    a = session.get("zugang")
    if not a:
        return {}
    return check(dict(area=str(Path(session["runner"]).parent), project=a["projekt"], role=session["role"],
                      rule=session["regel"], profil=a["profil"], output=a["ausgabe"]))


def check_session(session):
    time_limit.check(session)
    if session.get("runner"):
        require(not meter.read(session).get("anbieter_stopp"), "Abrechnung beim Anbieter prüfen. Sitzung gesperrt.")
    require(live(session).get("rest") != 0, "API-Budget erschöpft. Keine weitere Modellnachricht.")


def current(session):
    if session.get("zugang"):
        session = dict(session, zugang=named(session["zugang"]))
    a = live(session)
    return session if not a else dict(session, budget_prozent=a["prozent"],
                                      zugang=session["zugang"] | {"rest": a["rest"], "monat": a["monat"]})


def binding(plan):
    return [plan[k] for k in ("kind", "role", "resolved", "denkstufe", "regel", "digest", "zugang")] + [plan.get("fachrolle")]


def confirm(plan, expected):
    if expected is not None:
        require(binding(plan) == expected, "Freigabe passt nicht mehr zum Modellzugang. Erneut prüfen.")


def visible(board, leader, project):
    if leader.get("project") or leader.get("zugang", {}).get("art") == "lokal" or not project:
        return True
    with locked(folder(board, project), project) as (_, state):
        return state["regeln"]["modus"] != "lokal"


def describe(plan):
    a = named(plan.get("zugang"))
    if not a:
        return ""
    items = [plan["role"], plan["kind"], plan["resolved"] or "Modell fehlt", "Denkstufe " + plan["denkstufe"],
             a["art"], "Budgetname " + a["budgetname"]]
    if plan.get("fachrolle"):
        items.insert(0, plan["fachrolle"])
    if a["art"] == "API":
        rest = "unbegrenzt" if a["rest"] is None else str(a["rest"])
        items += ["Profil " + a["profil"], f"API-Anfragen übrig {rest} ({a['monat']} UTC)",
                  "Anbieterguthaben unbekannt"]
        if a["ausgabe"]:
            items.append(f"max. {a['ausgabe']} Ausgabetokens pro Anfrage")
    return " · ".join(items)
