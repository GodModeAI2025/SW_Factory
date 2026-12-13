"""Eigenständiger Journalzweig ohne Checkout oder Benutzung des Code-Index."""

import hashlib
import json
import re
from pathlib import Path

from jobs import ID, SHA, require
from ledger import git, git_bytes, safe

BRANCH = "refs/heads/factory/stand"
REMOTE = "refs/remotes/origin/factory/stand"
MARK = ".hf-journal.json"
AGENT = "AGENTS.md"
TEAM = "Team.json"
CONTROL = (MARK, AGENT, TEAM)
RECORD = re.compile(r"ADRs/ADR-[0-9]{4}-[a-z0-9-]+\.md|Pruefung/(?:entwurf|nein)-[0-9a-f]{16}\.json"
                    r"|Recherche/[0-9a-f]{16}\.json")
ALLOWED = re.compile(rf"Auftraege/{ID}\.json|Handoffs/{ID}\.md|{RECORD.pattern}")


def check_repo(repo):
    for rel in (
        "HEAD",
        "objects",
        "config",
        "refs/heads/factory/stand",
        "logs/refs/heads/factory/stand",
        "info/exclude",
    ):
        safe(repo, ".git/" + rel)
    require(
        (repo / ".git").is_dir()
        and not (repo / ".git/commondir").exists()
        and Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo,
        "Das Journal benötigt das eigenständige Projekt-Git.",
    )
    occupied = git_bytes(repo, "worktree", "list", "--porcelain", "-z").split(b"\0")
    require(("branch " + BRANCH).encode() not in occupied, "factory/stand ist in einem Worktree aktiv.")
    entries = git_bytes(repo, "ls-tree", "-z", "HEAD").split(b"\0")
    require(
        not any(e.partition(b"\t")[2].lower() == b"factory" for e in entries)
        and not git_bytes(repo, "ls-files", "-z", "--", ":(icase,literal)factory"),
        "Der Projektcode oder Index belegt factory/.",
    )
    require(
        not any(p.name.casefold() == "factory" and p.name != "factory" for p in repo.iterdir()),
        "Der Projektordner enthält einen mit factory/ kollidierenden Namen.",
    )
    refs = {}
    for row in git(
        repo,
        "for-each-ref",
        "--format=%(refname) %(objectname) %(objecttype) %(symref)",
        "refs/heads/factory",
        "refs/remotes/origin/factory",
    ).splitlines():
        fields = row.split()
        name = fields[0]
        if name in (BRANCH, REMOTE):
            require(len(fields) == 3 and fields[2] == "commit", "Mehrdeutige Journalreferenz.")
            refs[name] = fields[1]
        elif name == "refs/heads/factory" or name.startswith(BRANCH + "/"):
            raise ValueError("Der Zweigname factory/stand ist belegt.")
    return refs


def excluded(repo):
    try:
        git(repo, "check-ignore", "--no-index", "-q", "--", "factory/")
        return True
    except RuntimeError:
        return False


def exclude(repo):
    if excluded(repo):
        return
    path = safe(repo, ".git/info/exclude")
    path.parent.mkdir(exist_ok=True)
    existed = path.exists()
    before = path.read_bytes() if existed else b""
    extra = (b"\n" if before and not before.endswith(b"\n") else b"") + b"/factory/\n"
    with path.open("ab") as out:
        out.write(extra)
    if not excluded(repo):
        if path.read_bytes() == before + extra:
            if existed:
                with path.open("r+b") as out:
                    out.truncate(len(before))
            else:
                path.unlink()
        raise ValueError("Die Git-Regeln erlauben keine lokale Ausnahme für factory/.")


def tree(repo, tip):
    result = {}
    for entry in git_bytes(repo, "ls-tree", "-rz", tip).split(b"\0")[:-1]:
        fields, path = entry.split(b"\t", 1)
        mode, kind, oid = fields.decode().split()
        rel = path.decode().removeprefix("factory/")
        require(
            path.startswith(b"factory/")
            and mode == "100644"
            and kind == "blob"
            and (rel in CONTROL or ALLOWED.fullmatch(rel)),
            "Unbekannte oder verlinkte Datei im Journalzweig.",
        )
        result[rel] = oid
    require(AGENT in result and MARK in result, "Projektjournal unvollständig.")
    return result


def blob(repo, oid):
    return git_bytes(repo, "cat-file", "blob", oid)


def matches(raw, oid):
    payload = b"blob " + str(len(raw)).encode() + b"\0" + raw
    return hashlib.new("sha1" if len(oid) == 40 else "sha256", payload).hexdigest() == oid


def target(profile):
    key = (profile.get("github") or "").casefold() or profile["origin"] or "lokal"
    return hashlib.sha256(key.encode()).hexdigest()


def stamp(repo, profile):
    return {"format": 1, "projekt": profile["name"], "ziel": target(profile), "basis": git(repo, "rev-parse", "HEAD")}


def validate_import(repo, profile, tip, files):
    info = json.loads(blob(repo, files[MARK]))
    require(
        isinstance(info, dict)
        and info.get("format") == 1
        and info.get("projekt") == profile["name"]
        and info.get("ziel") == target(profile)
        and re.fullmatch(SHA, info.get("basis", "")),
        "Journal gehört zu einem anderen Projekt oder Ziel.",
    )
    git(repo, "merge-base", "--is-ancestor", info["basis"], "HEAD")
    require(not git(repo, "rev-list", "--merges", "-1", tip), "Ein gemischtes Journal wird nicht übernommen.")
    names = git_bytes(repo, "log", "--no-renames", "--format=", "--name-only", "-z", tip, "--").split(b"\0")
    expected = {"factory/" + key for key in files}
    require(
        all(not name or name.decode() in expected for name in set(names)),
        "Journalhistorie enthält fremde Dateien.",
    )
    for name in files:
        if name.startswith("Auftraege/"):
            row = json.loads(blob(repo, files[name]))
            require(
                row.get("projekt") == profile["name"] and row.get("id") == Path(name).stem,
                "Ein Auftrag gehört zu einem anderen Projekt.",
            )


def _tree(repo, items):
    children = {}
    entries = []
    for name, oid in items.items():
        first, slash, rest = name.partition("/")
        if slash:
            children.setdefault(first, {})[rest] = oid
        else:
            entries.append(f"100644 blob {oid}\t{name}\0")
    for folder, files in children.items():
        entries.append(f"040000 tree {_tree(repo, files)}\t{folder}\0")
    return git(repo, "mktree", "-z", data="".join(entries).encode())


def build(repo, profile, old, entries, changes, message, *, snapshot_out=None):
    updated = dict(entries)
    for name, raw in changes.items():
        require(name in CONTROL or ALLOWED.fullmatch(name), "Kein zulässiger Journalpfad.")
        updated[name] = git(repo, "hash-object", "-w", "--stdin", "--no-filters", data=raw)
    if snapshot_out is not None:
        snapshot_out.update(updated)
    if old and updated == entries:
        return old
    snapshot = _tree(repo, {"factory/" + name: oid for name, oid in updated.items()})
    return git(repo, "commit-tree", snapshot, *(["-p", old] if old else []), "-m", message, identity=profile)


def advance(repo, profile, old, new):
    require(
        check_repo(repo).get(BRANCH) == old and excluded(repo), "Journal oder Git-Ausnahmen geändert. Bitte prüfen."
    )
    git(repo, "update-ref", "--no-deref", "-m", "Herdr Factory", BRANCH, new, old or "0" * len(new), identity=profile)
