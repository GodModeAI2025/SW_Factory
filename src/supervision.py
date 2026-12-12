"""Sitzungsdaten, optionale Kontingentabfrage und technische Übergaben."""

import hashlib
import os
from datetime import datetime, timezone

import control
import herdr_link as link
import jobs as f
import project_journal
import session_runner
import usage
from usage import codex_quota


def minutes(started):
    return max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds() // 60))


def stats(s, key, account=None, query=False):
    row = dict(
        id=key,
        rolle=s["role"],
        cli=s["kind"],
        modell=s.get("resolved"),
        pane=s.get("pane"),
        minuten=minutes(s["started"]),
        abo=account if s["kind"] == "codex" and not s.get("runner") else None,
        zustand="unknown",
        messwerte=usage.read(s, {}) if s.get("runner") else {},
    )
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
                        cli=s["kind"],
                        modell=s["resolved"],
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
    session_runner.retire(s)
    if s.get("runner"):
        s.setdefault("messwerte", {}).update(usage.read(s, {}))
    if note:
        t.setdefault("notes", []).append(s["role"] + " · " + f.line(note, 3800))
    if board.main:
        t["handoff"] = snapshot(board, t, "Abschluss " + kind)
    s["ended"] = f.now()
    t.setdefault("sessions", []).append(s)
    t["session"] = None
    if kind == "FRAGE":
        return board.question(t, note, [])
    return board.save(t, "Sitzungsende " + kind)


def trigger(row, s, cfg):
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
