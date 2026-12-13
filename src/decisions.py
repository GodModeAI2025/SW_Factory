"""Angenommene Architekturentscheidungen und prüfbare Dateigrenzen."""

import json
import re

import budget
import decision_log as log
import jobs
import ledger

BASE = {
    "ADR-0002-qualitaet.md": "49bc05369aba09460520b8b15f1022fb90ee62438ca2c02d7c7f2c77da606ee2",
    "ADR-0003-projektjournal.md": "257cc3c8f70c19778ed3b51ec780160691018ec2fa235cd38a6b462013738513",
    "ADR-0004-prozessgrenze.md": "3f57e485a271c70b22c6ee4672c8ff6da587d55ffd81d7c3604e4644f7c7c7aa",
    "ADR-0005-modellzugang.md": "fd19c40dd0dbde792cbedbd8fe54ab7173848a70c13f7045ed52d67a846e923c",
}
SHIPPED = ("ADR-0000-vorlage.md", "ADR-0001-git.md", *BASE)


def shipped(root):
    return [ledger.safe(root, "01-ADRs/" + name) for name in SHIPPED]


def core(root):
    accepted = []
    for path in shipped(root):
        raw = log.body(path)
        if path.name in BASE:
            jobs.require(log.digest(raw) == BASE[path.name], f"Basis-ADR verändert · {path.name}. Original herstellen.")
            accepted.append(raw.decode())
    return "\n".join(accepted)


def approved(root, project):
    docs = log.read(root, project, ("ADRs/", "Pruefung/"))
    documents = []
    for path, text in docs.items():
        if not path.startswith("ADRs/"):
            continue
        body, _, proof = text.partition("\n## Freigabenachweis\n")
        match = re.search(r"^Entwurf · ([0-9a-f]{16})\nSHA-256 · ([0-9a-f]{64})$", proof, re.M)
        jobs.require(match and "Pruefung/entwurf-" + match[1] + ".json" in docs, "ADR ohne geprüften Entwurf.")
        item = json.loads(docs["Pruefung/entwurf-" + match[1] + ".json"])
        jobs.require(item["projekt"] == project and item["sha256"] == match[2] and item["id"] == match[1]
                     and "Pruefung/nein-" + match[1] + ".json" not in docs, "Widersprüchliche ADR-Freigabe.")
        documents.append(body)
    if not documents:
        return ""
    scope = "Ausschließlich im Projekt " + repr(project) if project else "Gesamte Factory"
    return "\n" + scope + "\n" + "\n".join(documents)


def inventory(root):
    rows = []
    core(root)
    for project in [None, *log.projects(root)]:
        approved(root, project)
        paths = [log.document(root, project, k) for k in log.index(root, project)[1] if k.startswith("ADRs/")]
        if not project:
            paths = [p for p in shipped(root) if p.name in BASE] + paths
        for path in paths:
            raw = log.body(path)
            rows.append(dict(projekt=project, titel=raw.decode().splitlines()[0].removeprefix("# "),
                             datei=str(path.relative_to(root)), sha256=log.digest(raw)))
    return rows


def rules(root, project=None):
    return core(root) + approved(root, None) + (approved(root, project) if project else "")


def leadership(board, session):
    project = session.get("project")
    result = rules(board.main, project)
    if not project:
        for name in log.projects(board.main):
            if budget.visible(board, session, name):
                result += approved(board.main, name)
    return result


def current(board, session):
    jobs.require(session.get("adr_stand") == log.digest(leadership(board, session)),
                 "ADR-Stand geändert. Betroffene Leitung im Leitstand beenden und neu starten.")


def worker(board, t, session):
    jobs.require(session.get("adr_stand") == log.digest(rules(board.main, t["profile"]["name"])),
                 "ADR-Stand geändert. Neue Arbeitssitzung freigeben.")


def tested(root, t):
    import adr_review

    if root:
        adr_review.feedback(root, t)
        current_hash = log.digest(rules(root, t["profile"]["name"]))
        if t.get("tested"):
            jobs.require(t["tested"].get("adr_stand") == current_hash, "ADR-Stand geändert. Pausieren und neu testen.")
        return current_hash


def check_size(clone, rev, files):
    for name in files:
        entry = ledger.git_bytes(clone, "--literal-pathspecs", "ls-tree", "-z", rev, "--", name)
        if not entry or not entry.startswith(b"100"):
            continue
        oid = entry.split(b"\t", 1)[0].split()[2].decode("ascii")
        blob = ledger.git_bytes(clone, "cat-file", "blob", oid)
        if b"\0" not in blob[:8192] and len(blob.splitlines()) > 300:
            raise ValueError(f"ADR-0002 · {name} überschreitet 300 Zeilen. Datei sinnvoll teilen.")
