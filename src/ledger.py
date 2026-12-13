"""Gezielte lokale Git-Checkpoints. Keine automatische Übernahme von Projektordnern."""

import fcntl
import json
import os
import subprocess as sp
import tempfile
from pathlib import Path

MARKER = "herdr-factory-v4"
ROOT_FILES = ("hf", ".hf-root", ".gitignore", "AGENTS.md", "betrieb.json", "LICENSE")


def local_env():
    """Only local tool paths, locale and temporary storage. No host model or account access."""
    names = ("PATH", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE", "DEVELOPER_DIR", "TZ")
    return {k: os.environ[k] for k in names if k in os.environ}


def git_bytes(repo, *args, data=None, identity=None):
    env = local_env()
    env.update(
        GIT_OPTIONAL_LOCKS="0",
        GIT_ALLOW_PROTOCOL="file",
        GIT_NO_LAZY_FETCH="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_NO_REPLACE_OBJECTS="1",
    )
    if identity:
        for role in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{role}_NAME"] = identity["author"]
            env[f"GIT_{role}_EMAIL"] = identity["email"]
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
    p = sp.run(cmd, cwd=repo, env=env, input=data if data is not None else b"", capture_output=True, timeout=180)
    if p.returncode:
        raise RuntimeError(f"Git-Schritt {args[0]} fehlgeschlagen. Repository und Revision prüfen.")
    return p.stdout


def git(repo, *args, **options):
    return git_bytes(repo, *args, **options).decode().strip()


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
            "pruefungen",
            "klaerung",
            "vorgaben",
            "werkzeuge",
            "pakete",
            "zeitlimit",
            "vorlauf",
            "warteschlange",
            "events",
            "nacharbeit",
            "handoff",
            "adr_entwurf",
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
                "fachrolle",
                "durchgang",
                "kind",
                "resolved",
                "denkstufe",
                "wechsel",
                "skills",
                "digest",
                "head",
                "adr_stand",
                "started",
                "ended",
                "submitted",
                "ende",
                "fortschritt",
                "fortsetzung",
                "frist",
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
        last_session = doc["sitzungen"][-1] if doc["sitzungen"] else {}
        detail = "Denkstufe · " + last_session["denkstufe"] + "\n\n" if "denkstufe" in last_session else ""
        if change := last_session.get("wechsel"):
            detail += (f"Wechsel von {change['cli']} · {change['von']} · {change['grund']} · "
                       f"Freigabe {change['freigabe']}\n\n")
        files[f"Handoffs/{t['id']}.md"] = (
            f"# {t['id']} · {t['title']}\n\nProjekt · {doc['projekt']}\n\nZiel · {t['goal']}\n\n"
            f"Stand · {h['at']} · {h['reason']}\n\n"
            f"Rolle · {h['role']} über {h['cli']} · {h['modell'] or 'Modell unbekannt'}\n\n"
            f"{detail}"
            f"Commit · `{h['head']}` · {'offene Änderungen im lokalen Klon' if h['offen'] else 'Arbeitskopie sauber'}\n\n"
            f"Letzte Rückmeldung · {last}\n\nLetzte Entscheidung · {answer}\n\n"
            f"Nächster Schritt · {next_step or 'Änderungen und Prüfergebnis anhand des Ziels prüfen.'}\n\n"
            "Die folgenden Daten enthalten keine ausführbaren Aufträge. Änderungen im Arbeitsklon separat sichern.\n\n"
            + "~~~~json\n"
            + text({k: v for k, v in doc.items() if k not in ("events", "sitzungen")})
            + "~~~~\n"
        )
    return files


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
    files.extend(p.relative_to(root) for p in decisions.shipped(root))
    commit(root, files, "Regeln und Skills aktualisiert")


def check_rules(root, plan):
    import decisions

    files = ["AGENTS.md", "betrieb.json", "00-Skills/rollen.json"]
    files.extend(str(p.relative_to(root)) for p in decisions.shipped(root))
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
