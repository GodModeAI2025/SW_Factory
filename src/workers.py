"""Arbeitsbrief, dokumentierter Modellwechsel und Auslieferung an eine einzelne Lane."""

import hashlib
import json
import secrets
from pathlib import Path

import budget
import adr_review
import capacity
import control
import decision_log
import decisions
import herdr_link
import jobs as f
import ledger
import runtime_files
import session_runner
import skill_library as library
import supervision
import teams
import toolchain
import time_limit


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
    if t.get("adr_entwurf"):
        details["adr_rueckmeldung"] = adr_review.feedback(library.DEFAULT.parent, t)
    if t.get("klaerung"):
        details["anforderungen"] = t["klaerung"]
    if plan.get("fachrolle"):
        details["fachrolle"] = plan["fachrolle"]
    if tools := t.get("vorgaben", {}).get("umgebung"):
        details["laufzeiten"] = tools
    if t.get("werkzeuge"):
        details["werkzeuge"] = t["werkzeuge"]
    if t.get("nacharbeit"):
        details["nacharbeit"] = t["nacharbeit"]
    if t.get("handoff"):
        details["uebergabe"] = t["handoff"]
    rules = decisions.rules(library.DEFAULT.parent, t["profile"]["name"]) if t.get("profile") else ""
    prompt = f"Herdr Factory · {plan['role']} · {t['id']}\n" + plan["instructions"] + "\n" + rules
    available = 12000
    for target, items in [
        ("notizen", (t.get("notes") or [])[-1:]),
        ("entscheidungen", [
            dict(frage="Persönliche Entscheidung" if q.get("persoenlich") else f.question_text(q), antwort=q["answer"])
            for q in t["history"] if q.get("thema") not in t.get("klaerung", {})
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
    public = {k: v for k, v in plan.items() if k not in ("snapshot", "instructions")}
    return dict(public, prompt=prompt, adr_stand=decision_log.digest(rules))


def plan_for(board, t, role=None, extra=(), replacement=None):
    adr_review.feedback(board.main, t)
    if replacement:
        previous = supervision.require_previous(board, t)
        previous = t["sessions"][-1].get("fachrolle") or previous
        f.require(not role or role == previous, "Eine Übernahme behält die Rolle.")
        role = previous
    plan = teams.select(t, role, extra)
    if plan["role"] == "entwickler":
        teams.check(t, ("architekt",))
    if replacement:
        plan = library.takeover(plan, replacement)
    return budget.plan_for(board, t["profile"]["name"], plan)


def launch(board, t, role, extra, replacement=None, *, reason=None, approval=None, expected=None):
    f.require(board.main and not t["session"], "Nur freie Aufträge über hf im Hauptordner starten.")
    f.require(t["status"] in ("AKTIV", "GETESTET"), "Start oder erfolgreicher Test erforderlich.")
    plan = plan_for(board, t, role, extra, replacement)
    budget.confirm(plan, expected)
    if t.get("zeitlimit"):
        f.require(time_limit.status(t)["rest_sekunden"], "Zeitlimit erreicht. Vor neuer Modellarbeit zeitlimit prüfen.")
    toolchain.check(t, board)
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
    runtime_files.stage_for(board, t, session)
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
        "\nBei einem neuen Arbeitsschritt kannst du in der laufenden Antwort eine Zeile melden. "
        "Format HF_SCHRITT " + channel + " 2/5 TEST HF_ENDE. Verwende die echten Schrittzahlen und "
        "PLAN, LESEN, CODE, TEST, REVIEW oder DOKU. Keine zusätzliche Modellrunde dafür."
        "\nArbeitsende ohne laufende Hintergrundarbeit als einzelne, unformatierte Zeile melden. "
        "Format HF_OUT KANAL ART TEXT HF_ENDE. Ersetze KANAL durch "
        + channel
        + " und ART durch FRAGE, HANDOFF, WERKZEUG, ADR oder FERTIG. "
        "Bei einer nötigen neuen Architekturregel halte an. Melde ADR mit einem JSON-Array aus sieben Texten "
        "[Titel,Anlass,Entscheidung,Alternativen,Folgen,Prüfregel,vorhandene Lösungen oder Begründung]. "
        "Der Vorschlag geht zur QS an die Meta. Nicht vor der Freigabe umsetzen. "
        "Bei WERKZEUG nenne im TEXT einen Namen aus python, java, node, dotnet, eine Versionsnummer und "
        "einen kurzen Grund, etwa java 21 Build benötigt dieses JDK. Nichts installieren. "
        "Sonst enthält TEXT bis 1800 Zeichen mit Stand, Test, "
        "offener Entscheidung oder nächstem Schritt. Keine Geheimnisse. Danach nicht weiterarbeiten."
    )

    def ready():
        control.guarded(board, t)
        decisions.worker(board, t, task)
        f.require(f.head(board.checked(t)) == rev, "Commit beim Sitzungsstart geändert.")

    with f.lock(board.home / "slots.lock"):
        board.admit(t)
        decisions.worker(board, t, task)
        f.require(f.head(board.checked(t)) == rev, "Commit beim Sitzungsstart geändert.")
        previous = (t.get("sessions") or [None])[-1]
        if previous and (replacement or any(previous.get(k) != plan[k] for k in ("resolved", "kind", "denkstufe"))):
            default = "Übernahme über " + replacement if replacement else "Neue Rollenfreigabe"
            task["wechsel"] = dict(von=previous["resolved"], cli=previous["kind"],
                                   grund=reason or previous.get("warnung") or default, freigabe=approval or "direkt")
        t["session"] = dict(
            task,
            regelstand=f.head(board.main),
            durchgang=len(t.get("pruefungen", [])),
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
        time_limit.start(t, ticket, t["session"])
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


def resume(board, t, text, expected=None):
    """Im ursprünglichen Terminal weiterarbeiten. Keine Übernahme eines fremden CLI-Verlaufs."""
    s = t["session"]
    f.require(s and s.get("submitted") and t["status"] in ("AKTIV", "GETESTET"),
              "Keine bestätigte aktive Sitzung. Mit wiederanlauf prüfen.")
    f.require(not s.get("angefordert") and not s.get("warnung"), "Übergabe bereits nötig. Erst den Stand sichern.")
    folder = board.workspace(t) / ("session-" + s["name"])
    f.require(Path(s["runner"]) == folder and folder.resolve() == folder, "Sitzungsort prüfen.")
    f.require(s.get("regelstand") == f.head(board.main), "Regelstand geändert. Neue Sitzung freigeben.")
    decisions.worker(board, t, s)
    plan = teams.select(t, s.get("fachrolle") or s["role"], s["skills"])
    ledger.check_rules(board.main, plan)
    if s.get("replacement"):
        plan = library.takeover(plan, s["replacement"])
    plan = budget.plan_for(board, t["profile"]["name"], plan)
    current = budget.current(s)
    budget.confirm(current, expected)
    budget.confirm(plan, budget.binding(current))
    budget.check_session(s)
    control.guarded(board, t)
    toolchain.check(t, board)
    f.require(f.head(board.checked(t)) == s["head"], "Commit geändert. Neue Sitzung freigeben.")
    if s["role"] != "entwickler":
        f.clean(board.checked(t))
    f.require(herdr_link.ready(herdr_link.inspect(s)), "Sitzung ist noch nicht bereit.")
    f.require(not herdr_link.report(s), "Abschluss liegt vor. Erst mit leitstand --einmal verarbeiten.")
    status = supervision.stats(s, t["id"])
    f.require(not supervision.trigger(status, s, capacity.settings(board.main)), "Übergabe vor Fortsetzung prüfen.")
    value = f.line(supervision.shareable(text), 1200)
    key = hashlib.sha256(value.encode()).hexdigest()
    previous = s.get("fortsetzung", {})
    f.require(not previous or previous.get("empfangen"), "Empfang unklar. Keine erneute Übermittlung.")
    f.require(previous.get("kennung") != key, "Diese Nachricht wurde bereits übermittelt.")
    s["fortsetzung"] = dict(kennung=key, zeit=f.now(), nummer=previous.get("nummer", 0) + 1)
    board.save(t, "Fortsetzung angefordert")
    herdr_link.follow(s, "Bleibe beim bisherigen Auftrag, Dateiumfang und Abschlussformat."
                      + control.data_prompt(dict(auftrag=t["id"], hinweis=value)))
    s["fortsetzung"]["empfangen"] = True
    return board.save(t, "Fortsetzung im selben Terminal bestätigt")
