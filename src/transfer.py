"""Lokale Übergabe eines sauberen Git-Arbeitsklons."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path


def _git(repo, *args):
    env = {
        "PATH": os.environ["PATH"],
        "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", *args],
        cwd=repo,
        env=env,
        capture_output=True,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        raise RuntimeError(f"Git konnte den Schritt {args[0]} nicht abschließen.")
    return result.stdout.decode("utf-8", "replace").strip()


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@contextmanager
def _new_target(source, target):
    """Nur der in diesem Aufruf angelegte Ordner wird bei einem Fehler entfernt."""
    try:
        if target.resolve().is_relative_to(source.resolve()):
            raise ValueError("Das Ziel muss außerhalb der Quelle liegen.")
        target.mkdir(mode=0o700)
        try:
            yield
        except BaseException:
            shutil.rmtree(target)
            raise
    except FileExistsError:
        raise ValueError("Das Ziel existiert bereits.") from None
    except OSError as exc:
        raise RuntimeError("Fehler beim Zugriff auf Git oder die Übergabedateien.") from exc


def _is_oid(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", value)


def _check_ticket(ticket):
    if (
        not isinstance(ticket, dict)
        or not isinstance(ticket.get("id"), str)
        or not re.fullmatch(r"HF-[0-9A-F]{8}", ticket["id"])
    ):
        raise ValueError("Ungültige Ticket-ID.")
    if not _is_oid(ticket.get("base")):
        raise ValueError("Die Basis muss eine vollständige Git-ID sein.")


def _ticket_hash(ticket):
    try:
        canonical = json.dumps(ticket, sort_keys=True, allow_nan=False, separators=(",", ":"))
    except TypeError as exc:
        raise ValueError("Das Ticket muss JSON-kompatibel sein.") from exc
    return hashlib.sha256(canonical.encode()).hexdigest()


def _check_commits(repo, base, head):
    if (
        len(base) != len(head)
        or _git(repo, "cat-file", "-t", base) != "commit"
        or _git(repo, "cat-file", "-t", head) != "commit"
    ):
        raise ValueError("Basis und Ziel müssen Git-Commits sein.")
    _git(repo, "merge-base", "--is-ancestor", base, head)


def _clean(repo):
    if not (repo / ".git").is_dir() or _git(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Ein eigenständiger Arbeitsklon mit vollständiger Historie ist erforderlich.")
    if _git(repo, "status", "--porcelain", "-z", "--untracked-files=all", "--ignore-submodules=none"):
        raise ValueError("Der Klon enthält lokale Änderungen. Vorher sichern und committen.")
    # skip-worktree und assume-unchanged können Änderungen vor git status verbergen.
    indexed = _git(repo, "ls-files", "-v", "-z")
    if any(row and (row[0].islower() or row[0] == "S") for row in indexed.split("\0")):
        raise ValueError("Der Klon enthält vom Status ausgenommene Dateien.")


def export_ticket(clone: Path, destination: Path, ticket: dict) -> None:
    """Sichert die gesamte HEAD-Historie und die vom Aufrufer bereinigten Ticketdaten."""
    with _new_target(clone, destination):
        _check_ticket(ticket)
        _clean(clone)
        head = _git(clone, "rev-parse", "HEAD")
        _check_commits(clone, ticket["base"], head)
        bundle = destination.resolve() / "history.bundle"
        _git(clone, "bundle", "create", str(bundle), "HEAD")
        if (
            _git(clone, "bundle", "list-heads", str(bundle)) != f"{head} HEAD"
            or _git(clone, "rev-parse", "HEAD") != head
        ):
            raise RuntimeError("HEAD hat sich während des Exports geändert.")
        _clean(clone)
        data = {"ticket": ticket, "head": head, "sha256": _sha256(bundle), "ticket_sha256": _ticket_hash(ticket)}
        with (destination / "ticket.json").open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)


def import_ticket(source: Path, clone: Path) -> dict:
    """Prüft eine eigene Übergabe und stellt einen neuen Arbeitsklon ohne Remote her."""
    with _new_target(source, clone):
        bundle = source.resolve() / "history.bundle"
        meta = source / "ticket.json"
        if any(f.is_symlink() or not f.is_file() for f in (bundle, meta)):
            raise ValueError("Die Übergabe braucht zwei reguläre Dateien.")
        data = json.loads(meta.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not _is_oid(data.get("head")):
            raise ValueError("Git-Ziel fehlt oder ist ungültig.")
        head = data["head"]
        ticket = data.get("ticket")
        _check_ticket(ticket)
        if data.get("ticket_sha256") != _ticket_hash(ticket) or data.get("sha256") != _sha256(bundle):
            raise ValueError("Die Prüfsumme des Tickets oder des Git-Bundles stimmt nicht.")
        fmt = "sha256" if len(head) == 64 else "sha1"
        _git(clone, "init", "--template=", "--object-format=" + fmt, "-b", "ticket/" + ticket["id"])
        # Die leere Objektdatenbank lässt keine externen Voraussetzungen zu.
        _git(clone, "bundle", "verify", str(bundle))
        if _git(clone, "bundle", "unbundle", str(bundle)) != f"{head} HEAD":
            raise ValueError("Der übergebene Commit stimmt nicht mit dem Git-Bundle überein.")
        _check_commits(clone, ticket["base"], head)
        _git(clone, "fsck", "--full", "--no-dangling", head)
        _git(clone, "read-tree", "--reset", "-u", head)
        _git(clone, "update-ref", "HEAD", head)
        _clean(clone)
        return ticket
