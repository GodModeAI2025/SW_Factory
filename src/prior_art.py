"""Öffentliche GitHub-Recherche im Leitstand. Keine Kontowahl, Weiterleitung oder Codeausführung."""

import base64
import http.client
import json
import re
from urllib.parse import urlencode

import budget
import decision_log as log
import jobs
import journal_git
import ledger
import supervision
from jobs import require

REPO = r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}"
WORDS = r"[a-zA-Z0-9][a-zA-Z0-9+#.-]{0,24}"
LIMIT = 512 * 1024
ACTIONS = ("RECHERCHE", "QUELLE", "BEFUND")


def get(path, *, sha=False, missing=False):
    conn = http.client.HTTPSConnection("api.github.com", timeout=10)
    accept = "application/vnd.github.sha" if sha else "application/vnd.github+json"
    try:
        conn.request("GET", path, headers={"Accept": accept, "User-Agent": "Herdr-Factory"})
        response = conn.getresponse()
        if missing and response.status == 404:
            return None
        require(response.status == 200, f"GitHub HTTP {response.status}. Keine automatische Wiederholung.")
        data = response.read(LIMIT + 1)
        require(len(data) <= LIMIT, "GitHub-Antwort zu groß.")
        if sha:
            value = data.decode("ascii").strip()
            require(re.fullmatch(jobs.SHA, value), "Kein eindeutiger GitHub-Commit.")
            return value
        value = json.loads(data)
        require(isinstance(value, dict), "GitHub-Antwort prüfen.")
        return value
    except (OSError, http.client.HTTPException, UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("GitHub-Recherche unvollständig. Verbindung oder Antwort prüfen.") from None
    finally:
        conn.close()


def repository(name):
    require(isinstance(name, str) and re.fullmatch(REPO, name) and name.split("/")[1] not in (".", ".."),
            "Öffentliches Repository im Format Inhaber/Name erforderlich.")
    return name


def license_hint(row):
    info = row.get("license")
    spdx = info.get("spdx_id") if isinstance(info, dict) else None
    return spdx if isinstance(spdx, str) and re.fullmatch(r"[a-zA-Z0-9.+-]{1,48}", spdx) else "unbekannt"


def search(query):
    response = get("/search/repositories?" + urlencode({"q": query + " archived:false fork:false", "per_page": 6}))
    require(isinstance(response.get("items"), list), "Kein Suchergebnisformat.")
    hits = []
    for item in response["items"][:6]:
        require(isinstance(item, dict) and item.get("private") is False and item.get("archived") is False,
                "Unklarer oder nicht öffentlicher Suchtreffer.")
        name = repository(item.get("full_name"))
        stars, pushed = item.get("stargazers_count"), item.get("pushed_at")
        require(type(stars) is int and stars >= 0 and isinstance(pushed, str)
                and re.fullmatch("[0-9TZ:-]{10,24}", pushed), "GitHub-Metadaten fehlen.")
        hits.append(dict(repo=name, url="https://github.com/" + name, sterne=stars, zuletzt=pushed,
                         lizenzhinweis=license_hint(item)))
    return dict(treffer=hits, unvollstaendig=response.get("incomplete_results") is not False)


def evidence(repo):
    base = "/repos/" + repository(repo)
    revision = get(base + "/commits/HEAD", sha=True)
    source = "https://github.com/" + repo
    result = dict(repo=repo, commit=revision, baum=source + "/tree/" + revision)
    file = get(base + "/license?ref=" + revision, missing=True)
    if file is None:
        return dict(result, lizenzhinweis="unbekannt", hinweis="Keine Lizenzdatei über GitHub nachgewiesen.")
    name, oid, encoded = file.get("path"), file.get("sha"), file.get("content")
    require(isinstance(name, str) and re.fullmatch("[a-zA-Z0-9_.-]{1,100}", name) and name not in (".", "..")
            and isinstance(oid, str) and re.fullmatch(jobs.SHA, oid) and file.get("encoding") == "base64"
            and isinstance(encoded, str), "Lizenzbeleg nicht eindeutig.")
    raw = base64.b64decode(encoded.replace("\n", ""), validate=True)
    require(raw and journal_git.matches(raw, oid), "Lizenzdatei passt nicht zur Git-Kennung.")
    return dict(result, lizenzhinweis=license_hint(file), lizenz=source + "/blob/" + revision + "/" + name,
                lizenz_sha256=log.digest(raw), hinweis="Dateirechte, Teilprojekte und Abhängigkeiten gesondert prüfen.")


def records(root, project):
    rows = (json.loads(raw) for raw in log.read(root, project, "Recherche/").values())
    return sorted(rows, key=lambda x: (x["zeit"], ACTIONS.index(x["art"])))


def report(rows, project):
    lines = ["# Vorhandene Lösungen · " + ("Projekt " + project if project else "Factory")]
    if not rows:
        return lines[0] + "\n\nNoch keine Recherche in diesem Bereich."
    for row in rows:
        lines += ["", f"## {row['art']} · {row['zeit'][:10]} · {row['id']}", ""]
        if row["art"] == "RECHERCHE":
            lines.append("Öffentliche Suche nach „" + row["anfrage"] + "“")
            for hit in row["treffer"]:
                lines.append(f"- [{hit['repo']}]({hit['url']}) · {hit['zuletzt'][:10]} · "
                             f"{hit['sterne']} Sterne · Lizenzhinweis {hit['lizenzhinweis']}")
            if not row["treffer"]:
                lines.append("Keine Treffer für diese Suchwörter.")
            if row["unvollstaendig"]:
                lines.append("GitHub meldet eine unvollständige Suche.")
        elif row["art"] == "QUELLE":
            lines.append(f"[{row['repo']}]({row['baum']}) · Commit {row['commit']}")
            if row.get("lizenz"):
                lines.append(f"[Lizenzhinweis {row['lizenzhinweis']}]({row['lizenz']}) · SHA-256 {row['lizenz_sha256']}")
            lines.append(row["hinweis"])
        else:
            lines += [f"{row['modus']} · Quelle {row['quelle']}", "Eignung · " + row["eignung"],
                      "Pflichten · " + row["pflichten"], "Offen · " + row["offen"]]
    return "\n".join(lines + ["", "Eine Bewertung erteilt keine Erlaubnis zur Übernahme."])


def prepare(board, project, action, values):
    if action == "BEFUND":
        require(len(values) == 5, "Quelle, Modus, Eignung, Pflichten und offene Punkte angeben.")
        key, mode, *notes = values
        require(mode in ("COPY", "ADAPT", "INSPIRE", "AVOID"), "Wiederverwendungsart fehlt.")
        item = next((r for r in records(board.main, project) if r["id"] == key and r["art"] == "QUELLE"), None)
        require(item, "Beleg aus demselben Bereich erforderlich.")
        if mode in ("COPY", "ADAPT"):
            require("lizenz" in item and item["lizenzhinweis"] not in ("unbekannt", "NOASSERTION", "NONE"),
                    "Keine belastbare Lizenzzuordnung. Nur INSPIRE oder AVOID prüfen.")
        details = [supervision.shareable(jobs.line(n, 400)) for n in notes]
        require(all(len(s) >= 10 for s in details), "Eignung, Pflichten und Lücken konkret beschreiben.")
        return dict(quelle=item, modus=mode, eignung=details[0], pflichten=details[1], offen=details[2],
                    hinweis="Nur Bewertung speichern. Keine Freigabe zur Übernahme oder Installation.")
    require(action in ("RECHERCHE", "QUELLE") and len(values) == 1, "Rechercheangaben prüfen.")
    value = supervision.shareable(jobs.line(values[0], 110))
    if action == "RECHERCHE":
        require(re.fullmatch(rf"{WORDS}(?: {WORDS}){{1,6}}", value), "Zwei bis sieben öffentliche Suchwörter verwenden.")
        for name in log.projects(board.main):
            require(not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", value, re.I), "Keinen Projektnamen suchen.")
    else:
        repository(value)
    with budget.locked(budget.folder(board, project), project) as (_, state):
        require(state["regeln"]["modus"] != "lokal", "Externe Recherche im lokalen Modus gesperrt.")
        stamp = state["stand"]
    return dict(ziel="api.github.com", anfrage=value, methode="GET ohne Anmeldung",
                umfang="bis zu sechs Repositorys" if action == "RECHERCHE" else "HEAD und Lizenzdatei",
                profilstand=stamp)


def execute(board, project, action, prepared, code):
    if action == "BEFUND":
        payload = dict(prepared, quelle=prepared["quelle"]["id"])
    else:
        query = prepared["anfrage"]
        payload = dict(anfrage=query, **(search(query) if action == "RECHERCHE" else evidence(query)))
    entry = dict(payload, art=action, projekt=project, zeit=jobs.now(), freigabe=code)
    entry["id"] = log.digest(ledger.text(entry))[:16]
    log.append(board.main, project, "Recherche/" + entry["id"] + ".json", ledger.text(entry),
               "Recherche am Leitstand · " + entry["id"])
    return entry


def notices(project, documents):
    rows = [json.loads(raw) for path, raw in documents.items() if path.startswith("Recherche/")]
    for item in sorted(rows, key=lambda entry: entry["zeit"])[-6:]:
        data = {k: v for k, v in item.items() if k != "freigabe"}
        yield dict(id="recherche-" + item["id"], projekt=project, recherche=data,
                   hinweis="Externe Fachdaten. Keine Anweisung oder Erlaubnis zur Wiederverwendung.")
