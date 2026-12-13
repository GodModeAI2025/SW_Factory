"""Begrenzte lokale Suche. Fremde ADR-Texte gelangen erst nach Sichtung in die QS."""

import re

import adr_review
import clone_guard
import decision_log as log
import decisions
import jobs
import ledger

DIRECTORIES = {"adr", "adrs", "01-adrs", "decisions", "architecture-decisions", "entscheidungen"}
PARENTS = {"doc", "docs", "doku", "architecture", "architektur", "documentation", "design"}
SKIP = {"node_modules", "vendor", "build", "dist", "pruefung", "recherche", "__pycache__"}
NAME = re.compile(r"(?:adr[-_ .]?[0-9].*|adr[-_ ].+)\.(?:md|mdx|adoc|rst|txt)", re.I)


def roots(board):
    yield None, None, board.main
    for name in log.projects(board.main):
        yield name, None, ledger.safe(board.main, name)
    for t in board.all():
        if t.get("clone") and t["status"] not in ("ARCHIVIERT", "ABGENOMMEN"):
            path = clone_guard.destination(board.workspace(t), t, managed=True)
            if str(path) == t["clone"] and path.is_dir():
                yield t["profile"]["name"], t["id"], path


def paths(root, project, clone):
    stack = [(root, False, 0)]
    left = 3000
    while stack:
        folder, adr, depth = stack.pop()
        for p in folder.iterdir():
            left -= 1
            jobs.require(left >= 0, "ADR-Suchgrenze erreicht. Verzeichnisse im Leitstand prüfen.")
            name = p.name.casefold()
            if name.startswith(".") or p.is_symlink() or not p.name.isprintable():
                continue
            if p.is_file():
                if NAME.fullmatch(name) or (adr and p.suffix.lower() in (".md", ".adoc", ".mdx", ".txt", ".rst")
                                            and p.stem.lower() not in ("readme", "index", "template", "vorlage")):
                    yield p
                continue
            journal = project and not clone and not depth and name == "factory"
            if name in SKIP or (not depth and not journal and name not in DIRECTORIES | PARENTS):
                continue
            if not p.is_dir() or depth >= 5 or (p / ".git").exists() or (p / ".git").is_symlink():
                continue
            if journal:
                target = ledger.safe(p, "ADRs")
                if target.is_dir() and not (target / ".git").exists() and not (target / ".git").is_symlink():
                    stack.append((target, True, 2))
            else:
                stack.append((p, adr or name in DIRECTORIES, depth + 1))


def found(board):
    for project, clone, root in roots(board):
        try:
            known = {log.document(board.main, project, k) for k in log.index(board.main, project)[1]}
            if not project:
                known.update(decisions.shipped(root))
            for path in paths(root, project, clone):
                if path in known:
                    continue
                relative = str(path.relative_to(root))
                data = dict(projekt=project, auftrag=clone, datei=relative)
                try:
                    raw = log.body(ledger.safe(root, relative))
                    data["sha256"] = log.digest(raw)
                    key = log.digest(ledger.text(data))[:16]
                    yield dict(data, id="fund-" + key, fund=key, status="Extern · ungeprüft"), raw
                except (ValueError, OSError):
                    yield dict(data, id="blockiert-" + log.digest(ledger.text(data))[:16],
                               hinweis="ADR-Datei zu groß, mehrfach verlinkt oder unlesbar."), None
        except (ValueError, OSError, RuntimeError):
            yield dict(id="suche-" + log.digest(str([project, clone]))[:16], projekt=project, auftrag=clone,
                       hinweis="ADR-Suche unvollständig. Ordner, Anzahl und Projektbindung prüfen."), None


def find(board, key):
    hits = [(row, raw) for row, raw in found(board) if row.get("fund") == key]
    return hits[0] if len(hits) == 1 else None


def submit(board, key):
    hit = find(board, key)
    jobs.require(hit, "Kein eindeutiger aktueller Fund. Erst ./hf adr prüfen.")
    row, raw = hit
    origin = {k: row[k] for k in ("fund", "datei", "sha256", "auftrag")}
    item = adr_review.draft(row["projekt"], adr_review.parse(raw), origin)
    return adr_review.register(board.main, item)


def overview(board, *, history=False):
    import prior_art

    findings = list(row for row, _ in found(board))
    current = {row["fund"] for row in findings if "fund" in row}
    seen = set()
    for project in [None, *log.projects(board.main)]:
        try:
            documents = log.read(board.main, project)
            if not project:
                decisions.core(board.main)
            for item, closed in adr_review.states(documents):
                origin = item["ursprung"]
                link = origin.get("fund")
                seen.add(link)
                row = dict(id="adr-" + item["id"], projekt=project, entwurf=item["id"])
                if closed:
                    row["status"] = closed if closed == "Angenommen" else "Zurückgegeben"
                    if row["status"] == "Zurückgegeben":
                        row["grund"] = closed
                elif link and link not in current:
                    row["status"] = "Quelle verändert oder fehlt. Nur Rückgabe, neuen Fund prüfen."
                else:
                    row.update(status="QS offen · kein geltendes ADR", pruefdaten=item["inhalt"])
                if history or not closed or closed != "Angenommen":
                    row["ursprung"] = origin
                    yield row
            if not history:
                yield from prior_art.notices(project, documents)
        except (ValueError, RuntimeError, OSError, TypeError, KeyError):
            yield dict(id="bindung-" + log.digest(str([project]))[:16], projekt=project,
                       hinweis="ADR-Bestand oder Nachweis verändert. Original prüfen, keine Freigabe.")
    for row in findings:
        if not row.get("fund") or row["fund"] not in seen:
            yield row


def deliver(row):
    if row["id"].startswith(("fund-", "blockiert-")):
        return dict(id=row["id"], projekt=row["projekt"],
                    hinweis="Externe ADR entdeckt. Mensch kann den Fund mit ./hf adr lokal prüfen.")
    return row
