"""Git-Dokumente mit lokalem Vertrauensnachweis. Ein Import verleiht keine Freigabe."""

import hashlib
import json
import os
import re
import stat

import jobs
import journal_git
import ledger
import project_journal as journal
import project_profiles as profiles
from jobs import require


def digest(raw):
    return hashlib.sha256(raw if isinstance(raw, bytes) else raw.encode()).hexdigest()


def projects(root):
    return sorted(p.stem for p in ledger.safe(root, ".herdr-factory/projekte").glob("*.json"))


def private(root, project):
    if project:
        return journal.workspace(root, project)
    return ledger.safe(root, ".herdr-factory/zustand")


def document(root, project, name):
    require(journal_git.RECORD.fullmatch(name), "Ungültiges Entscheidungsdokument.")
    if project:
        return ledger.safe(profiles._paths(root, project)[0], "factory/" + name)
    return ledger.safe(root, "01-ADRs/" + name.removeprefix("ADRs/"))


def index(root, project):
    path = ledger.safe(private(root, project), "entscheidungen.json")
    if not path.exists():
        return path, {}
    require(path.is_file() and path.stat().st_nlink == 1, "Lokalen Freigabestand prüfen.")
    entries = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(entries, dict) and all(journal_git.RECORD.fullmatch(k) and isinstance(v, str)
            and re.fullmatch("[0-9a-f]{64}", v) for k, v in entries.items()), "Freigabestand ungültig.")
    return path, entries


def tree(root, project):
    if project:
        with journal.locked(root, project) as (repo, _, anchor):
            return journal.current(repo, anchor)[1]
    result = {}
    for entry in ledger.git_bytes(root, "ls-tree", "-rz", "HEAD", "--", "01-ADRs/").split(b"\0"):
        if entry.startswith(b"100644 blob "):
            name = entry.split(b"\t", 1)[1].decode().removeprefix("01-ADRs/")
            if "/" not in name:
                name = "ADRs/" + name
            result[name] = entry.split(b"\t", 1)[0].split()[2].decode()
    return result


def verified(root, project, name, checksum, files):
    path = document(root, project, name)
    error = "Freigabenachweis oder Git-Stand verändert. Original des Dokuments wiederherstellen."
    require(path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size <= 65536, error)
    raw = path.read_bytes()
    require(digest(raw) == checksum and name in files and journal_git.matches(raw, files[name]), error)
    return raw.decode("utf-8")


def read(root, project, prefix=""):
    path, entries = index(root, project)
    intent = ledger.safe(path.parent, "entscheidung-offen.json")
    if intent.exists():
        with jobs.lock(ledger.safe(path.parent, "entscheidung.lock")):
            recover(root, project)
            _, entries = index(root, project)
    names = [name for name in entries if name.startswith(prefix)]
    if not names:
        return {}
    files = tree(root, project)
    return {key: verified(root, project, key, entries[key], files) for key in sorted(names)}


def recover(root, project):
    path, entries = index(root, project)
    intent = ledger.safe(path.parent, "entscheidung-offen.json")
    if not intent.exists():
        return
    name, checksum = json.loads(intent.read_text(encoding="utf-8"))
    files = tree(root, project)
    if name in files:
        verified(root, project, name, checksum, files)
        ledger.write(path, ledger.text(entries | {name: checksum}))
    elif project:
        require(not ledger.safe(path.parent, "vorgang.json").exists(), "Erst journal --wiederherstellen ausführen.")
    else:
        require(not document(root, None, name).exists(), "Unterbrochene Sicherung im Factory-Git prüfen.")
    intent.unlink()


def append(root, project, name, raw, message):
    target = document(root, project, name)
    require(len(raw.encode()) <= 65536 and len(raw.splitlines()) <= 300, "Dokument zu groß.")
    folder = private(root, project)
    with jobs.lock(ledger.safe(folder, "entscheidung.lock")):
        recover(root, project)
        _, entries = index(root, project)
        require(name not in entries and name not in tree(root, project) and not target.exists(), "Dokument belegt.")
        if project:
            profile = profiles.load(root, project)
        else:
            rel = str(target.relative_to(root))
            require(not ledger.git(root, "--literal-pathspecs", "ls-files", "--", rel), "Index enthält diese Datei.")
        ledger.write(ledger.safe(folder, "entscheidung-offen.json"), ledger.text([name, digest(raw)]))
        if project:
            journal.save(root, profile, message, entry=(name, raw))
        else:
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            with target.open("x", encoding="utf-8") as file:
                file.write(raw)
            ledger.commit(root, [rel], message)
        recover(root, project)
    return str(target.relative_to(root))


def body(path):
    error = "Einzelne, unverlinkte ADR-Datei bis 64 KiB erforderlich."
    require(path.is_file() and not path.is_symlink(), error)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 65536, error)
        raw = stream.read(65537)
        require(len(raw) == info.st_size, error)
        return raw
