"""Reproduzierbares lokales Quellpaket des geprüften Git-Commits samt Änderungsübersicht."""

import argparse
import hashlib
import re
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import ledger
import setup_factory
from jobs import require

FILE = "Herdr-Factory.zip"


def tree(root, rev):
    permitted = {str(p) for p in setup_factory.package_paths(root)}
    entries = {}
    for row in ledger.git_bytes(root, "ls-tree", "-r", "-z", rev).split(b"\0")[:-1]:
        fields, raw = row.split(b"\t", 1)
        mode, kind, oid = fields.decode().split()
        name = raw.decode("utf-8")
        require(kind == "blob" and mode in ("100644", "100755") and name.isprintable()
                and name in permitted and "\\" not in name
                and all(part not in ("", "..", ".git", ".herdr-factory") for part in name.split("/")),
                "Unerwartete Datei im Quellpaket. Dateiliste vor der Ausgabe prüfen.")
        entries[name] = (int(mode, 8), oid)
    require(set(entries) == permitted, "Die Dateiliste des Pakets weicht vom Commit ab.")
    return entries


def archive(root, entries, date, path):
    with zipfile.ZipFile(path, "x") as out:
        for name, (mode, oid) in sorted(entries.items()):
            data = ledger.safe(root, name).read_bytes()
            algorithm = "sha1" if len(oid) == 40 else "sha256"
            actual = hashlib.new(algorithm, f"blob {len(data)}\0".encode() + data).hexdigest()
            require(oid == actual, "Unterschied zum Git-Objekt · " + name)
            item = zipfile.ZipInfo("Herdr-Factory/" + name, date.timetuple()[:6])
            item.create_system = 3
            item.external_attr = mode << 16
            out.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as result:
        require(not result.testzip() and len(result.infolist()) == len(entries), "Archiv fehlerhaft.")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changes(root, rev, previous):
    if previous:
        require(re.fullmatch(r"[a-f0-9]{7,64}", previous), "Als Ausgangspunkt eine Commit-ID angeben.")
        previous = ledger.git(root, "rev-parse", "--verify", previous + "^{commit}")
        ledger.git(root, "merge-base", "--is-ancestor", previous, rev)
        span = [previous + ".." + rev]
    else:
        span = ["-n", "20", rev]
    return ledger.git(root, "log", "--no-show-signature", "--format=%h %s", *span)


def create(destination, previous=None):
    import docs

    root = ROOT
    rev = ledger.git(root, "rev-parse", "HEAD")
    require(not destination.resolve().is_relative_to(root), "Ausgabe außerhalb der Factory wählen.")
    require(not ledger.git(root, "status", "--porcelain", "--untracked-files=all")
            and not ledger.git(root, "ls-files", "--cached", "--ignored", "--exclude-standard"),
            "Erst Änderungen und ausgeschlossene Dateien prüfen.")
    docs.build(strict=True)
    date = datetime.fromtimestamp(int(ledger.git(root, "show", "-s", "--format=%ct", rev)), timezone.utc)
    version = date.strftime("%Y.%m.%d.") + rev[:12]
    entries = tree(root, rev)
    history = changes(root, rev, previous)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / ("Herdr-Factory-" + version)
    require(not target.exists() and not target.is_symlink(), "Version bereits vorhanden. Anderen Ausgabeordner wählen.")
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        folder = Path(tmp) / "paket"
        folder.mkdir(mode=0o700)
        digest = archive(root, entries, date, folder / FILE)
        (folder / "SHA256SUMS").write_text(f"{digest}  {FILE}\n", encoding="utf-8")
        span = "Seit " + previous if previous else "Letzte 20 Commits"
        note = (f"Herdr Factory · {version}\n\nCommit · {rev}\nDateien · {len(entries)}\n"
                f"SHA-256 · {digest}\n\n{span}\n{history}\n")
        (folder / "Aenderungen.txt").write_text(note, encoding="utf-8")
        require(ledger.git(root, "rev-parse", "HEAD") == rev, "Git-Stand hat sich geändert.")
        folder.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ziel", type=Path, help="Übergeordneter Ausgabeordner außerhalb des Quellpakets")
    parser.add_argument("--seit", help="Früherer Commit als Anfang der Änderungsliste")
    args = parser.parse_args()
    try:
        print(create(args.ziel, args.seit))
    except (OSError, ValueError, RuntimeError) as err:
        sys.exit("Paketprüfung · " + str(err))
