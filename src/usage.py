"""Read only numerical usage. Never export messages, tokens used to sign in or terminal logs."""

import json
import math
import os
import re
import selectors
import subprocess as sp
import time
from pathlib import Path


def quota(result, now):
    if not isinstance(result, dict):
        return None
    buckets = result.get("rateLimitsByLimitId") or {}
    if not isinstance(buckets, dict):
        return None
    limits = buckets.get("codex") if buckets else result.get("rateLimits")
    if not isinstance(limits, dict) or limits.get("limitId") not in (None, "codex"):
        return None
    if limits.get("rateLimitReachedType"):
        return dict(verbraucht=100, reset=None, fenster="erreicht", quelle="aktuelles Codex-Konto")
    entries = []
    for field in ("primary", "secondary"):
        slot = limits.get(field)
        if not isinstance(slot, dict):
            continue
        pct = slot.get("usedPercent")
        reset = slot.get("resetsAt")
        if type(pct) in (float, int) and 0 <= pct <= 100 and (reset is None or type(reset) is int and reset > now):
            entries.append(dict(verbraucht=pct, reset=reset, fenster=field, quelle="aktuelles Codex-Konto"))
    return max(entries, key=lambda x: x["verbraucht"], default=None)


def rpc(folder, thread=None):
    """Use only the official read endpoint. No thread, reset, login or model turn."""
    try:
        proc = sp.Popen(
            ["codex", "app-server", "--listen", "stdio://"],
            cwd=folder,
            stdin=sp.PIPE,
            stdout=sp.PIPE,
            stderr=sp.DEVNULL,
            bufsize=0,
        )
        try:

            def send(data):
                proc.stdin.write((json.dumps(data) + "\n").encode())

            send(
                dict(
                    method="initialize",
                    id=1,
                    params={"clientInfo": {"name": "herdr_factory", "title": "Herdr Factory", "version": "4"}},
                )
            )
            deadline = time.monotonic() + 15
            buffer = b""
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while time.monotonic() < deadline and selector.select(max(0, deadline - time.monotonic())):
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk or len(buffer) + len(chunk) > 1048576:
                        return None
                    buffer += chunk
                    while b"\n" in buffer:
                        raw, buffer = buffer.split(b"\n", 1)
                        msg = json.loads(raw)
                        if msg.get("id") == 1:
                            if "error" in msg:
                                return None
                            send({"method": "initialized"})
                            if thread:
                                send({"method": "account/usage/read", "params": {"threadId": thread}, "id": 2})
                            else:
                                send({"method": "account/rateLimits/read", "id": 2})
                        if msg.get("id") == 2:
                            return msg.get("result")
        finally:
            proc.stdin.close()
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    except (OSError, ValueError, TypeError, AttributeError, sp.SubprocessError):
        return None


def codex_quota(folder):
    return quota(rpc(folder), time.time())


def db_path(folder):
    raw = sp.check_output(
        ["opencode", "db", "path", "--pure"],
        cwd=folder,
        env=dict(
            os.environ,
            OPENCODE_DISABLE_AUTOUPDATE="1",
            OPENCODE_DISABLE_MODELS_FETCH="1",
            OPENCODE_DISABLE_PROJECT_CONFIG="1",
            DO_NOT_TRACK="1",
        ),
        stdin=sp.DEVNULL,
        stderr=sp.DEVNULL,
        timeout=8,
        text=True,
    )
    path = Path(raw.strip())
    if not path.is_absolute() or not path.is_file() or path.is_symlink():
        raise ValueError("Keine eindeutige Statistikquelle.")
    return path


def opencode_numbers(s, ref):
    import sqlite3
    from contextlib import closing

    folder = Path(s["cwd"]).resolve(strict=True)
    path = db_path(folder)
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            row = db.execute(
                """SELECT tokens_input,tokens_output,tokens_cache_read,tokens_cache_write,
                             tokens_reasoning,cost FROM session WHERE id=? AND directory=?""",
                (ref, str(folder)),
            ).fetchone()
        if row:
            names = ["input_tokens", "output_tokens", "cache_read", "cache_write", "reasoning_tokens", "cost"]
            return {k: v for k, v in zip(names, row) if type(v) in (float, int) and math.isfinite(v) and v >= 0}
    except sqlite3.Error:
        pass
    return {}


def read(s, info, query=False):
    if s.get("runner"):
        import meter

        try:
            return meter.read(s)
        except (ValueError, TypeError, AttributeError, OSError, RecursionError):
            return {}
    ref = info.get("agent_session") or {}
    if (
        not isinstance(ref, dict)
        or ref.get("agent") != s["kind"]
        or ref.get("kind") != "id"
        or not isinstance(ref.get("value"), str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", ref["value"])
    ):
        return {}
    key = ref["value"]
    try:
        if s["kind"] == "opencode":
            return opencode_numbers(s, key)
        if query and s["kind"] == "codex":
            response = rpc(s["cwd"], key)
            item = (response or {}).get("threadUsage") or {}
            if item.get("threadId") == key and isinstance(item.get("groups"), list):
                result = {}
                for raw, name in (
                    ("inputTokens", "input_tokens"),
                    ("outputTokens", "output_tokens"),
                    ("cachedInputTokens", "cached_tokens"),
                    ("totalTokens", "total_tokens"),
                ):
                    values = [part.get(raw) for part in item["groups"]]
                    if values and all(type(v) is int and v >= 0 for v in values):
                        result[name] = sum(values)
                return result
    except (OSError, ValueError, TypeError, ImportError, AttributeError, sp.SubprocessError):
        pass
    return {}
