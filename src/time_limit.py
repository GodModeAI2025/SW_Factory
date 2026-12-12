"""Freiwillige Zeitgrenze für alle verwalteten Arbeitersitzungen eines Auftrags."""

import time
from datetime import datetime
from pathlib import Path

import ledger
from jobs import require


def epoch(value):
    return int(datetime.fromisoformat(value).timestamp())


def seconds(s):
    end = epoch(s["ended"]) if s.get("ended") else int(time.time())
    return max(0, min(end, s.get("frist", end)) - epoch(s["started"]))


def used(t):
    elapsed = t.get("vorlauf", 0) + sum(map(seconds, t.get("sessions", [])))
    return elapsed + (seconds(t["session"]) if t["session"] else 0)


def status(t):
    minutes = t.get("zeitlimit")
    total = used(t)
    return dict(id=t["id"], minutenlimit=minutes, verbraucht_sekunden=total,
                rest_sekunden=max(0, 60 * minutes - total) if minutes else None)


def configure(board, t, minutes, confirmed):
    if minutes is None:
        require(not confirmed, "Minutenlimit angeben.")
        return status(t)
    require(confirmed and 0 <= minutes <= 43200, "0 bis 43200 Minuten mit --bestaetigt festlegen. 0 hebt das Limit auf.")
    require(not t["session"] and t["status"] not in ("ABGENOMMEN", "ARCHIVIERT"),
            "Zeitlimit nur zwischen Sitzungen eines offenen Auftrags ändern.")
    if minutes:
        t["zeitlimit"] = minutes
    else:
        t.pop("zeitlimit", None)
    board.save(t, "Zeitlimit in Minuten · " + str(minutes) if minutes else "Zeitlimit aufgehoben")
    return status(t)


def start(t, ticket, s):
    if not t.get("zeitlimit"):
        return
    rest = status(dict(t, session=None))["rest_sekunden"]
    require(rest > 0, "Zeitlimit erreicht. Vor neuer Modellarbeit zeitlimit prüfen.")
    ticket["frist"] = s["frist"] = epoch(s["started"]) + rest


def check(values):
    if "frist" in values:
        require(type(values["frist"]) is int and values["frist"] > time.time(), "Zeitlimit erreicht.")


def warning(s):
    if "frist" not in s:
        return None
    rest = s["frist"] - time.time()
    if rest <= 0:
        return "Zeitlimit erreicht"
    if rest <= min(120, max(30, (s["frist"] - epoch(s["started"])) // 4)):
        return "Zeitlimit naht"


def ended(s):
    if "frist" not in s:
        return False
    directory = Path(s["runner"])
    path = ledger.safe(directory, "zeitlimit")
    return (directory == directory.resolve() and path.is_file() and path.stat().st_nlink == 1
            and path.stat().st_size == 11 and path.read_bytes() == b"Zeitlimit.\n")


def transfer(t, data):
    if spent := used(t):
        data["vorlauf"] = spent
    if t.get("zeitlimit"):
        data["zeitlimit"] = t["zeitlimit"]


def restore(t, data):
    for key, low, high in (("vorlauf", 0, 10**11), ("zeitlimit", 1, 43200)):
        if key in data:
            require(type(data[key]) is int and low <= data[key] <= high, "Ungültige Zeitangabe im Auftrag.")
            t[key] = data[key]
