"""Gemeinsame Grenzen, Identitäten und Git-Prüfungen."""

import fcntl
import re
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ledger import git, git_bytes

SLOTS = 2
ID = r"HF-[0-9A-F]{8}"
SHA = r"[0-9a-f]{40}(?:[0-9a-f]{24})?"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def line(value, size=4000):
    require(
        isinstance(value, str) and value.isprintable() and 0 < len(value.strip()) <= size,
        f"Erwartet wird eine Textzeile mit 1 bis {size} Zeichen.",
    )
    return value.strip()


def scope(files):
    require(isinstance(files, list) and files, "Mindestens eine Datei angeben.")
    for name in files:
        require(
            line(name) == name
            and not Path(name).is_absolute()
            and "*" not in name
            and "?" not in name
            and all(part.casefold() not in ("", ".", "..", ".git") for part in name.split("/")),
            "Nur konkrete relative Dateipfade zulässig.",
        )
    return sorted(set(files))


def head(repo):
    return git(repo, "rev-parse", "--verify", "HEAD^{commit}")


def clean(repo):
    records = git_bytes(repo, "ls-files", "-v", "-z").split(b"\0")
    require(
        not any(x and (x[:1].islower() or x[:1] == b"S") for x in records),
        "Git-Index blendet Dateien aus. Vor der Prüfung den vollständigen Stand herstellen.",
    )
    require(
        not git(repo, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"),
        "Offene Änderungen im Arbeitsklon. Bitte vor der Prüfung lokal committen.",
    )


def root(repo):
    repo = Path(repo).expanduser().resolve(strict=True)
    require(
        (repo / ".git").exists() and Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo,
        "Ein Git-Projektordner mit eigenem HEAD ist erforderlich.",
    )
    return repo


def checkout(source, dest, revision, job_id):
    require(not dest.exists() and not dest.is_symlink(), "Klonziel existiert bereits.")
    git(
        source,
        "clone",
        "--template=",
        "--no-hardlinks",
        "--single-branch",
        "--no-tags",
        "--no-checkout",
        "--",
        str(source),
        str(dest),
    )
    git(dest, "checkout", "-q", "-B", "ticket/" + job_id, revision)
    git(dest, "remote", "remove", "origin")
    require(head(dest) == revision and not git(dest, "remote"), "Unerwarteter Klonstand.")


def verify(board, t, expected=None):
    c = board.checked(t)
    clean(c)
    rev = head(c)
    require(expected is None or rev == expected, "Der Commit hat sich geändert. Neu prüfen.")
    git(c, "merge-base", "--is-ancestor", t["base"], rev)
    changed = (
        git_bytes(c, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", t["base"], rev, "--")
        .decode()
        .split("\0")[:-1]
    )
    require(changed, "Keine Änderung gegenüber dem Ausgangsstand.")
    require(set(changed) <= set(t["scope"]), "Änderung außerhalb der vereinbarten Dateien.")
    if board.main:
        import decisions
        import project_profiles

        decisions.check_size(c, rev, changed)
        project_profiles.verify_commits(c, t.get("imported_head", t["base"]), rev, t["profile"])
    return rev


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fresh(job, repo, base, title, goal, files):
    require(re.fullmatch(ID, job) and re.fullmatch(SHA, base), "Unzulässige ID oder Basis.")
    return dict(
        id=job,
        repo=str(repo),
        base=base,
        title=line(title),
        goal=line(goal),
        scope=scope(files),
        history=[],
        status="BEREIT",
        pending=None,
        clone=None,
        tested=None,
        review=None,
        session=None,
        events=[],
    )


def folded(name):
    return unicodedata.normalize("NFC", name).casefold()


def resource_names(items):
    require(
        isinstance(items, list) and all(isinstance(s, str) and re.fullmatch(r"[\w.:+-]{1,80}", s) for s in items),
        "Ungültige Ressource.",
    )
    return sorted(set(map(folded, items)))


def same_source(a, b):
    if a["repo"] == b["repo"]:
        return True
    left, right = a.get("profile") or {}, b.get("profile") or {}
    if left.get("github") and right.get("github"):
        return folded(left["github"]) == folded(right["github"])

    def remote(profile):
        name = profile.get("origin") or ""
        return (
            re.sub(r"^(?:(?:https?|ssh|git)://)?(?:git@)?([^:/]+)[:/]", r"\1/", name).rstrip("/").removesuffix(".git")
        )

    return bool(left.get("origin") and remote(left) == remote(right))


def conflict(a, b):
    shared = set(a.get("resources", [])).intersection(b.get("resources", []))
    if shared:
        return "Ressource " + min(shared)
    if same_source(a, b):
        for x in map(folded, a["scope"]):
            for y in map(folded, b["scope"]):
                if x == y or x.startswith(y + "/") or y.startswith(x + "/"):
                    return "Dateikonflikt " + x
    return None


def changes(clone, base):
    files = git_bytes(clone, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base, "--")
    files += git_bytes(clone, "ls-files", "-z", "--others", "--exclude-standard")
    return sorted(set(files.decode().split("\0")[:-1]))


@contextmanager
def lock(path):
    with path.open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Dieser Vorgang läuft bereits. Bitte erneut versuchen.") from None
        yield


class TestFailed(RuntimeError):
    pass


def printable(value):
    return "".join(c if c.isprintable() or c == "\n" else "?" for c in value)


def waiting(t, key):
    require(t["status"] == "WARTET" and t["pending"]["key"] == key, "Keine passende offene Frage.")
    return t["pending"]


def question_text(q):
    return q["text"] + "".join(f"\n{n}. {v}" for n, v in enumerate(q["options"], 1))
