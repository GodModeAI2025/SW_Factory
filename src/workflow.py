"""Fachliche Entscheidungen im Projektjournal. Eine offene Frage, ein Urteil je geprüftem Stand."""

import re

import toolchain
import time_limit
from jobs import SHA, line, now, require, waiting

TOPICS = ("ziel", "grenzen", "sonderfaelle", "abnahme")
GRADES = ("muss", "soll", "hinweis")


def ask(t, text, options=(), *, personal=False, topic=None):
    require(t["status"] in ("BEREIT", "AKTIV", "GETESTET", "GEPRUEFT"), "Keine weitere Frage möglich.")
    require(not t["pending"] and not t["session"], "Erst die offene Frage oder Sitzung abschließen.")
    require(not options or 2 <= len(options) <= 4, "Zwei bis vier Optionen oder Freitext angeben.")
    key = t["id"] + "-Q" + str(len(t["history"]) + 1)
    q = dict(key=key, text=line(text), options=[line(o, 500) for o in options])
    if topic:
        q["thema"] = topic
    if personal:
        q["persoenlich"] = True
        q["persoenlich_mit"] = "claude" if personal is True else personal
    t.update(status="WARTET", pending=q, tested=None, review=None)
    t.pop("warteschlange", None)
    return key


def clarify(t):
    require(t["status"] == "BEREIT" and not t["clone"], "Auftrag vor dem ersten Start klären.")
    require("klaerung" not in t, "Auftragsklärung bereits begonnen.")
    t["klaerung"] = {}
    next_question(t)


def next_question(t):
    i = len(t["klaerung"])
    if i == len(TOPICS):
        return
    scope = ", ".join(t["scope"][:4])[:300]
    if len(t["scope"]) > 4:
        scope += " …"
    question, idea, reason = (
        ("Was soll sich für den Nutzer ändern?", f"Beschreibe das Ergebnis für „{t['goal'][:280]}“ an einem Beispiel.",
         "So prüfen wir später den Nutzen."),
        ("Was soll unverändert bleiben?", f"Begrenze die Änderung auf die festgelegten Dateien ({scope}).",
         "Das schützt benachbarte Funktionen. Weitere Dateien brauchen einen neuen Auftrag."),
        ("Welcher Sonderfall ist besonders wichtig?", "Nenne einen Fehlerfall und das erwartete Verhalten.",
         "So kann die Testrolle den Fehler gezielt nachstellen."),
        ("Woran erkennst du, dass der Auftrag fertig ist?", "Nenne einen prüfbaren Schritt und das erwartete Ergebnis.",
         "Das gibt Test und Review einen gemeinsamen Maßstab."),
    )[i]
    ask(t, f"{i + 1}/4 · {question} Empfehlung · {idea} {reason}", topic=TOPICS[i])


def answer(t, key, text, author, comment):
    q = waiting(t, key)
    value = line(text)
    topic = q.get("thema")
    if topic == "werkzeug":
        toolchain.decide(t, q, value)
    t["history"].append(dict(q, answer=value, author=line(author), comment=comment, at=now()))
    t.update(status="BEREIT", pending=None)
    if topic in TOPICS:
        require(topic == TOPICS[len(t["klaerung"])], "Reihenfolge der Auftragsklärung prüfen.")
        t["klaerung"][topic] = value
        next_question(t)


def ready(t, board):
    if "klaerung" in t:
        require(set(t["klaerung"]) == set(TOPICS), "Erst die Auftragsklärung abschließen.")
    toolchain.check(t, board)


def review(t, sha, who, finding, ok, notes):
    finding = line(finding)
    classes = {name: [line(item, 450) for item in (notes or {}).get(name, [])] for name in GRADES}
    require(sum(map(len, classes.values())) <= 8, "Höchstens acht Befunde je Urteil.")
    if not any(classes.values()):
        classes["hinweis" if ok else "muss"].append(finding)
    blockers = classes["muss"] + classes["soll"]
    require(bool(blockers) != ok, "Muss- oder Soll-Befunde erfordern Nacharbeit. Hinweise allein blockieren nicht.")
    rounds = t.setdefault("pruefungen", [])
    record = dict(head=sha, by=line(who), finding=finding, ok=ok, at=now(), befunde=classes, runde=len(rounds) + 1)
    rounds.append(record)
    t["review"] = record
    if ok:
        t.update(status="GEPRUEFT", nacharbeit=None)
        return
    t["nacharbeit"] = " · ".join(blockers)
    t.update(status="BEREIT", tested=None)
    if sum(not item["ok"] for item in rounds) % 2 == 0:
        ask(t, "Nach zwei Rückgaben sind Befunde offen. Wie soll die Nacharbeit weitergehen? "
            "Empfehlung · Kläre zuerst den wichtigsten Befund mit dem Reviewer. Danach sind ein neuer Commit, "
            "Test und Review erforderlich. Erster Befund · " + blockers[0][:600], topic="review")


def check_revision(t, sha):
    require(not any(not r["ok"] and r["head"] == sha for r in t.get("pruefungen", [])),
            "Nach einer Rückgabe zuerst einen neuen Commit erstellen.")


def portable(t):
    """Portierbare Fachdaten ohne Sitzungen, Zugang, Reservierung, Projektregeln und Freigaben."""
    data = {k: t[k] for k in ("id", "base", "title", "goal", "scope", "nacharbeit", "notes", "resources",
                               "pruefungen") if k in t}

    def offline(q):
        return {k: v for k, v in q.items() if k not in ("github", "comment")}

    data["history"] = [offline(q) for q in t["history"]]
    data["pending"] = offline(t["pending"]) if t["pending"] else None
    time_limit.transfer(t, data)
    return data


def question(t, q, n):
    require(isinstance(q, dict) and q.get("key") == f"{t['id']}-Q{n}" and isinstance(q.get("options"), list)
            and len(q["options"]) in (0, 2, 3, 4), "Ungültige Frage.")
    item = dict(key=q["key"], text=line(q["text"]), options=[line(x, 500) for x in q["options"]])
    topic = q.get("thema")
    if q.get("persoenlich") is True:
        target = q.get("persoenlich_mit", "claude")
        require(target in ("claude", "codex") and not topic, "Persönliche CLI prüfen.")
        item.update(persoenlich=True, persoenlich_mit=target)
    if topic:
        require(topic in (*TOPICS, "review", "werkzeug"), "Unbekanntes Fragethema.")
        item["thema"] = topic
    if topic == "werkzeug":
        spec = q["werkzeug"]
        name, version, reason = toolchain.parse(" ".join(line(spec[k]) for k in ("name", "version", "grund")))
        require(spec == dict(name=name, version=version, grund=reason), "Ungültige Werkzeuganforderung.")
        item["werkzeug"] = spec
    if topic in TOPICS:
        answers = t.setdefault("klaerung", {})
        require(len(answers) < len(TOPICS) and TOPICS[len(answers)] == topic, "Lückenhafte Auftragsklärung.")
    return item


def restore(t, info):
    """Rekonstruiert Entscheidungen. Frühere Urteile bleiben Nachweise ohne Freigabewirkung."""
    time_limit.restore(t, info)
    if info.get("nacharbeit"):
        t["nacharbeit"] = line(info["nacharbeit"])
    t["notes"] = [line(note, 4050) for note in info.get("notes") or []]
    require(isinstance(info["history"], list), "Ungültige Historie.")
    for n, q in enumerate(info["history"], 1):
        item = question(t, q, n)
        item.update(answer=line(q["answer"]), author=line(q["author"]), at=line(q["at"]))
        topic = item.get("thema")
        if topic in TOPICS:
            t["klaerung"][topic] = item["answer"]
        if topic == "werkzeug":
            toolchain.decide(t, item, item["answer"])
        t["history"].append(item)
    if info["pending"]:
        t.update(pending=question(t, info["pending"], len(t["history"]) + 1), status="WARTET")
    if "klaerung" in t:
        require(len(t["klaerung"]) == len(TOPICS) or (t["pending"] or {}).get("thema") in TOPICS,
                "Auftragsklärung unvollständig.")
    for n, r in enumerate(info.get("pruefungen", []), 1):
        require(re.fullmatch(SHA, r["head"]) and r["runde"] == n and type(r["ok"]) is bool, "Urteil prüfen.")
        finding = line(r["finding"])
        notes = r["befunde"]
        require(set(notes) == set(GRADES) and all(isinstance(v, list) for v in notes.values())
                and 0 < sum(map(len, notes.values())) <= 8, "Befunde prüfen.")
        require(bool(notes["muss"] or notes["soll"]) != r["ok"], "Widersprüchliche Befunde.")
        classes = {k: [line(x, 4000 if x == finding else 450) for x in notes[k]] for k in GRADES}
        t.setdefault("pruefungen", []).append(dict(head=r["head"], by=line(r["by"]), finding=finding,
                                                   ok=r["ok"], at=line(r["at"]), befunde=classes, runde=n))
