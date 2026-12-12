"""Optional GitHub.com adapter. Only publish() can create a comment."""

import json
import os
import re
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar

import github_reads

_LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")
_binding = ContextVar("github_account", default=None)


def _positive(value):
    return type(value) is int and value > 0


def _issue_path(repo, issue):
    if (
        not isinstance(repo, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+", repo)
        or repo.split("/")[1] in (".", "..")
        or not _positive(issue)
    ):
        raise ValueError("Erwartet werden Inhaber/Repository und eine positive Issue-Nummer.")
    return f"repos/{repo}/issues/{issue}"


def _target(repo, issue, key):
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", key):
        raise ValueError("Ungültige Fragekennung.")
    return _issue_path(repo, issue) + "/comments"


@contextmanager
def account(login: str):
    """Bind the named gh identity for this operation without switching accounts."""
    if not isinstance(login, str) or not _LOGIN.fullmatch(login):
        raise ValueError("Ungültiger GitHub-Login.")
    env = {
        k: v
        for k, v in os.environ.items()
        if k == "GH_CONFIG_DIR"
        or not k.startswith(("GH_", "GITHUB_", "DEBUG", "HF_", "OPENAI_", "ANTHROPIC_", "HERDR_"))
    }
    env.update(GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_TELEMETRY="false")
    try:
        token = (
            subprocess.run(
                ["gh", "auth", "token", "--hostname", "github.com", "--user", login],
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=30,
                check=True,
            )
            .stdout.decode("ascii")
            .rstrip("\r\n")
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise RuntimeError("GitHub CLI und Anmeldung für das Projektkonto prüfen.") from None
    if not token or not token.isprintable() or " " in token:
        raise RuntimeError("Ungültige Zugangsdaten für das GitHub-Projektkonto.")
    env["GH_TOKEN"] = token
    me = _request(env, "user")
    if (
        not isinstance(me, dict)
        or me.get("type") != "User"
        or not _positive(me.get("id"))
        or not isinstance(me.get("login"), str)
        or not _LOGIN.fullmatch(me["login"])
        or me["login"].lower() != login.lower()
    ):
        raise RuntimeError("Das GitHub-Konto passt nicht zum Projektprofil.")
    previous = _binding.set((env, me))
    try:
        yield
    finally:
        _binding.reset(previous)


def _api(path, *options, payload=None):
    bound = _binding.get()
    if bound is None:
        raise RuntimeError("GitHub-Kontobindung fehlt.")
    return _request(bound[0], path, *options, payload=payload)


def _request(env, path, *options, payload=None):
    window = github_reads.current.get()
    if window is not None and payload is None:
        return window.pages(env, path) if "--paginate" in options else window.one(env, path)
    cmd = ["gh", "api", "--hostname", "github.com", path, *options]
    if payload is not None:
        cmd.extend(["--method", "POST", "--input", "-"])
    try:
        result = subprocess.run(
            cmd,
            input=json.dumps(payload).encode() if payload is not None else b"",
            capture_output=True,
            timeout=40,
            check=True,
            env=env,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        # Never log CLI diagnostics, raw responses or the question.
        raise RuntimeError("GitHub-Aufruf fehlgeschlagen. Zugang, Ziel und Verbindung prüfen.") from None


def read_issue(repo: str, issue: int) -> dict:
    """Fetch one open issue. Preserve the Markdown body and original line endings."""
    path = _issue_path(repo, issue)
    item = _api(path, "--method", "GET")
    if (
        not isinstance(item, dict)
        or not _positive(item.get("number"))
        or item["number"] != issue
        or item.get("state") != "open"
        or "pull_request" in item
    ):
        raise RuntimeError("Es wird ein offenes Issue mit der angeforderten Nummer benötigt.")
    urls = {
        "html_url": f"https://github.com/{repo}/issues/{issue}",
        "url": f"https://api.github.com/{path}",
        "repository_url": f"https://api.github.com/repos/{repo}",
    }
    for field, expected in urls.items():
        if field != "html_url" and field not in item:
            continue
        url = item.get(field)
        if not isinstance(url, str) or not url.isascii() or url.lower() != expected.lower():
            raise RuntimeError("GitHub hat ein anderes Issue oder Repository zurückgegeben.")
    title = item.get("title")
    if not isinstance(title, str) or not title.strip() or not title.isprintable():
        raise RuntimeError("Der Titel muss aus einer einzelnen Textzeile bestehen.")
    body = "" if item.get("body") is None else item["body"]
    if (
        "body" not in item
        or not isinstance(body, str)
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]", body)
        or len(body.encode("utf-8")) > 65536
    ):
        raise RuntimeError("Der Issue-Text ist ungültig oder überschreitet 64 KiB.")
    return {"title": title, "body": body, "url": item["html_url"]}


def _check_comment(item, path):
    url = f"https://api.github.com/{path.removesuffix('/comments')}"
    if (
        not isinstance(item, dict)
        or not _positive(item.get("id"))
        or not isinstance(item.get("body"), str)
        or not isinstance(item.get("user"), (type(None), dict))
        or not isinstance(item.get("issue_url"), str)
        or not item["issue_url"].isascii()
        or item["issue_url"].lower() != url.lower()
    ):
        raise RuntimeError("Ungültiges Kommentarformat von GitHub.")


def _comments(path):
    pages = _api(path + "?per_page=100", "--paginate", "--slurp")
    if not isinstance(pages, list) or not pages or not all(isinstance(p, list) for p in pages):
        raise RuntimeError("GitHub hat keine gültige Seitenliste geliefert.")
    for page in pages:
        for comment in page:
            _check_comment(comment, path)
            yield comment


def _normalize(text):
    return text.replace("\r\n", "\n").strip()


def _thread(repo, issue, key, question):
    """Validate issue, sender and question together before writing or trusting replies."""
    path = _target(repo, issue, key)
    if not isinstance(question, str):
        raise ValueError("Fragetext fehlt.")
    question = _normalize(question)
    if not 1 <= len(question) <= 4000 or not question.replace("\n", "").isprintable():
        raise ValueError("Die Frage braucht 1 bis 4000 Zeichen ohne Steuerzeichen.")
    marker = f"<!-- herdr-factory {key} -->"
    body = f"{marker}\n**Rückfrage {key}**\n\n{question}\n\nBitte als eigene Zeile antworten. `/answer {key} Text`"
    read_issue(repo, issue)
    me = _binding.get()[1]
    found = None
    comments = list(_comments(path))
    for comment in comments:
        user = comment.get("user") or {}
        text = _normalize(comment["body"])
        if user.get("id") != me["id"] or text.partition("\n")[0] != marker:
            continue
        if user.get("type") != "User" or comment["body"].replace("\r\n", "\n") != body or found is not None:
            raise RuntimeError("Fragekennung mehrfach oder mit verändertem Text vorhanden. Issue prüfen.")
        found = comment["id"]
    return path, me, body, found, comments


def publish(repo: str, issue: int, key: str, question: str) -> int:
    """Reuse the authenticated account's exact question or publish it once."""
    path, me, body, found, _ = _thread(repo, issue, key, question)
    if found is not None:
        return found
    created = _api(path, payload={"body": body})
    _check_comment(created, path)
    user = created.get("user") or {}
    if user.get("id") != me["id"] or user.get("type") != "User" or created["body"].replace("\r\n", "\n") != body:
        raise RuntimeError("Veröffentlichung nicht eindeutig bestätigt. Issue vor Wiederholung prüfen.")
    return created["id"]


def read_answer(repo: str, issue: int, key: str, after: int, allowed: list[str], *, question: str) -> dict | None:
    """Read one unambiguous single-line reply newer than the question ID."""
    if not _positive(after):
        raise ValueError("Die Kommentar-ID der Frage fehlt.")
    if (
        not isinstance(allowed, list)
        or not allowed
        or not all(isinstance(a, str) and _LOGIN.fullmatch(a) for a in allowed)
    ):
        raise ValueError("Mindestens ein gültiger GitHub-Login ohne @ ist erforderlich.")
    users = {login.lower() for login in allowed}
    _, _, _, found, comments = _thread(repo, issue, key, question)
    if found != after:
        raise RuntimeError("Die ursprüngliche Frage fehlt oder gehört zu einem anderen Konto. Issue prüfen.")
    answer = None
    for comment in comments:
        user = comment.get("user") or {}
        login = user.get("login")
        if (
            comment["id"] <= after
            or user.get("type") != "User"
            or not isinstance(login, str)
            or not _LOGIN.fullmatch(login)
            or login.lower() not in users
        ):
            continue
        match = re.fullmatch(rf"/answer +{re.escape(key)} +(.+)", comment["body"].rstrip("\r\n"))
        if not match or not match[1].isprintable():
            continue
        text = match[1].strip()
        if not 1 <= len(text) <= 4000:
            continue
        if answer and answer["text"] != text:
            raise RuntimeError("Widersprüchliche Antworten. Bitte im Issue eindeutig klären.")
        if not answer or comment["id"] < answer["id"]:
            answer = {"id": comment["id"], "author": login, "text": text}
    return answer


def activity(repo, issue, previous=None):
    """Fingerprint every comment, but only expose short excerpts of changes."""
    import hashlib

    item = read_issue(repo, issue)
    state = {}
    excerpts = []
    for comment in _comments(_issue_path(repo, issue) + "/comments"):
        key = str(comment["id"])
        raw = json.dumps([comment["body"], comment.get("updated_at"), (comment.get("user") or {}).get("id")])
        state[key] = hashlib.sha256(raw.encode()).hexdigest()
        if previous is None or previous.get(key) != state[key]:
            excerpt = " ".join(comment["body"].split())[:420]
            excerpt = "".join(c for c in excerpt if c.isprintable())
            excerpts.append("#" + key + " " + excerpt)
    if previous:
        removed = sorted(set(previous) - set(state))
        if removed:
            excerpts.append(f"{len(removed)} Kommentar(e) entfernt")
    digest = hashlib.sha256(json.dumps([item, state], sort_keys=True).encode()).hexdigest()
    recent = excerpts[-5:] if previous is not None else excerpts[-1:]
    preview = " · ".join(recent) or "Issue oder Beschreibung prüfen"
    if previous is not None and len(excerpts) > 5:
        preview += f" · {len(excerpts) - 5} weitere Änderungen im Issue"
    return dict(fingerprint=digest, anzahl=len(state), stand=state, letzter_hinweis=preview)
