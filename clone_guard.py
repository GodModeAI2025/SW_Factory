"""Prüft die Projektbindung vor Arbeit, Prüfung und Übergabe. Schreibt keine Dateien."""

import re
from pathlib import Path


def check(home: Path, t: dict) -> Path:
    """Liefert den geprüften Klon. Offene Arbeit ist beim Wiederaufnehmen zulässig."""
    from jobs import git, head, require, root

    key = t.get("id")
    require(isinstance(key, str) and re.fullmatch(r"HF-[0-9A-F]{8}", key), "Ungültige Auftragskennung.")
    try:
        clone = home.resolve(strict=True) / key
        require(
            t.get("clone") == str(clone) and clone.is_dir() and not clone.is_symlink(),
            "Der Arbeitsklon fehlt oder gehört nicht zu dieser Kartei.",
        )
        source = root(t["repo"])
        require(
            source == Path(t["repo"]) and not clone.is_relative_to(source) and not source.is_relative_to(clone),
            "Quellprojekt und Arbeitsklon müssen getrennt sein.",
        )
        require(head(source) == t["base"], "Die Projektbasis hat sich geändert. Neu planen und testen.")

        meta = clone / ".git"
        require(
            meta.is_dir()
            and not any((meta / f).is_symlink() for f in (".", "config", "HEAD", "objects", "refs", "index"))
            and not (meta / "commondir").exists()
            and not (meta / "objects" / "info" / "alternates").exists(),
            "Der Auftrag braucht ein eigenständiges Git-Repository.",
        )
        require(
            root(clone) == clone and not git(clone, "remote"),
            "Der Arbeitsklon muss am vereinbarten Ort liegen und ohne Remote bleiben.",
        )
        require(
            git(clone, "branch", "--show-current") == "ticket/" + key,
            "Der aktive Git-Zweig ist nicht der Auftragszweig ticket/" + key + ".",
        )
        git(clone, "merge-base", "--is-ancestor", t["base"], "HEAD")
        return clone
    except (OSError, KeyError, TypeError) as exc:
        raise ValueError("Projekt oder Arbeitsklon ist nicht vollständig erreichbar.") from exc
