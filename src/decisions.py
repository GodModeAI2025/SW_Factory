"""Angenommene Architekturentscheidungen und prüfbare Dateigrenzen."""

import re

import ledger


def rules(root):
    folder = ledger.safe(root, "01-ADRs")
    accepted = []
    ids = set()
    for path in sorted(folder.glob("*.md")):
        m = re.fullmatch(r"ADR-(\d{4})-[a-z0-9-]+\.md", path.name)
        if not m or path.is_symlink() or m[1] in ids or not path.is_file():
            raise ValueError("ADR-Namen und Nummern prüfen.")
        ids.add(m[1])
        raw = path.read_text(encoding="utf-8")
        status = re.findall(r"^Status · (.+)$", raw, re.M)
        if len(status) != 1 or status[0] not in ("Angenommen", "Vorlage", "Entwurf", "Ersetzt"):
            raise ValueError(f"Unklarer Status in {path.name}.")
        if status[0] == "Angenommen":
            accepted.append(raw)
    if not {"0000", "0001", "0002", "0003", "0004", "0005"} <= ids or len(accepted) < 4:
        raise ValueError("Verbindliche ADRs oder Vorlage fehlen.")
    return "\n".join(accepted)


def check_size(clone, rev, files):
    for name in files:
        entry = ledger.git_bytes(clone, "--literal-pathspecs", "ls-tree", "-z", rev, "--", name)
        if not entry or not entry.startswith(b"100"):
            continue
        oid = entry.split(b"\t", 1)[0].split()[2].decode("ascii")
        blob = ledger.git_bytes(clone, "cat-file", "blob", oid)
        if b"\0" not in blob[:8192] and len(blob.splitlines()) > 300:
            raise ValueError(f"ADR-0002 · {name} überschreitet 300 Zeilen. Datei sinnvoll teilen.")
