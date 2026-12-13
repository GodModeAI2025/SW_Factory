"""Sitzungsdaten, optionale Kontingentabfrage und technische Übergaben."""

import hashlib
import json
import os
import re
from datetime import datetime, timezone

import activity
import budget
import control
import herdr_link as link
import jobs as f
import project_journal
import session_runner
import usage
import toolchain
import time_limit
from usage import codex_quota


def shareable(text):
    text = f.line(text)
    f.require(not re.search(r"(?i)(?:\b(?:bearer\s+|sk-|gh[pousr]_|github_pat_|eyJ[\w-]+\.)|"
                            r"(?:token|passwort|password|api[_ -]?key)\s*[:=]|-----BEGIN .*PRIVATE KEY)", text),
              "Mögliche Zugangsdaten. Text ohne Geheimnisse eingeben.")
    return text


def personal(board, t, question, confirm, cli=None):
    project = board.profile(t)["name"]
    with budget.locked(board.workspace(t), project) as (_, state):
        f.require(state["regeln"]["modus"] != "lokal", "Kein externer Austausch im lokalen Modellmodus.")
    if question is None:
        f.require(not confirm and t["status"] == "WARTET" and (t["pending"] or {}).get("persoenlich"),
                  "Offene persönliche Frage fehlt. Mit --frage erst eine Vorschau erstellen.")
        q = t["pending"]
        target = q.get("persoenlich_mit", "claude")
        f.require(not cli or cli == target, "Andere persönliche CLI vereinbart.")
    else:
        target = cli or "claude"
        f.require(t["status"] in ("BEREIT", "AKTIV", "GETESTET"), "Keine persönliche Rückfrage möglich.")
        question = shareable(question)
        if confirm:
            q = board.question(t, question, [], personal=target)["pending"]
        else:
            q = dict(text=question, key=None)
    program = {"claude": "Claude Code", "codex": "Codex"}[target]
    return dict(status="WARTET" if q["key"] else "Vorschau", kennung=q["key"], cli=target,
                vorlage="Bitte beurteile nur diese Frage und nenne die wichtigsten Gründe. "
                        "Keine Datei- oder Kontozugriffe, keine Befehle.\n" + shareable(q["text"]),
                weiter=(f"./hf antwort {q['key']} 'Eigene geprüfte Entscheidung'" if q["key"] else
                        "Text prüfen. --bestaetigt hält den Auftrag an und verwirft eine frühere Testfreigabe."),
                hinweis=f"Keine Übertragung. Nur die geprüfte Vorlage im eigenen {program} verwenden.")


def minutes(started):
    return max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds() // 60))


def stats(s, key, account=None, query=False):
    row = dict(
        id=key,
        rolle=s["role"],
        fachrolle=s.get("fachrolle"),
        cli=s["kind"],
        modell=s.get("resolved"),
        denkstufe=s.get("denkstufe"),
        wechsel=s.get("wechsel"),
        pane=s.get("pane"),
        minuten=minutes(s["started"]),
        abo=account if s["kind"] == "codex" and not s.get("runner") else None,
        zustand="unknown",
        messwerte=usage.read(s, {}) if s.get("runner") else {},
    )
    if detail := activity.read(s):
        row["fortschritt"] = detail
    if "frist" in s:
        row["rest_sekunden"] = max(0, s["frist"] - int(datetime.now(timezone.utc).timestamp()))
    if s.get("zugang"):
        try:
            current = budget.current(s)
            row["zugang"] = current["zugang"]
            row["budget_prozent"] = current.get("budget_prozent", 0)
            row["gesperrt"] = row["zugang"]["rest"] == 0
        except (ValueError, KeyError, TypeError, OSError):
            row.update(gesperrt=True, hinweis="Zugangsregeln geändert oder ungültig.")
    try:
        info = link.inspect(s)
        state = info.get("agent_status")
        if state in ("idle", "working", "blocked", "done"):
            row["zustand"] = state
        if not s.get("runner"):
            row["messwerte"].update(usage.read(s, info, query))
        tokens = info.get("tokens") or {}
        if isinstance(tokens, dict):
            for name in ("input_tokens", "output_tokens", "total_tokens", "context_used", "context_window"):
                value = str(tokens.get(name, ""))
                if value.isascii() and value.isdigit() and len(value) <= 15:
                    row["messwerte"].setdefault(name, int(value))
    except RuntimeError as err:
        row["hinweis"] = str(err)
    if row["messwerte"].get("anbieter_stopp"):
        row.update(gesperrt=True, hinweis="Ausgabenlimit oder Abrechnung beim Anbieter prüfen.")
    return row


def overview(board, project, query, history=False):
    active = [
        (t["id"], t["session"])
        for t in board.all()
        if t["session"] and (not project or t["profile"]["name"] == project)
    ]
    active += [(s["project"] or "Meta", s) for s in control.leaders(board) if not project or s["project"] == project]
    account = codex_quota(board.home) if query and any(s["kind"] == "codex" for key, s in active) else None
    rows = [stats(s, key, account, query) for key, s in active]
    if account and any(s.get("runner") and s["kind"] == "codex" for key, s in active):
        rows.append(dict(id="Separates Codex-Konto", abo=account, hinweis="Keine Zuordnung zur API-Sitzung."))
    if history:
        for t in board.all():
            if project and t["profile"]["name"] != project:
                continue
            for s in t.get("sessions", []):
                duration = datetime.fromisoformat(s["ended"]) - datetime.fromisoformat(s["started"])
                rows.append(
                    dict(
                        id=t["id"],
                        rolle=s["role"],
                        fachrolle=s.get("fachrolle"),
                        cli=s["kind"],
                        modell=s["resolved"],
                        denkstufe=s.get("denkstufe"),
                        wechsel=s.get("wechsel"),
                        zugang_beim_start=budget.named(s.get("zugang")),
                        fortschritt=activity.read(s),
                        minuten=max(0, int(duration.total_seconds() // 60)),
                        zustand="beendet",
                        start=s["started"],
                        ende=s["ended"],
                        messwerte=s.get("messwerte", {}),
                    )
                )
    return rows


def snapshot(board, t, reason):
    s = t.get("session") or (t.get("sessions") or [None])[-1]
    f.require(s and t["clone"], "Für eine Sitzungsübergabe fehlt der gestartete Arbeiter.")
    c = board.checked(t)
    h = dict(
        at=f.now(),
        reason=reason,
        role=s["role"],
        cli=s["kind"],
        modell=s["resolved"],
        head=f.head(c),
        dateien=f.changes(c, t["base"]),
        offen=bool(f.git(c, "status", "--porcelain")),
    )
    if h["offen"]:
        digest = hashlib.sha256(f.git_bytes(c, "diff", "--binary", "--no-ext-diff", "--no-textconv", "HEAD", "--"))
        for raw in f.git_bytes(c, "ls-files", "-z", "--others", "--exclude-standard").split(b"\0")[:-1]:
            path = c / raw.decode()
            digest.update(raw + b"\0")
            if path.is_symlink():
                digest.update(os.fsencode(os.readlink(path)))
            elif path.is_file():
                with path.open("rb") as file:
                    for part in iter(lambda: file.read(1024 * 1024), b""):
                        digest.update(part)
            else:
                raise ValueError("Unbekannte Datei im Arbeitsklon. Bitte prüfen.")
        h["fingerabdruck"] = digest.hexdigest()
    return h


def require_previous(board, t):
    f.require(t.get("handoff") and t.get("sessions") and not t["session"], "Abgeschlossene Sitzung und Übergabe nötig.")
    project_journal.check_handoff(board.main, t)
    h = t["handoff"]
    actual = snapshot(board, t, "Vergleich")
    f.require(
        all(actual.get(k) == h.get(k) for k in ("head", "role", "fingerabdruck", "dateien")),
        "Seit Übergabe geändert. Erst mit handoff den aktuellen Stand sichern.",
    )
    return h["role"]


def handoff(board, t, reason, note=None, request=False):
    if note:
        t.setdefault("notes", []).append(f.line(note, 3800))
    t["handoff"] = snapshot(board, t, reason)
    board.save(t, "Übergabe gesichert")
    if request:
        s = t["session"]
        f.require(s and not s.get("angefordert"), "Keine Sitzung oder Übergabe bereits angefordert.")
        control.guarded(board, t)
        info = link.inspect(s)
        f.require(
            link.ready(info) or info.get("agent_status") == "working",
            "Arbeiter nicht erreichbar. Technischer Stand gesichert.",
        )
        s["angefordert"] = f.now()
        board.save(t, "Übergabe angefordert")
        link.follow(
            s,
            "Bitte halte nach dem aktuellen sicheren Schritt an. Melde HANDOFF mit erledigter Arbeit, "
            "Tests, offenem Risiko und nächstem Schritt im vereinbarten Abschlussformat. Kein weiterer Auftrag.",
            working=True,
        )
    return t


def finish(board, t, note, kind="MANUELL"):
    s = t["session"]
    f.require(s, "Keine reservierte Sitzung.")
    if kind == "WERKZEUG":
        toolchain.parse(shareable(note))
    if kind == "ADR":
        import adr_review

        origin = dict(auftrag=t["id"], rolle=s["role"], sitzung=s["name"])
        item = adr_review.draft(board.profile(t)["name"], json.loads(note), origin)
        t["adr_entwurf"] = adr_review.register(board.main, item)["entwurf"]
        note = "ADR-Entwurf " + t["adr_entwurf"] + " gemeldet. Entscheidung am Leitstand beachten."
    session_runner.retire(s)
    if s.get("runner"):
        s.setdefault("messwerte", {}).update(usage.read(s, {}))
    if note:
        t.setdefault("notes", []).append(s["role"] + " · " + f.line(note, 3800))
    if board.main:
        t["handoff"] = snapshot(board, t, "Abschluss " + kind)
    if detail := activity.read(s):
        s["fortschritt"] = detail
    s["ende"] = kind
    s["ended"] = f.now()
    t.setdefault("sessions", []).append(s)
    t["session"] = None
    if kind == "FRAGE":
        return board.question(t, note, [])
    if kind == "WERKZEUG":
        return toolchain.request(board, t, note)
    return board.save(t, "Sitzungsende " + kind)


def trigger(row, s, cfg):
    if reason := time_limit.warning(s):
        return reason
    if row["messwerte"].get("anbieter_stopp"):
        return "Anbieter meldet ein Ausgabenlimit oder Abrechnungsproblem"
    if row.get("gesperrt"):
        return "Budget erschöpft oder Zugang gesperrt"
    if row.get("budget_prozent", 0) >= cfg["handoff_ab_verbrauch_prozent"]:
        return "API-Anfragenbudget knapp"
    if row["zustand"] in ("unknown", "blocked"):
        return "Sitzung " + row["zustand"]
    if row["abo"] and row["abo"]["verbraucht"] >= cfg["handoff_ab_verbrauch_prozent"]:
        return "Codex-Kontingent knapp"
    values = row["messwerte"]
    if values.get("limit_prozent", 0) >= cfg["handoff_ab_verbrauch_prozent"]:
        return "API-Ratenlimit knapp"
    if (
        values.get("context_window")
        and values.get("context_used", 0) * 100 >= values["context_window"] * cfg["handoff_ab_verbrauch_prozent"]
    ):
        return "Kontext knapp"
    if minutes(s.get("sicherung") or s["started"]) >= cfg["handoff_nach_minuten"]:
        return "Zeit für Zwischenstand"
    return None
