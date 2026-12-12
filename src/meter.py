"""Count only numeric measurements from this session's own model responses."""

import json
import threading
from pathlib import Path

import ledger

FIELDS = {
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "cache_read",
    "cache_write",
    "cached_tokens",
    "reasoning_tokens",
}


def read(session):
    file = Path(session["runner"]) / "zahlen.json"
    if not file.is_file() or file.resolve() != file:
        return {}
    values = json.loads(file.read_text(encoding="utf-8"))
    return {
        k: v for k, v in values.items()
        if k in FIELDS | {"anfragen", "limit_prozent", "anbieter_stopp"} and type(v) is int and v >= 0
    }


def billing_stop(provider, response):
    """Match documented billing errors without logging the response or treating every 429 as a spend limit."""
    if provider not in ("anthropic", "openai") or response.status not in (400, 402, 429):
        return False
    if response.status == 402:
        return True
    try:
        error = json.loads(response.read(16384))["error"]
        if provider == "anthropic":
            if response.status == 429:
                details = error.get("details")
                return (error.get("type") == "rate_limit_error" and isinstance(details, dict)
                        and details.get("error_code") == "enforced_spend_limit_reached")
            return (response.status == 400 and error["type"] == "invalid_request_error"
                    and error["message"].startswith(("You have reached your specified API usage limits",
                                                     "You have reached your specified workspace API usage limits")))
        return response.status == 429 and error.get("code") in (
            "organization_usage_limit_exceeded", "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
            "api_key_spend_limit_exceeded", "credit_balance_exhausted", "insufficient_quota"
        )
    except (OSError, KeyError, TypeError, ValueError, AttributeError, RecursionError):
        return False


def remaining(status, headers):
    if status == 429:
        return 100
    used = []
    for group in ("requests", "tokens", "input-tokens", "output-tokens"):
        for prefix, suffix in [("x-ratelimit-", "-" + group), ("anthropic-ratelimit-" + group + "-", "")]:
            try:
                limit = int(headers.get(prefix + "limit" + suffix))
                left = int(headers.get(prefix + "remaining" + suffix))
                if 0 <= left <= limit and limit > 0:
                    used.append(100 * (limit - left) // limit)
            except (TypeError, ValueError):
                continue
    return max(used, default=None)


class Counter:
    def __init__(self, folder):
        self.path = folder / "zahlen.json"
        self.lock = threading.Lock()
        self.totals = {"anfragen": 0}
        self.blocked = threading.Event()

    def add(self, values, status, headers):
        with self.lock:
            self.totals["anfragen"] += 1
            for key, number in values.items():
                self.totals[key] = self.totals.get(key, 0) + number
            rate = None if self.blocked.is_set() else remaining(status, headers)
            if self.blocked.is_set():
                self.totals["anbieter_stopp"] = 1
            self.totals.pop("limit_prozent", None)
            if rate is not None:
                self.totals["limit_prozent"] = rate
            ledger.write(self.path, ledger.text(self.totals))


class Part:
    def __init__(self, counter, capture=None):
        self.capture = capture
        self.counter = counter
        self.buf = b""
        self.figures = {}

    def item(self, line):
        try:
            event = json.loads(line.removeprefix(b"data:").strip())
            if not isinstance(event, dict):
                return
            if self.capture:
                self.capture.event(event)
            for point in (event, event.get("response"), event.get("message")):
                if not isinstance(point, dict) or not isinstance(point.get("usage"), dict):
                    continue
                data = point["usage"]
                names = {
                    "prompt_tokens": "input_tokens",
                    "completion_tokens": "output_tokens",
                    "cache_read_input_tokens": "cache_read",
                    "cache_creation_input_tokens": "cache_write",
                }
                for group in (data, data.get("input_tokens_details"), data.get("output_tokens_details")):
                    if not isinstance(group, dict):
                        continue
                    for k, v in group.items():
                        key = names.get(k, k)
                        if key in FIELDS and type(v) is int and 0 <= v < 10**15:
                            self.figures[key] = v
        except (ValueError, TypeError, RecursionError):
            pass

    def feed(self, part):
        lines = (self.buf + part).split(b"\n")
        tail = lines.pop()
        self.buf = tail if len(tail) <= 262144 else b""
        for raw in lines:
            if raw.startswith((b"data:", b"{")):
                self.item(raw)

    def end(self, status, headers):
        if self.buf:
            self.item(self.buf)
        if self.capture and status == 200:
            self.capture.save()
        if self.counter:
            self.counter.add(self.figures, status, headers)
