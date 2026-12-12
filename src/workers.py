"""Arbeitsbrief, dokumentierter Modellwechsel und Auslieferung an eine einzelne Lane."""

import json
import secrets

import budget
import control
import decisions
import herdr_link
import jobs as f
import ledger
import session_runner
import skill_library as library
import supervision


def brief(t, role=None, extra=(), plan=None):
    plan = plan or library.select(t["scope"], t["status"], role, extra)
    details = dict(
        auftrag=t["title"],
        ziel=t["goal"],
        dateien=t["scope"],
        basis=t["base"],
        ressourcen=t.get("resources", []),
        entscheidungen=[],
        notizen=[],
    )
    if t.get("tested"):
        details["kopf"] = t["tested"]["head"]
    if t.get("nacharbeit"):
        details["nacharbeit"] = t["nacharbeit"]
    if t.get("handoff"):
        details["uebergabe"] = t["handoff"]
    rules = decisions.rules(library.DEFAULT.parent) if t.get("profile") else ""
    prompt = f"Herdr Factory · {plan['role']} · {t['id']}\n" + plan["instructions"] + "\n" + rules
    available = 12000
    for target, items in [
        ("notizen", (t.get("notes") or [])[-1:]),
        ("entscheidungen", [
            dict(frage="Persönliche Entscheidung" if q.get("persoenlich") else f.question_text(q), antwort=q["answer"])
            for q in t["history"]
        ]),
        ("notizen", (t.get("notes") or [])[:-1]),
    ]:
        for value in reversed(items):
            cost = len(json.dumps(value, ensure_ascii=False).encode())
            if cost > available:
                details["verlauf"] = (
                    "Ältere Einträge ausgelassen. Bei Bedarf über die Leitung mit hf zeige " + t["id"] + " klären."
                )
                break
            details[target].insert(0, value)
            available -= cost
    prompt += control.data_prompt(details)
    f.require(len(prompt.encode()) < 56000, "Brief zu lang. Ziel, Dateien oder Skills prüfen.")
    return {k: v for k, v in plan.items() if k not in ("snapshot", "instructions")} | {"prompt": prompt}


def plan_for(board, t, role=None, extra=(), replacement=None):
    if replacement:
        previous = supervision.require_previous(board, t)
        f.require(not role or role == previous, "Eine Übernahme behält die Rolle.")
        role = previous
    plan = library.select(t["scope"], t["status"], role, extra)
    if replacement:
        plan = library.takeover(plan, replacement)
    return budget.plan_for(board, t["profile"]["name"], plan)


def launch(board, t, role, extra, replacement=None, *, reason=None, approval=None, expected=None):
    f.require(board.main and not t["session"], "Nur freie Aufträge über hf im Hauptordner starten.")
    f.require(t["status"] in ("AKTIV", "GETESTET"), "Start oder erfolgreicher Test erforderlich.")
    plan = plan_for(board, t, role, extra, replacement)
    budget.confirm(plan, expected)
    if reason is not None:
        reason = f.line(supervision.shareable(reason), 240)
    ticket = budget.ticket(board, t["profile"]["name"], plan)
    ledger.check_rules(board.main, plan)
    task = brief(t, plan=plan)
    opencode = plan["kind"] == "opencode"
    developer = plan["role"] == "entwickler"
    f.require(
        not opencode or plan["resolved"], "OpenCode-Modell fehlt. Zuerst ./hf einrichten oder ./hf modelle verwenden."
    )
    control.environment()
    control.guarded(board, t)
    session_runner.preflight(plan["kind"], plan["resolved"], ticket)
    clone = board.checked(t)
    if not developer:
        f.clean(clone)
    if plan["role"] in ("tester", "reviewer"):
        f.verify(board, t, (t["tested"] or {}).get("head"))
    rev = f.head(clone)
    name = t["id"].lower() + "-" + plan["role"] + "-" + secrets.token_hex(3)
    session = board.workspace(t) / ("session-" + name)
    session.mkdir(mode=0o700)
    cwd = clone
    if not developer:
        cwd = session / "arbeit" / t["profile"]["name"]
        cwd.parent.mkdir(mode=0o700)
        f.checkout(clone, cwd, rev, t["id"])
    config = session / "opencode" if opencode else session / "home" if developer else cwd
    if config != cwd:
        config.mkdir()
    library.stage(plan, config)
    channel = secrets.token_hex(8)
    prompt = task.pop("prompt")
    if developer and not opencode:
        prompt += "\nDie ausgewählten Skills liegen im privaten HOME unter .agents/skills."
    prompt += (
        "\nArbeitsende ohne laufende Hintergrundarbeit als einzelne, unformatierte Zeile melden. "
        "Format HF_OUT KANAL ART TEXT HF_ENDE. Ersetze KANAL durch "
        + channel
        + " und ART durch FRAGE, HANDOFF oder FERTIG. TEXT enthält bis 1800 Zeichen mit Stand, Test, "
        "offener Entscheidung oder nächstem Schritt. Keine Geheimnisse. Danach nicht weiterarbeiten."
    )

    def ready():
        control.guarded(board, t)
        f.require(f.head(board.checked(t)) == rev, "Commit beim Sitzungsstart geändert.")

    with f.lock(board.home / "slots.lock"):
        board.admit(t)
        f.require(f.head(board.checked(t)) == rev, "Commit beim Sitzungsstart geändert.")
        previous = (t.get("sessions") or [None])[-1]
        if previous and (replacement or any(previous.get(k) != plan[k] for k in ("resolved", "kind", "denkstufe"))):
            default = "Übernahme über " + replacement if replacement else "Neue Rollenfreigabe"
            task["wechsel"] = dict(von=previous["resolved"], cli=previous["kind"],
                                   grund=reason or previous.get("warnung") or default, freigabe=approval or "direkt")
        t["session"] = dict(
            task,
            name=name,
            pane=None,
            submitted=False,
            path=str(config),
            runner=str(session),
            home=str(session / "home"),
            cwd=str(cwd),
            head=rev,
            started=f.now(),
            channel=channel,
        )
        t["handoff"] = supervision.snapshot(board, t, "Sitzungsstart")
        board.save(t, "Start reserviert")

    def record(pane, terminal):
        t["session"].update(pane=pane, terminal=terminal)
        board.save(t, "Herdr-Fenster angelegt")

    herdr_link.launch(
        cwd,
        name,
        plan["kind"],
        prompt,
        plan["resolved"],
        on_target=record,
        before_prompt=ready,
        agent=plan["mode"] if opencode else None,
        skill_dir=config if opencode else None,
        identity=t["profile"] if opencode or developer else None,
        developer=developer,
        session_dir=session,
        channel=channel,
        ticket=ticket,
        role=plan["role"],
    )
    t["session"]["submitted"] = True
    return board.save(t, "Auftrag übermittelt")
