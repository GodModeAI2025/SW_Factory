"""Freigegebene, in sich geschlossene Laufzeiten. Keine Installation oder Suche im Benutzerprofil."""

import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path

import ledger
from jobs import require

PROGRAMS = {"python": "python3", "java": "java", "node": "node", "dotnet": "dotnet"}
ENTRIES = {"python": ("python3",), "java": ("java", "javac", "jar"), "node": ("node",), "dotnet": ("dotnet",)}
FOLDER = "laufzeitkopien"


def entry(path, name, exe):
    return path / exe if name == "dotnet" else path / "bin" / exe


def source(area, name, version):
    require(name in PROGRAMS and re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,5}){0,3}", version), "Laufzeit prüfen.")
    return ledger.safe(area, Path("laufzeiten") / name / version)


def fingerprint(root, name):
    require(root.is_dir() and root == root.resolve() and ":" not in str(root), "Laufzeitordner prüfen.")
    digest = hashlib.sha256()
    total = 0

    def files(path, depth=0):
        require(depth < 40, "Zu viele Ordnerebenen.")
        for p in sorted(path.iterdir()):
            yield p
            if not p.is_symlink() and p.is_dir():
                yield from files(p, depth + 1)

    for index, p in enumerate(files(root)):
        require(index < 50000, "Laufzeitpaket zu groß.")
        meta = p.lstat()
        rel = p.relative_to(root).as_posix()
        require(rel.isprintable() and p.name.lower() not in (".git", ".ssh", ".env", ".aws", ".codex", ".npmrc"),
                "Nur ein separates Laufzeitpaket ohne Benutzerdaten ablegen.")
        digest.update(os.fsencode(rel) + b"\0")
        if stat.S_ISLNK(meta.st_mode):
            link = os.readlink(p)
            require(not os.path.isabs(link) and p.resolve(strict=True).is_relative_to(root),
                    "Verweis aus dem Laufzeitpaket.")
            digest.update(b"L" + os.fsencode(link) + b"\0")
        elif stat.S_ISDIR(meta.st_mode):
            digest.update(b"D")
        else:
            require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and not (meta.st_mode & 0o6000),
                    "Laufzeitpaket enthält eine ungeeignete Datei.")
            total += meta.st_size
            require(total <= 2 * 1024**3, "Laufzeitpaket größer als 2 GiB.")
            item = hashlib.sha256()
            with p.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    item.update(block)
            digest.update(b"X" if meta.st_mode & 0o111 else b"F")
            digest.update(item.digest())
    main = entry(root, name, PROGRAMS[name])
    require(main.is_file() and os.access(main, os.X_OK), "Ausführbares Hauptprogramm fehlt.")
    return digest.hexdigest()


def stage(folder, area, versions, approvals):
    if not approvals:
        return
    target = ledger.safe(folder, FOLDER)
    target.mkdir(mode=0o700)
    wrappers = target / "bin"
    wrappers.mkdir(mode=0o700)
    for name, approved in approvals.items():
        src = source(area, name, versions[name])
        require(fingerprint(src, name) == approved, "Laufzeitpaket verändert. Erneut anfordern und prüfen.")
        dest = target / name
        shutil.copytree(src, dest, symlinks=True, copy_function=shutil.copy)
        require(fingerprint(dest, name) == approved, "Laufzeitkopie weicht ab.")
        for exe in ENTRIES[name]:
            path = entry(dest, name, exe)
            if path.is_file() and os.access(path, os.X_OK):
                (wrappers / exe).symlink_to(path)
    ledger.write(target / "auswahl.json", ledger.text(approvals))


def stage_for(board, t, folder):
    if t.get("pakete"):
        stage(folder, board.workspace(t), t["werkzeuge"], t["pakete"])


def prepared(home):
    path = ledger.safe(home.parent, FOLDER)
    if not path.exists():
        return None
    require(path.is_dir() and path == path.resolve() and ":" not in str(path), "Laufzeitordner ungültig.")
    names = json.loads(ledger.safe(path, "auswahl.json").read_text())
    require(isinstance(names, dict) and names and set(names) <= PROGRAMS.keys(), "Laufzeitauswahl prüfen.")
    expected = {}
    for name in names:
        base = ledger.safe(path, name)
        for exe in ENTRIES[name]:
            p = entry(base, name, exe)
            if p.is_file() and os.access(p, os.X_OK):
                require(p.resolve().is_relative_to(base), "Ungültiges Laufzeitziel.")
                expected[exe] = p.resolve()
    links = ledger.safe(path, "bin")
    require({p.name: p.resolve(strict=True) for p in links.iterdir()} == expected, "Suchpfad wurde verändert.")
    return path


def enable(home, env):
    folder = prepared(home)
    if folder:
        env["PATH"] = str(folder / "bin") + ":" + env["PATH"]
        for name, key in (("java", "JAVA_HOME"), ("dotnet", "DOTNET_ROOT")):
            if (folder / name).is_dir():
                env[key] = str(folder / name)
