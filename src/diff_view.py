"""Lokale Gegenüberstellung zweier Git-Stände. Keine Skripte oder externen Inhalte."""

import difflib
import html
import re
import tempfile
from itertools import zip_longest
from pathlib import Path

import jobs
import ledger

STYLE = """
:root{color-scheme:dark;font:16px/1.55 system-ui;background:#0a1018;color:#edf6fb}
body{max-width:1450px;margin:0 auto;padding:clamp(12px,4vw,48px)}
p,small{color:#afc0d0} h1{line-height:1.13} strong{color:#8ef0cd}
body,td,summary{overflow-wrap:anywhere} summary{padding:1em;background:#142332;cursor:pointer}
summary:focus-visible{outline:2px solid #ffc690} details{border:1px solid #233849;margin:24px 0}
details>p{margin:1em} table{width:100%;border-collapse:collapse;table-layout:fixed}
td,th{padding:.32em .65em;text-align:left;vertical-align:top}
th{background:#10202c;color:#b9c9d4} th:nth-child(odd){width:3.3em}
td{font:13px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap;tab-size:4}
td:nth-child(odd){text-align:right;color:#9badbe;user-select:none}td:nth-child(3){border-left:1px solid #2e4352}
.del{background:#3e222b;color:#ffc3c9}.add{background:#10382e;color:#a2f6d5}
@media(max-width:600px){td,th{font-size:11px;padding:.3em} th:nth-child(odd){width:2.5em}}
"""
START = """<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<meta name="referrer" content="no-referrer">
<title>Herdr Factory · Vergleich</title><style>""" + STYLE + "</style><body>"


def safe(text):
    return html.escape("".join(c if c.isprintable() or c == "\t" else ascii(c)[1:-1] for c in text))


def content(repo, oid, allowance):
    if not oid.strip("0"):
        return []
    size = int(ledger.git(repo, "cat-file", "-s", oid))
    if size > min(524288, allowance[0]):
        raise ValueError("Größengrenze der Ansicht erreicht.")
    allowance[0] -= size
    data = ledger.git_bytes(repo, "cat-file", "blob", oid)
    if b"\0" in data:
        raise ValueError("Binärinhalt.")
    rows = data.decode("utf-8").splitlines(keepends=True)
    if len(rows) > 4000:
        raise ValueError("Mehr als 4.000 Zeilen.")
    return rows


def cells(rows, idx, kind):
    if idx is None:
        return "<td></td><td></td>"
    line = rows[idx]
    end = "" if line.endswith("\n") else " ⟨ohne LF⟩"
    text = safe(line.removesuffix("\n")) + end
    sign = {"add": "+ ", "del": "− "}.get(kind, "  ")
    return f'<td>{idx+1}</td><td class="{kind}">{sign}{text}</td>'


def comparison(left, right):
    change = difflib.SequenceMatcher(None, left, right)
    for group in change.get_grouped_opcodes(n=3):
        yield "<table><thead><tr><th>Nr.</th><th>Vorher</th><th>Nr.</th><th>Nachher</th></tr></thead><tbody>"
        for kind, a, b, x, y in group:
            for i, j in zip_longest(range(a, b), range(x, y)):
                old = cells(left, i, "" if kind == "equal" else "del")
                new = cells(right, j, "" if kind == "equal" else "add")
                yield f"<tr>{old}{new}</tr>"
        yield "</tbody></table>"


def render(t, rev):
    base, repo = t["base"], Path(t["clone"])
    data = ledger.git_bytes(repo, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                            "--no-abbrev", "--raw", "-z", base, rev, "--").split(b"\0")[:-1]
    chunks = [START, f'<strong>Herdr Factory · {t["id"]}</strong><h1>{safe(t["title"])}</h1>',
              f"<p>Basis · <code>{base}</code><br>Arbeitsstand · <code>{rev}</code></p>",
              "<p>Momentaufnahme vor Ort. Prüfe jede Datei. Die Ansicht erteilt keine Freigabe.</p>"]
    skipped = []
    allowance = [4 * 1024**2]
    for meta, raw in zip(data[::2], data[1::2]):
        before, after, src, dest, kind = meta[1:].decode("ascii").split()
        name = raw.decode("utf-8")
        label = {"M": "Geändert", "D": "Entfernt", "A": "Neu", "T": "Typ geändert"}.get(kind, "Änderung")
        chunks.append(f"<details open><summary>{label} · <strong>{safe(name)}</strong> "
                      f"<small> · {before} → {after}</small></summary>")
        try:
            if "160000" in (before, after):
                raise ValueError("Git-Verweis.")
            left, right = content(repo, src, allowance), content(repo, dest, allowance)
            if left == right:
                chunks.append("<p>Kein Textunterschied. Dateimodus und Typ prüfen.</p>")
            else:
                chunks.extend(comparison(left, right))
        except (ValueError, UnicodeError):
            chunks.append("<p>Nur Metadaten. Binärformat, Kodierung, Verweis oder Größe separat prüfen.</p>")
            skipped.append(name)
        chunks.append("</details>")
    return "".join(chunks) + "</body></html>", skipped, len(data) // 2


def show(board, t):
    jobs.require(t["clone"] and not t["session"] and t["status"] in ("AKTIV", "GETESTET", "GEPRUEFT", "ABGENOMMEN"),
                 "Einen aktiven oder geprüften Stand ohne laufende Sitzung wählen.")
    rev = jobs.verify(board, t, (t.get("tested") or {}).get("head"))
    body, skipped, count = render(t, rev)
    jobs.require(jobs.head(board.checked(t)) == rev and re.fullmatch(jobs.SHA, rev), "Stand während des Vergleichs geändert.")
    folder = ledger.safe(board.workspace(t), "ansichten")
    folder.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=t["id"] + "-" + rev[:12] + "-",
                                     suffix=".html", dir=folder, delete=False) as out:
        out.write(body)
    return dict(vergleich=Path(out.name).as_uri(), basis=t["base"], commit=rev, dateien=count, nur_metadaten=skipped)
