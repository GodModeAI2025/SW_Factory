"""Zustände pro Auftrag und Überprüfung der reservierten Lanes."""

import json
import re
import secrets
import subprocess as sp
import tempfile
from pathlib import Path

import capacity
import clone_guard
import ledger
import process_guard
import project_journal as journal
import project_profiles as profiles
from jobs import (
    ID,
    SLOTS,
    TestFailed,
    changes,
    checkout,
    conflict,
    fresh,
    head,
    line,
    lock,
    now,
    printable,
    require,
    resource_names,
    root,
    same_source,
    verify,
    waiting,
)
from ledger import git, git_bytes


class Board:
    def __init__(self, path, main=None):
        self.main = main
        self.home = Path(path).expanduser().resolve()
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)

    def source(self, name):
        if not self.main:
            return root(name), None
        return self.main / name, profiles.load(self.main, name)

    def profile(self, t):
        p = t.get("profile")
        if self.main:
            require(
                p and Path(t["repo"]) == self.main / p["name"] and profiles.load(self.main, p["name"]) == p,
                "Projektbindung geändert.",
            )
        else:
            require(not p, "Den Auftrag über den Hauptordner öffnen.")
        return p

    def workspace(self, t):
        return journal.location(self.main, t) if self.main else self.home

    def checked(self, t, initial=False):
        profile = self.profile(t)
        c = clone_guard.check(self.workspace(t), t, managed=bool(self.main))
        if profile:
            if initial:
                profiles.configure(c, profile)
            else:
                profiles.verify_identity(c, profile)
        return c

    def path(self, key):
        require(bool(re.fullmatch(ID, key)), "Ungültige Auftragskennung.")
        return self.home / (key + ".json")

    def get(self, key):
        file = self.path(key)
        require(file.is_file() and not file.is_symlink(), "Auftrag unbekannt.")
        if self.main:
            return journal.load(self.main, file)
        t = json.loads(file.read_text(encoding="utf-8"))
        require(t["id"] == key and not file.is_symlink(), "Kartei und Auftragskennung passen nicht zusammen.")
        return t

    def all(self):
        return [self.get(p.stem) for p in sorted(self.home.glob("HF-????????.json"))]

    def save(self, t, action):
        t["events"].append({"at": now(), "action": action, "status": t["status"]})
        file = self.path(t["id"])
        if self.main:
            journal.save(self.main, self.profile(t), t["id"] + " · " + action, t)
        else:
            ledger.write(file, ledger.text(t))
        return t

    def add(self, source, title, goal, files, issue=None, resources=None):
        repo, profile = self.source(source)
        require(not self.home.is_relative_to(repo), "Zustandsordner außerhalb des Projekts wählen.")
        key = "HF-" + secrets.token_hex(4).upper()
        with lock(self.home / (key + ".lock")):
            require(not self.path(key).exists(), "Kennung belegt.")
            t = fresh(key, repo, head(repo), title, goal, files)
            t["resources"] = resource_names(resources or [])
            if profile:
                journal.validate_scope(t)
                t["profile"] = profile
            if issue:
                require(
                    profile
                    and profile["github"]
                    and issue["url"].lower().startswith("https://github.com/" + profile["github"].lower() + "/issues/"),
                    "Issue gehört nicht zum Profil.",
                )
                t["issue"] = issue
            return self.save(t, "Angelegt")

    def admit(self, t=None):
        busy = [x for x in self.all() if (x["status"] == "AKTIV" or x["session"]) and (t is None or t["id"] != x["id"])]
        if t:
            profile = self.profile(t)
            if profile:
                journal.check(self.main, profile)
            require(head(t["repo"]) == t["base"], "Projektbasis geändert. Auftrag neu planen.")
            require(len(busy) < SLOTS, "Beide Arbeitsplätze sind belegt.")
            if t["clone"]:
                outside = set(changes(self.checked(t), t["base"])) - set(t["scope"])
                require(not outside, "Arbeitsklon enthält Änderungen außerhalb der vereinbarten Dateien.")
            for other in busy:
                if same_source(t, other) and other["clone"]:
                    other["scope"] += changes(self.checked(other), other["base"])
                why = conflict(t, other)
                if why:
                    raise ValueError(f"{why} · blockiert durch {other['id']}.")
        metrics = capacity.check(self.main) if self.main else {}
        return dict(messung=metrics, andere_lanes=[x["id"] for x in busy], limit=SLOTS)

    def start(self, t):
        require(t["status"] == "BEREIT", "Nur ein bereiter Auftrag kann starten.")
        with lock(self.home / "slots.lock"):
            self.admit(t)
            if not t["clone"]:
                dest = clone_guard.destination(self.workspace(t), t, bool(self.main), create=True)
                checkout(Path(t["repo"]), dest, t["base"], t["id"])
                t["clone"] = str(dest)
                self.checked(t, initial=True)
            else:
                self.checked(t)
            t.update(status="AKTIV", tested=None)
            return self.save(t, "Arbeitsplatz reserviert")

    def question(self, t, text, options, *, personal=False):
        require(t["status"] in ("BEREIT", "AKTIV", "GETESTET", "GEPRUEFT"), "Keine weitere Frage möglich.")
        require(not options or 2 <= len(options) <= 4, "Zwei bis vier Optionen oder Freitext angeben.")
        key = t["id"] + "-Q" + str(len(t["history"]) + 1)
        q = dict(key=key, text=line(text), options=[line(o, 500) for o in options])
        if personal:
            q["persoenlich"] = True
        t.update(status="WARTET", pending=q, tested=None, review=None)
        return self.save(t, "Rückfrage " + key)

    def answer(self, t, key, text, author="lokal", comment=None):
        q = waiting(t, key)
        t["history"].append(dict(q, answer=line(text), author=line(author), comment=comment, at=now()))
        t.update(status="BEREIT", pending=None)
        return self.save(t, "Entscheidung " + key)

    def test(self, t, cmd):
        require(t["status"] == "AKTIV" and cmd, "Prüfbefehl nach -- und aktiver Auftrag erforderlich.")
        with lock(self.home / "slots.lock"):
            self.admit(t)
        rev = verify(self, t)
        with tempfile.TemporaryDirectory(prefix="hf-test-", dir=self.workspace(t) if self.main else None) as tmp:
            check = Path(tmp) / "check"
            checkout(Path(t["clone"]), check, rev, t["id"])
            if self.main:
                run = process_guard.test_run(cmd, check)
            else:
                env = ledger.local_env()
                run = sp.run(cmd, cwd=check, env=env, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=900)
            log = run.stdout.decode("utf-8", "replace")
            if run.returncode:
                self.save(t, "Test fehlgeschlagen")
                raise TestFailed(f"Test fehlgeschlagen (Exit {run.returncode}). " + printable(log[-1200:]))
            require(
                head(check) == rev and not git(check, "diff", "--name-only", rev, "--"),
                "Prüfbefehl änderte versionierte Dateien.",
            )
        verify(self, t, rev)
        t.update(status="GETESTET", tested=dict(head=rev, cmd=cmd, at=now()))
        return self.save(t, "Prüfbefehl erfolgreich")

    def review(self, t, sha, who, finding, ok):
        require(t["status"] == "GETESTET" and t["tested"]["head"] == sha, "Passender Test fehlt.")
        verify(self, t, sha)
        t["review"] = dict(head=sha, by=line(who), finding=line(finding), ok=ok, at=now())
        t["nacharbeit"] = None if ok else t["review"]["finding"]
        t.update(status="GEPRUEFT" if ok else "BEREIT")
        return self.save(t, "Prüfurteil dokumentiert")

    def accept(self, t, sha):
        require(
            t["status"] == "GEPRUEFT" and t["tested"]["head"] == t["review"]["head"] == sha and t["review"]["ok"],
            "Test und positives Urteil für genau diesen Commit erforderlich.",
        )
        verify(self, t, sha)
        t.update(status="ABGENOMMEN")
        return self.save(t, "Lokal abgenommen")

    def patch(self, t, path):
        require(t["status"] == "ABGENOMMEN", "Lokale Abnahme fehlt.")
        rev = verify(self, t, t["review"]["head"])
        data = git_bytes(t["clone"], "diff", "--binary", "--no-ext-diff", "--no-textconv", t["base"], rev, "--")
        with Path(path).open("xb") as file:
            file.write(data)
        return dict(patch=str(Path(path).resolve()), head=rev)

    def export(self, t, dest):
        import transfer

        require(t["clone"] and t["status"] != "AKTIV", "Zuerst Auftrag starten und anschließend pausieren.")
        clone = self.checked(t)
        if head(clone) != t["base"]:
            verify(self, t)
        ticket = {
            k: t.get(k)
            for k in ("id", "base", "title", "goal", "scope", "history", "pending", "nacharbeit", "notes", "resources")
        }

        def offline(q):
            return {k: v for k, v in q.items() if k != "github"}

        ticket["history"] = [offline(q) for q in t["history"]]
        ticket["pending"] = offline(t["pending"]) if t["pending"] else None
        if t.get("profile"):
            ticket["project"] = {k: t["profile"][k] for k in ("name", "origin")}
        if t.get("issue"):
            ticket["issue_url"] = t["issue"]["url"]
        transfer.export_ticket(clone, Path(dest), ticket)
        return dict(uebergabe=str(Path(dest).resolve()))

    def restore(self, src, project):
        import transfer

        repo, profile = self.source(project)
        require(not self.home.is_relative_to(repo), "Zustandsordner außerhalb des Projekts wählen.")
        src = Path(src)
        info = json.loads((src / "ticket.json").read_text(encoding="utf-8"))["ticket"]
        t = fresh(info["id"], repo, info["base"], info["title"], info["goal"], info["scope"])
        require(t["base"] == head(repo), "Lokales Projekt hat eine andere Basis.")
        if profile:
            journal.validate_scope(t)
            journal.check(self.main, profile)
            require(info.get("project") == {k: profile[k] for k in ("name", "origin")}, "Falsches Zielprojekt.")
            t["profile"] = profile
        else:
            require("project" not in info, "Gebundene Übergabe nur über den Hauptordner importieren.")
        if "issue_url" in info:
            url = line(info["issue_url"])
            require(
                profile
                and profile["github"]
                and re.fullmatch(
                    "https://github.com/" + re.escape(profile["github"]) + "/issues/[1-9][0-9]*", url, re.I
                ),
                "Falsches Issue-Ziel.",
            )
            t["issue"] = {"url": url}
        if info.get("nacharbeit"):
            t["nacharbeit"] = line(info["nacharbeit"])
        t["resources"] = resource_names(info.get("resources") or [])
        t["notes"] = [line(note, 4050) for note in info.get("notes") or []]
        require(isinstance(info["history"], list), "Ungültige Historie.")
        for n, q in enumerate(info["history"] + ([info["pending"]] if info["pending"] else []), 1):
            require(q["key"] == f"{t['id']}-Q{n}" and isinstance(q["options"], list), "Ungültige Frage.")
            item = dict(key=q["key"], text=line(q["text"]), options=[line(x, 500) for x in q["options"]])
            if q.get("persoenlich") is True:
                item["persoenlich"] = True
            if n <= len(info["history"]):
                t["history"].append(dict(item, answer=line(q["answer"]), author=line(q["author"]), at=line(q["at"])))
            else:
                t.update(pending=item, status="WARTET")
        with lock(self.home / (t["id"] + ".lock")):
            require(not self.path(t["id"]).exists(), "Auftrag bereits vorhanden.")
            dest = clone_guard.destination(self.workspace(t), t, bool(self.main), create=True)
            actual = transfer.import_ticket(src, dest)
            require(actual == info, "Übergabe während des Imports verändert.")
            t.update(clone=str(dest), imported_head=head(dest))
            self.checked(t, initial=True)
            if head(dest) != t["base"]:
                verify(self, t)
            return self.save(t, "Import ohne Freigaben und Verbindungen")
