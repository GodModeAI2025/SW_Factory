"""Projektgebundene Identitäten. Bestehende Quellen werden nur gelesen."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import jobs as f


def _paths(root, name):
    f.require(
        f.line(name) == name
        and "/" not in name
        and "\\" not in name
        and name.casefold()
        not in {
            ".",
            "..",
            ".git",
            "hf",
            "00-skills",
            "01-adrs",
            ".herdr-factory",
            "tests",
            "agents.md",
            "betrieb.json",
            ".gitignore",
            ".hf-root",
        },
        "Erwartet wird ein direkter Projektordner im Hauptordner.",
    )
    home = root.resolve(strict=True)
    repo = home / name
    meta = home / ".herdr-factory"
    file = meta / "projekte" / (name + ".json")
    f.require(
        not any(p.is_symlink() for p in (repo, meta, file.parent, file)),
        "Projekt und Profil dürfen nicht verlinkt sein.",
    )
    return repo, file


def _identity(author, email):
    f.require(
        f.line(author) == author
        and not re.search(r"[<>]", author)
        and re.fullmatch(r"[^\s<>@]+@[^\s<>@]+", f.line(email))
        and email.strip() == email,
        "Git-Autor und E-Mail-Adresse prüfen.",
    )


def _origin(repo):
    if "origin" not in f.git(repo, "remote").splitlines():
        return None, None
    raw = f.git_bytes(repo, "config", "--local", "-z", "--get-all", "remote.origin.url")
    error = "Eindeutiges origin ohne Zugangsdaten, Parameter oder Fragmente erforderlich."
    f.require(raw.count(b"\0") == 1, error)
    url = raw[:-1].decode()
    f.require(url and url.isprintable() and not re.search(r"[?#\\]", url), error)
    if url.startswith(("/", "./", "../", "file:///")):
        # Lokale Verzeichnisse gehören nicht im Klartext in eine Übergabe.
        return "path-sha256:" + hashlib.sha256(url.encode()).hexdigest(), None
    f.require(not re.search(r"\s", url), error)
    scp = re.fullmatch(r"(?:git@)?([\w.-]+):([^/].*)", url)
    parsed = urlsplit("ssh://" + scp[1] + "/" + scp[2] if scp else url)
    f.require(
        parsed.scheme in ("https", "http", "git", "ssh")
        and parsed.hostname
        and parsed.path
        and "@" not in parsed.path
        and "%" not in parsed.netloc
        and (parsed.username is None or parsed.scheme == "ssh" and parsed.username == "git")
        and parsed.password is None,
        error,
    )
    target = parsed.path.removeprefix("/").removesuffix("/").removesuffix(".git")
    github = (
        parsed.netloc.lower() in ("github.com", "git@github.com")
        and parsed.scheme in ("https", "ssh")
        and re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+", target)
        and target.split("/")[1] not in (".", "..")
    )
    return url, target if github else None


def _profile(repo, author, email, login, local):
    f.require(
        (repo / ".git").is_dir() and not (repo / ".git").is_symlink() and f.root(repo) == repo,
        "Ein eigenständiges Git-Projekt ist erforderlich.",
    )
    f.head(repo)
    origin, github = _origin(repo)
    f.require(origin or local, "Ohne origin ist eine ausdrückliche lokale Registrierung erforderlich.")
    f.require(not (origin and local), "Ein Projekt mit origin ohne --lokal registrieren.")
    f.require(
        login is None or (github and isinstance(login, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,99}", login)),
        "Ein Login benötigt ein eindeutiges GitHub-Ziel und einen Benutzernamen ohne @.",
    )
    return dict(name=repo.name, author=author, email=email, login=login, origin=origin, github=github)


def register(
    root: Path, name: str, author: str, email: str, login: str | None = None, *, local=False, create=False, adopt=False
) -> dict:
    repo, file = _paths(root, name)
    _identity(author, email)
    f.require(not file.exists(), "Das Projektprofil existiert bereits.")
    if create:
        f.require(not adopt, "Keine Journalübernahme bei einer Neuanlage.")
        f.require(
            local and login is None and not repo.exists(),
            "Neues Projekt nur lokal, ohne GitHub-Login und in einem neuen Ordner anlegen.",
        )
        repo.mkdir()
        f.git(repo, "init", "--template=", "-q", "-b", "main")
        f.git(repo, "config", "--local", "user.name", author)
        f.git(repo, "config", "--local", "user.email", email)
        f.git(
            repo,
            "-c",
            "user.name=" + author,
            "-c",
            "user.email=" + email,
            "commit",
            "-qm",
            "Projekt angelegt",
            "--allow-empty",
        )
    profile = _profile(repo, author, email, login, local)
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    import project_journal
    import budget

    project_journal.create(root, profile, adopt)
    budget.initialize(project_journal.workspace(root, name), name)
    with file.open("x", encoding="utf-8") as stream:
        json.dump(profile, stream, ensure_ascii=False, indent=2)
    return profile


def load(root: Path, name: str) -> dict:
    repo, file = _paths(root, name)
    f.require(file.is_file(), "Projekt zuerst registrieren.")
    p = json.loads(file.read_text(encoding="utf-8"))
    f.require(isinstance(p, dict), "Ungültiges Projektprofil.")
    _identity(p.get("author"), p.get("email"))
    current = _profile(repo, p["author"], p["email"], p.get("login"), local=p.get("origin") is None)
    f.require(p == current, "Projekt oder origin weicht von der Registrierung ab.")
    return current


def configure(clone: Path, profile: dict) -> None:
    _identity(profile["author"], profile["email"])
    f.require(
        not clone.is_symlink()
        and (clone / ".git").is_dir()
        and not (clone / ".git").is_symlink()
        and f.root(clone) == clone.resolve()
        and not f.git(clone, "remote")
        and not (clone / ".git/config").is_symlink()
        and re.fullmatch(r"ticket/HF-[A-F0-9]{8}", f.git(clone, "branch", "--show-current")),
        "Identität nur am eigenen Auftragsklon ohne Remote setzen.",
    )
    f.git(clone, "config", "--local", "user.name", profile["author"])
    f.git(clone, "config", "--local", "user.email", profile["email"])
    verify_identity(clone, profile)


def verify_identity(clone: Path, profile: dict) -> None:
    values = f.git_bytes(clone, "config", "--local", "-z", "--get-regexp", r"^(user|author|committer)\.(name|email)$")
    fields = {"name": profile["author"], "email": profile["email"]}
    entries = [item.partition("\n") for item in values.decode().split("\0") if item]
    f.require(
        {"user.name", "user.email"} <= {key for key, _, _ in entries}
        and all(fields[key.split(".")[1]] == val for key, _, val in entries),
        "Die lokale Git-Identität stimmt nicht mit dem Projektprofil überein.",
    )


def verify_commits(clone, start, end, profile):
    """Keep earlier authors on import, check every new author and committer since that handover."""
    f.git(clone, "merge-base", "--is-ancestor", start, end)
    if start == end:
        return
    data = f.git_bytes(clone, "log", "--format=%an%x00%ae%x00%cn%x00%ce", start + ".." + end, "--").splitlines()
    expected = "\0".join([profile["author"], profile["email"]] * 2).encode()
    f.require(
        data and all(row == expected for row in data),
        "Abweichende Git-Identität in den Auftragscommits. Autor und Committer vor der Freigabe prüfen.",
    )


def change(root, name, author, email, login, local, board):
    """Only rebind after all live and pending jobs are closed."""
    import ledger

    repo, file = _paths(root, name)
    f.require(file.is_file(), "Kein Profil für den Wechsel.")
    _identity(author, email)
    with f.lock(board.home / "profile.lock"):
        f.require(json.loads(file.read_text(encoding="utf-8"))["name"] == name, "Originalen Projektnamen verwenden.")
        f.require(
            not any(
                t["profile"]["name"] == name and t["status"] not in ("ABGENOMMEN", "ARCHIVIERT") for t in board.all()
            ),
            "Erst offene Aufträge abschließen. Bestehende Aufträge behalten ihre Identität.",
        )
        import control

        f.require(not any(s["project"] == name for s in control.leaders(board)), "Projektleitung zuerst abmelden.")
        profile = _profile(repo, author, email, login, local)
        import project_journal

        project_journal.check(root, profile)
        ledger.write(file, ledger.text(profile))
        return profile
