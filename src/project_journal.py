"""Versionsstand im Projekt. Die gemeinsame Kartei speichert nur die Zuordnung."""

import fcntl
import json
import re
from contextlib import contextmanager
from pathlib import Path

import journal_git as j
import ledger
import project_profiles as profiles
from jobs import ID, SHA, require
from ledger import safe, text, write


def paths(main, name):
    repo, profile = profiles._paths(main, name)
    data = safe(repo, ".git/herdr-factory")
    anchor = safe(main, profile.relative_to(main).with_suffix(".stand"))
    return repo, data, anchor


def workspace(main, name):
    _, data, anchor = paths(main, name)
    require(data.is_dir() and anchor.is_file(), "Projektjournal fehlt. Projektbindung prüfen.")
    return data


def location(main, t):
    name = t["profile"]["name"]
    require(str(main / name) == t["repo"] and re.fullmatch(ID, t["id"]), "Auftrag und Projekt stimmen nicht überein.")
    return workspace(main, name)


def load(main, route):
    entry = json.loads(route.read_text(encoding="utf-8"))
    require(
        set(entry) == {"projekt", "id"} and entry["id"] == route.stem,
        "Unbekannte Zuordnung. Alte Karteien separat übertragen.",
    )
    private = workspace(main, entry["projekt"])
    t = json.loads(safe(private, route.name).read_text(encoding="utf-8"))
    require(
        t["id"] == route.stem and t["profile"]["name"] == entry["projekt"] and location(main, t) == private,
        "Projekt und Auftrag passen nicht zusammen.",
    )
    return t


def definition(name):
    return (
        "# Projekt-Orchestrator\n\nProjektordner als Datenwert "
        + json.dumps(name, ensure_ascii=False)
        + "\n\nBearbeite nur dieses Projekt. Leite Rückfragen über die Meta oder ein verknüpftes Issue weiter. "
        "Schlage Schritte im Meldeformat des Briefs vor. Die Factory prüft Bindung, Lanes und Rechnerreserven. "
        "Die Journaldateien verwaltet die Factory. Kein Zugriff auf fremde Projekte. "
        "Arbeite ohne direkte Befehle an Herdr.\n"
    )


def materialize(repo, files, repair=False):
    folder = safe(repo, "factory")
    missing = {}
    for name, oid in files.items():
        path = safe(folder, name)
        if path.exists():
            require(
                path.is_file() and j.matches(path.read_bytes(), oid),
                f"factory/{name} separat verändert. Änderungen klären.",
            )
        else:
            require(repair, f"factory/{name} fehlt. Mit journal --wiederherstellen prüfen.")
            missing[path] = j.blob(repo, oid).decode("utf-8")
    if repair:
        for directory in ("Auftraege", "Handoffs", "ADRs"):
            safe(folder, directory).mkdir(mode=0o700, parents=True, exist_ok=True)
        for path, contents in missing.items():
            with path.open("x", encoding="utf-8") as file:
                file.write(contents)
    return len(missing)


def create(main, profile, adopt=False):
    name = profile["name"]
    repo, data, anchor = paths(main, name)
    refs = j.check_repo(repo)
    require(
        not safe(repo, "factory").exists() and not data.exists() and not anchor.exists(),
        "factory/ oder die private Projektablage ist bereits belegt.",
    )
    local = refs.get(j.BRANCH)
    remote = refs.get(j.REMOTE)
    if adopt:
        tip = local or remote
        require(tip and (not remote or remote == tip), "Eindeutiger lokaler oder origin-Journalstand erforderlich.")
        files = j.tree(repo, tip)
        j.validate_import(repo, profile, tip, files)
    else:
        require(not refs, "Journalzweig vorhanden. Erst prüfen, dann gegebenenfalls --journal-uebernehmen.")
        initial = {j.MARK: text(j.stamp(repo, profile)).encode(), j.AGENT: definition(name).encode()}
        tip = j.build(repo, profile, None, {}, initial, "Projektjournal eingerichtet")
        files = j.tree(repo, tip)
    j.exclude(repo)
    if not local:
        j.advance(repo, profile, None, tip)
    data.mkdir(mode=0o700)
    materialize(repo, files, repair=True)
    write(anchor, tip + "\n")


@contextmanager
def locked(main, name):
    repo, data, anchor = paths(main, name)
    require(data.is_dir() and anchor.is_file(), "Projektjournal nicht eingerichtet.")
    with safe(data, "journal.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield repo, data, anchor


def current(repo, anchor):
    tip = anchor.read_text(encoding="ascii").strip()
    require(
        re.fullmatch(SHA, tip) and j.check_repo(repo).get(j.BRANCH) == tip and j.excluded(repo),
        "Projektjournal oder lokale Git-Ausnahme wurde außerhalb der Factory verändert.",
    )
    return tip, j.tree(repo, tip)


def check(main, profile, repair=False):
    with locked(main, profile["name"]) as (repo, data, anchor):
        pending = safe(data, "vorgang.json")
        if pending.exists():
            require(repair and pending.is_file(), "Unvollständige Sicherung. Mit journal --wiederherstellen prüfen.")
            recover(main, repo, data, anchor, pending, profile)
        tip, files = current(repo, anchor)
        stamp = json.loads(j.blob(repo, files[j.MARK]))
        require(stamp.get("projekt") == repo.name and stamp.get("ziel") == j.target(profile), "Fremdes Journalziel.")
        count = materialize(repo, files, repair)
        return dict(projekt=repo.name, zweig="factory/stand", commit=tip, dateien=len(files), wiederhergestellt=count)


def check_handoff(main, t):
    rel = f"Handoffs/{t['id']}.md"
    with locked(main, t["profile"]["name"]) as (repo, _, anchor):
        _, files = current(repo, anchor)
        require(
            rel in files and j.matches(ledger.projections(t)[rel].encode(), files[rel]),
            "Übergabedatei fehlt oder passt nicht zum Journal.",
        )
        materialize(repo, {rel: files[rel]})


def record(entry):
    name, raw = entry
    require(j.RECORD.fullmatch(name) and isinstance(raw, str), "Ungültiger Eintrag im Projektjournal.")
    return {name: raw}


def recover(main, repo, data, anchor, pending, profile):
    job = json.loads(pending.read_text(encoding="utf-8"))
    old, new, t = job["vorher"], job["danach"], job["auftrag"]
    require(re.fullmatch(SHA, old) and re.fullmatch(SHA, new), "Journalwechsel unklar.")
    tip = j.check_repo(repo).get(j.BRANCH)
    require(anchor.read_text().strip() in (old, new) and tip in (old, new) and j.excluded(repo), "Journal verändert.")
    before, after = j.tree(repo, old), j.tree(repo, new)
    stamp = json.loads(j.blob(repo, before[j.MARK]))
    require(stamp["projekt"] == repo.name and stamp["ziel"] == j.target(profile), "Fremdes Journalziel.")
    if t:
        require(t["profile"] == profile and location(main, t) == data, "Fremder Zwischenstand.")
        expected = ledger.projections(t)
    elif job.get("team") is not None:
        expected = {j.TEAM: job["team"]}
    elif job.get("eintrag"):
        expected = record(job["eintrag"])
    else:
        expected = {j.AGENT: safe(repo, "factory/" + j.AGENT).read_text(encoding="utf-8")}
    if new != old:
        require(j.git(repo, "show", "-s", "--format=%P", new) == old, "Unbekannter Vorgänger.")
    require(
        before.keys() <= after.keys() and all(before.get(k) == v or k in expected for k, v in after.items()),
        "Fremde Änderungen.",
    )
    for name, value in expected.items():
        require(name in after and j.matches(value.encode(), after[name]), "Unerwarteter Journalinhalt.")
    if tip != new:
        require(anchor.read_text().strip() == old, "Unklarer Journalstand.")
        materialize(repo, {k: v for k, v in before.items() if j.AGENT not in expected or k != j.AGENT})
        j.advance(repo, profile, old, new)
    finish(main, repo, data, anchor, pending)


def finish(main, repo, data, anchor, pending, known=None):
    # A crash after updating the ref can be repaired from the project-local intent.
    job = json.loads(pending.read_text(encoding="utf-8"))
    old, new, t = job["vorher"], job["danach"], job["auftrag"]
    require(
        re.fullmatch(SHA, old)
        and re.fullmatch(SHA, new)
        and anchor.read_text().strip() in (old, new)
        and j.git(repo, "rev-parse", "--verify", j.BRANCH) == new
        and j.excluded(repo),
        "Unklarer Journalwechsel. Vor dem Fortsetzen prüfen.",
    )
    changes = ledger.projections(t) if t else {}
    if t:
        require(location(main, t) == data, "Projektbindung des Zwischenstands prüfen.")
    elif job.get("team") is not None:
        changes = {j.TEAM: job["team"]}
    elif job.get("eintrag"):
        changes = record(job["eintrag"])
    if changes:
        before, after = known or (j.tree(repo, old), j.tree(repo, new))
        for name, content in changes.items():
            dest = safe(repo, "factory/" + name)
            require(j.matches(content.encode(), after[name]), "Unerwarteter Journalinhalt.")
            if dest.exists() and dest.read_bytes() != content.encode():
                require(
                    name in before and j.matches(dest.read_bytes(), before[name]), "Ansicht nachträglich verändert."
                )
        for name, content in changes.items():
            write(safe(repo, "factory/" + name), content)
    if t:
        key = t["id"] + ".json"
        route = safe(main, ".herdr-factory/zustand/" + key)
        ref = {"id": t["id"], "projekt": repo.name}
        require(not route.exists() or json.loads(route.read_text()) == ref, "Abweichende Auftragszuordnung.")
        write(safe(data, key), text(t))
        if not route.exists():
            write(route, text(ref))
    write(anchor, new + "\n")
    pending.unlink()


def save(main, profile, message, t=None, *, team=None, entry=None):
    with locked(main, profile["name"]) as (repo, data, anchor):
        pending = safe(data, "vorgang.json")
        require(not pending.exists(), "Unvollständige Sicherung. Mit journal --wiederherstellen prüfen.")
        tip, files = current(repo, anchor)
        if t:
            require(location(main, t) == data, "Projektbindung geändert.")
            changes = {name: value.encode() for name, value in ledger.projections(t).items()}
            route = safe(main, ".herdr-factory/zustand/" + t["id"] + ".json")
            if route.exists():
                require(load(main, route)["profile"] == profile, "Dieser Auftrag gehört zu einem anderen Projekt.")
            else:
                name = f"Auftraege/{t['id']}.json"
                if name in files:
                    prior = json.loads(j.blob(repo, files[name]))
                    require(
                        t.get("imported_head") and prior.get("base") == t["base"] and prior.get("projekt") == repo.name,
                        "Auftragskennung im Projektjournal bereits belegt.",
                    )
            for name in changes:
                if name not in files:
                    require(not safe(repo, "factory/" + name).exists(), "Fremde Datei im Journalziel.")
            materialize(repo, files)
        elif team:
            expected, content = team
            require(tip == expected, "Projektjournal inzwischen geändert. Team erneut prüfen.")
            materialize(repo, files)
            require(j.TEAM in files or not safe(repo, "factory/" + j.TEAM).exists(), "Teamdatei bereits belegt.")
            changes = {j.TEAM: content.encode()}
        elif entry:
            materialize(repo, files)
            changes = {k: v.encode() for k, v in record(entry).items()}
            for name in changes:
                require(name not in files and not safe(repo, "factory/" + name).exists(), "Journaleintrag belegt.")
        else:
            materialize(repo, {name: oid for name, oid in files.items() if name != j.AGENT})
            raw = safe(repo, "factory/" + j.AGENT).read_bytes()
            require(
                raw.decode().strip() and len(raw.splitlines()) <= 300,
                "Leitungsdefinition leer oder länger als 300 Zeilen.",
            )
            changes = {j.AGENT: raw}
        updated = {}
        new = j.build(repo, profile, tip, files, changes, message, snapshot_out=updated)
        write(pending, text(dict(vorher=tip, danach=new, auftrag=t, team=team[1] if team else None, eintrag=entry)))
        if tip != new:
            j.advance(repo, profile, tip, new)
        finish(main, repo, data, anchor, pending, (files, updated))
        return dict(projekt=repo.name, zweig="factory/stand", commit=new)


def validate_scope(t):
    require(
        all(Path(path).parts[0].casefold() != "factory" for path in t["scope"]),
        "factory/ ist für das Projektjournal reserviert.",
    )
