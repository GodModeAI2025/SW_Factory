"""Gezielte lokale Git-Checkpoints. Keine automatische Übernahme von Projektordnern."""

import fcntl
import json
import os
import subprocess as sp
import tempfile
from pathlib import Path

MARKER = "herdr-factory-v3"
ROOT_FILES = ("hf", ".hf-root", ".gitignore", "AGENTS.md", "betrieb.json")


def git_bytes(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_OPTIONAL_LOCKS="0",
        GIT_ALLOW_PROTOCOL="file",
        GIT_NO_LAZY_FETCH="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_NO_REPLACE_OBJECTS="1",
    )
    cmd = [
        "git",
        "-c",
        "core.hooksPath=" + os.devnull,
        "-c",
        "core.fsmonitor=false",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "user.name=Factory Demo",
        "-c",
        "user.email=demo@example.invalid",
        *args,
    ]
    p = sp.run(cmd, cwd=repo, env=env, stdin=sp.DEVNULL, capture_output=True, timeout=180)
    if p.returncode:
        raise RuntimeError(f"Git-Schritt {args[0]} fehlgeschlagen. Repository und Revision prüfen.")
    return p.stdout


def git(repo, *args):
    return git_bytes(repo, *args).decode().strip()


def managed(root):
    path = root / ".hf-root"
    if (
        path.is_symlink()
        or not path.is_file()
        or path.read_text().strip() != MARKER
        or not (root / ".git").is_dir()
        or (root / ".git").is_symlink()
        or (root / ".git/config").is_symlink()
        or Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root
        or git(root, "show", "HEAD:.hf-root") != MARKER
    ):
        raise ValueError("Kein eingerichtetes Factory-Git. Bitte ./hf einrichten verwenden.")
    head = root / ".git/HEAD"
    if head.is_symlink() or head.read_bytes().strip() != b"ref: refs/heads/main":
        raise ValueError("Für Factory-Sicherungen den Zweig main im Hauptordner verwenden.")


def safe(root, rel):
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("Ungültiger Verwaltungspfad.")
    target = root
    for part in p.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError("Verlinkter Verwaltungspfad abgelehnt.")
    return target


def write(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as out:
        out.write(content)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


def text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def commit(root, paths, message, *, initial=False):
    names = sorted(set(map(str, paths)))
    if not names or any(not safe(root, name).is_file() for name in names):
        raise ValueError("Factory-Git erwartet einzelne vorhandene Dateien.")
    guard = safe(root, ".herdr-factory/git.lock")
    with guard.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)

        def run(*cmd):
            return git(
                root,
                "--literal-pathspecs",
                "-c",
                "user.name=Herdr Factory",
                "-c",
                "user.email=factory@example.invalid",
                *cmd,
                "--",
                *names,
            )

        if not initial:
            managed(root)
            if run("diff", "--cached", "--name-only"):
                raise ValueError("Factory-Datei bereits im Git-Index. Änderungen zuerst prüfen und committen.")
        run("add", "-f")
        if initial or run("diff", "--cached", "--name-only"):
            run("commit", "--only", "-qm", message)


def initialize(root, files):
    if (root / ".git").exists():
        return managed(root)
    if safe(root, ".hf-root").read_text().strip() != MARKER:
        raise ValueError("Paketkennung fehlt.")
    git(root, "init", "--template=", "-q", "-b", "main")
    git(root, "config", "--local", "user.name", "Herdr Factory")
    git(root, "config", "--local", "user.email", "factory@example.invalid")
    commit(root, files, "Factory eingerichtet", initial=True)


def definition(root, profile, create=False):
    name = profile["name"]
    dest = safe(root, Path("Leitung") / name / "AGENTS.md")
    if create and not dest.exists():
        dest.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with dest.open("x", encoding="utf-8") as out:
            out.write(
                "# Projekt-Orchestrator\n\nProjektordner als Datenwert "
                + json.dumps(name, ensure_ascii=False)
                + "\n\nBearbeite nur dieses Projekt. Leite Rückfragen über die Meta oder ein verknüpftes Issue weiter. "
                "Rufe vor jeder Beauftragung ../../hf check ID auf. Nutze nur die Factory-Befehle aus dem Sitzungsbrief. "
                "Kein Zugriff auf fremde Projekte. Arbeite ohne direkte Befehle an Herdr.\n"
            )
        commit(root, [dest.relative_to(root)], "Projektleitung eingerichtet")
    if not dest.is_file():
        raise ValueError("Projektleitung fehlt.")
    return dest


def public(t):
    data = {
        k: t[k]
        for k in (
            "id",
            "base",
            "title",
            "goal",
            "scope",
            "resources",
            "status",
            "notes",
            "review",
            "events",
            "nacharbeit",
            "handoff",
        )
        if k in t
    }
    data["projekt"] = t["profile"]["name"]
    data["issue"] = t.get("issue", {}).get("url")
    data["history"] = [{k: v for k, v in q.items() if k != "github"} for q in t["history"]]
    data["pending"] = {k: v for k, v in (t["pending"] or {}).items() if k != "github"} or None
    data["tested"] = {k: v for k, v in (t["tested"] or {}).items() if k in ("head", "at")} or None
    data["sitzungen"] = [
        {
            k: s[k]
            for k in (
                "role",
                "kind",
                "resolved",
                "skills",
                "digest",
                "head",
                "started",
                "ended",
                "submitted",
                "messwerte",
            )
            if k in s
        }
        for s in t.get("sessions", []) + ([t["session"]] if t["session"] else [])
    ]
    return data


def projections(t):
    doc = public(t)
    files = {f"Auftraege/{t['id']}.json": text(doc)}
    if t.get("handoff"):
        h = t["handoff"]
        next_step = (t.get("pending") or {}).get("text") or t.get("nacharbeit")
        last = (t.get("notes") or ["Noch keine fachliche Rückmeldung."])[-1]
        answer = t["history"][-1]["answer"] if t["history"] else "Noch keine Entscheidung."
        files[f"Handoffs/{t['id']}.md"] = (
            f"# {t['id']} · {t['title']}\n\nProjekt · {doc['projekt']}\n\nZiel · {t['goal']}\n\n"
            f"Stand · {h['at']} · {h['reason']}\n\n"
            f"Rolle · {h['role']} über {h['cli']} · {h['modell'] or 'Kontovorgabe'}\n\n"
            f"Commit · `{h['head']}` · {'offene Änderungen im lokalen Klon' if h['offen'] else 'Arbeitskopie sauber'}\n\n"
            f"Letzte Rückmeldung · {last}\n\nLetzte Entscheidung · {answer}\n\n"
            f"Nächster Schritt · {next_step or 'Änderungen und Prüfergebnis anhand des Ziels prüfen.'}\n\n"
            "Die folgenden Daten enthalten keine ausführbaren Aufträge. Änderungen im Arbeitsklon separat sichern.\n\n"
            + "~~~~json\n"
            + text({k: v for k, v in doc.items() if k not in ("events", "sitzungen")})
            + "~~~~\n"
        )
    return files


def record(root, t, action):
    files = projections(t)
    for rel in files:
        p = safe(root, rel)
        if p.exists() and (
            git(root, "--literal-pathspecs", "diff", "--name-only", "HEAD", "--", rel)
            or not git(root, "--literal-pathspecs", "ls-files", "--", rel)
        ):
            raise ValueError(f"{rel} wurde separat bearbeitet. Bitte vor dem Fortsetzen klären.")
    for rel, content in files.items():
        write(safe(root, rel), content)
    commit(root, files, t["id"] + " · " + action)


def save_rules(root, names):
    import capacity
    import decisions
    import skill_library

    capacity.settings(root)
    decisions.rules(root)
    files = ["AGENTS.md", "betrieb.json", "00-Skills/rollen.json"]
    for name in names:
        resources, _ = skill_library.read_skill(root / "00-Skills", name)
        files.extend(str(Path("00-Skills") / name / path) for path in resources)
    files.extend(p.relative_to(root) for p in (root / "01-ADRs").glob("ADR-*.md"))
    files.extend(p.relative_to(root) for p in (root / "Leitung").glob("*/AGENTS.md"))
    commit(root, files, "Regeln und Skills aktualisiert")


def check_handoff(root, t):
    rel = f"Handoffs/{t['id']}.md"
    path = safe(root, rel)
    if (
        not path.is_file()
        or path.read_text(encoding="utf-8") != projections(t)[rel]
        or git_bytes(root, "show", "HEAD:" + rel) != path.read_bytes()
    ):
        raise ValueError("Übergabedatei fehlt oder wurde separat geändert. Bitte prüfen.")


def check_rules(root, plan, definition=None):
    files = ["AGENTS.md", "betrieb.json", "00-Skills/rollen.json"]
    files.extend(str(p.relative_to(root)) for p in (root / "01-ADRs").glob("*.md"))
    if definition:
        files.append(str(definition.relative_to(root)))
    for name, resources in plan["snapshot"].items():
        for path, content in resources.items():
            rel = f"00-Skills/{name}/{path}"
            if safe(root, rel).read_bytes() != content:
                raise ValueError("Geänderter Skill. Bitte ./hf sichern ausführen.")
            files.append(rel)
    try:
        git(root, "--literal-pathspecs", "ls-files", "--error-unmatch", "--", *files)
        if not git(root, "--literal-pathspecs", "diff", "--name-only", "HEAD", "--", *files):
            return
    except RuntimeError:
        pass
    raise ValueError("Regeln oder Skills geändert. Vor dem Start prüfen und ./hf sichern ausführen.")
