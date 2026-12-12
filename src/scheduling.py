"""Persistente Reservierungen ohne Modellstart und geprüfte Freigabe unterbrochener Aufträge."""

import time
from pathlib import Path

import herdr_link
import jobs
import ledger
import project_journal
import supervision
import workflow
from jobs import require


def enqueue(board, t, remove=False):
    if remove:
        require(t.pop("warteschlange", None), "Keine ausstehende Reservierung.")
        return board.save(t, "Aus der Warteschlange genommen")
    require(t["status"] == "BEREIT" and not t["pending"] and not t["session"], "Nur bereite Aufträge einreihen.")
    require(not t.get("warteschlange"), "Auftrag ist bereits eingereiht.")
    require(jobs.head(t["repo"]) == t["base"], "Projektbasis geändert.")
    t["warteschlange"] = dict(zeit=jobs.now(), rang=time.time_ns())
    return board.save(t, "Reservierung freigegeben")


def queue(board, execute=False, items=None):
    if items is None:
        items = board.all()
    ordered = sorted((t["warteschlange"]["rang"], t["id"], t["profile"]["name"], t["warteschlange"]["zeit"])
                     for t in items if t.get("warteschlange"))
    rows = []
    for rank, key, name, stamp in ordered:
        row = dict(id=key, projekt=name, seit=stamp)
        try:
            with jobs.lock(board.home / (key + ".lock")):
                t = board.get(key)
                request = t.get("warteschlange")
                if not request or request["rang"] != rank or t["status"] != "BEREIT":
                    continue
                require(t["profile"]["name"] == name, "Projektzuordnung prüfen.")
                require(not t["pending"] and not t["session"], "Auftrag ist belegt.")
                if execute:
                    board.start(t)
                    row["reservierung"] = "Arbeitsplatz reserviert. Modellstart separat freigeben."
                else:
                    workflow.ready(t, board)
                    with jobs.lock(board.home / "slots.lock"):
                        board.admit(t)
                    row["reservierung"] = "Start möglich"
        except OSError:
            row["reservierung"] = "Wartet · Lokalen Zugriff und verfügbare Dateien prüfen."
        except (RuntimeError, ValueError) as exc:
            row["reservierung"] = "Wartet · " + str(exc)
        rows.append(row)
    return rows


def inspect(board, t):
    s = t.get("session")
    row = dict(id=t["id"], projekt=t["profile"]["name"])
    if not s:
        if t.get("warteschlange"):
            return dict(row, zustand="eingereiht", naechster_schritt="./hf warteschlange")
        if t["status"] in ("AKTIV", "GETESTET"):
            return dict(row, zustand="reserviert", naechster_schritt="./hf brief " + t["id"])
        return None
    row.update(pane=s.get("pane"), rolle=s["role"])
    try:
        folder = Path(s["runner"])
        require(folder == folder.resolve() and folder.is_dir() and folder.parent == board.workspace(t)
                and folder.name == "session-" + s["name"], "Sitzungsort prüfen.")
        done = ledger.safe(folder, "beendet")
        started = ledger.safe(folder, "gestartet")
        if done.is_file() and done.stat().st_nlink == 1 and done.read_bytes() == b"Beendet\n":
            status = "unterbrochen"
        elif not started.exists() and not s.get("submitted"):
            status = "Start blieb offen"
        else:
            info = herdr_link.inspect(s)
            return dict(row, zustand="verbunden", herdr=info.get("agent_status", "unknown"))
        return dict(row, zustand=status, naechster_schritt=f"./hf wiederanlauf {t['id']} --bestaetigt")
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        return dict(row, zustand="unklar", naechster_schritt="Pane und Prozessende prüfen. Reservierung bleibt bestehen.")


def recovery(board, key, confirmed):
    require(key or not confirmed, "Einen einzelnen Auftrag zur Wiederherstellung angeben.")
    if not key:
        return [row for t in board.all() if (row := inspect(board, t))]
    board.path(key)
    with jobs.lock(board.home / (key + ".lock")):
        t = board.get(key)
        row = inspect(board, t)
        require(row, "Keine unterbrochene Arbeit.")
        if not confirmed:
            return row
        require(row["zustand"] in ("unterbrochen", "Start blieb offen"),
                "Prozessende nicht eindeutig. Kein neuer Schreiber.")
        project_journal.check(board.main, board.profile(t))
        board.checked(t)
        supervision.finish(board, t, "Unterbrechung geprüft. Änderungen vor Fortsetzung kontrollieren.", "ABBRUCH")
        return dict(id=key, zustand="Übergabe gesichert", naechster_schritt="./hf brief " + key)
