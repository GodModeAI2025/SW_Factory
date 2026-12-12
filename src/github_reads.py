"""Authenticated conditional reads. In memory only, scoped to one running desk."""

import hashlib
import json
import re
import subprocess as sp
import time
from contextlib import contextmanager
from contextvars import ContextVar
from email.parser import BytesParser

current = ContextVar("issue_window", default=None)
LIMIT = 128


def response(output):
    headers, sep, body = output.replace(b"\r\n", b"\n").partition(b"\n\n")
    status, _, fields = headers.partition(b"\n")
    match = re.fullmatch(rb"HTTP/[0-9.]+ ([0-9]{3})(?: .*)?", status)
    if not match or not sep:
        raise RuntimeError("Unvollständige GitHub-Antwort.")
    return int(match[1]), BytesParser().parsebytes(fields + b"\n\n"), body


def seconds(headers, key):
    value = headers.get(key, "")
    return int(value) if re.fullmatch(r"[0-9]{1,12}", value) else 0


class Window:
    def __init__(self):
        self.items = {}
        self.rest = {}

    @contextmanager
    def cycle(self):
        token = current.set(self)
        self.live = {}
        try:
            yield
        finally:
            self.live.clear()
            current.reset(token)

    def one(self, env, path):
        return self.fetch(env, path)[0]

    def pages(self, env, path):
        result = []
        for number in range(1, 101):
            url = path if number == 1 else path + f"&page={number}"
            rows, more = self.fetch(env, url)
            if not isinstance(rows, list):
                raise RuntimeError("Unklare Kommentarseite.")
            result.append(rows)
            if not more:
                return result
        raise RuntimeError("Sehr große Diskussion bitte im Issue prüfen.")

    def fetch(self, env, path):
        account = hashlib.sha256(env["GH_TOKEN"].encode()).digest()
        key = (account, path)
        if key in self.live:
            return self.live[key]
        now = time.time()
        previous = self.items.get(key)
        if now < self.rest.get(account, 0) or (previous and previous[2] > now):
            raise RuntimeError("GitHub hat eine Wartezeit vorgegeben. Noch keine neue Entscheidung.")
        args = ["gh", "api", "--hostname", "github.com", path, "--method", "GET", "--include"]
        if previous and previous[0]:
            args += ["-H", "If-None-Match: " + previous[0]]
        try:
            proc = sp.run(args, env=env, capture_output=True, stdin=sp.DEVNULL, timeout=40)
            status, headers, raw = response(proc.stdout)
            if status in (403, 429) or seconds(headers, "Retry-After"):
                self.rest[account] = max(
                    now + max(60, seconds(headers, "Retry-After")),
                    seconds(headers, "X-RateLimit-Reset") if headers.get("X-RateLimit-Remaining") == "0" else 0,
                )
                raise RuntimeError("GitHub-Zugriff begrenzt. Konto und Wartezeit prüfen.")
            tag = headers.get("ETag", "")
            if status == 304 and previous and previous[0]:
                tag, record, _ = previous
            elif status == 200 and proc.returncode == 0:
                record = json.loads(raw), bool(re.search(r'rel="next"', headers.get("Link", "")))
            else:
                raise RuntimeError("GitHub hat den aktuellen Stand nicht bestätigt.")
        except (OSError, ValueError, TypeError, sp.SubprocessError, RecursionError):
            raise RuntimeError("GitHub-Abfrage nicht bestätigt.") from None
        if not re.fullmatch(r'(?:W/)?"[A-Za-z0-9_./:+-]{1,180}"', tag):
            tag = ""
        if key not in self.items and len(self.items) >= LIMIT:
            self.items.pop(next(iter(self.items)))
        self.items[key] = (tag, record, now + seconds(headers, "X-Poll-Interval"))
        self.live[key] = record
        return record
