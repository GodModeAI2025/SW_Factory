"""Abgleich einzelner Herdr-Meldungen bei Zeilenumbruch oder OpenCode-Seitenleiste."""

import re
from pathlib import Path

import activity
import ledger


def valid(line, channel):
    if not line.isprintable() or not re.fullmatch(r"[a-f0-9]{16}", channel):
        return False
    return bool(
        re.fullmatch(
            rf"(?:HF_OUT {channel} (?:FRAGE|HANDOFF|WERKZEUG|ADR|FERTIG) .{{1,1800}}|HF_PLAN {channel} [1-9][0-9]{{0,7}} .{{1,2048}}) HF_ENDE",
            line,
        )
    )


class Capture:
    """Hold bounded assistant text in memory until a successful end event."""

    def __init__(self, folder, channel):
        self.folder = folder
        self.channel = channel
        self.text = ""
        self.complete = False
        self.observer = activity.Observer()

    def append(self, value):
        if not isinstance(value, str) or len(self.text) + len(value) > 16384:
            self.text = None
        else:
            self.text += value

    def event(self, data):
        self.observer.event(data)
        if self.text is None or self.complete:
            return
        kind = data.get("type")
        delta = data.get("delta")
        if kind == "content_block_delta" and isinstance(delta, dict) and delta.get("type") == "text_delta":
            self.append(delta.get("text"))
        elif kind == "message_stop":
            self.complete = True
        elif kind == "response.output_text.delta":
            self.append(delta)
        elif kind == "response.completed":
            response = data.get("response")
            if not self.text and isinstance(response, dict) and isinstance(response.get("output"), list):
                for item in response["output"]:
                    if not isinstance(item, dict) or item.get("type") != "message" or item.get("role") != "assistant":
                        continue
                    for part in item.get("content") or []:
                        if isinstance(part, dict) and part.get("type") == "output_text" and self.text is not None:
                            self.append(part.get("text"))
            self.complete = True
        elif isinstance(data.get("choices"), list) and len(data["choices"]) == 1:
            choice = data["choices"][0]
            if isinstance(choice, dict):
                msg = choice.get("delta", choice.get("message"))
                if isinstance(msg, dict) and msg.get("role", "assistant") == "assistant":
                    self.append(msg.get("content") or "")
                self.complete = choice.get("finish_reason") == "stop"

    def save(self):
        self.observer.save(self.folder, self.channel, self.text)
        if self.complete and self.text:
            matches = [line.strip() for line in self.text.split("\n") if valid(line.strip(), self.channel)]
            if len(matches) == 1:
                ledger.write(self.folder / "protokoll.txt", matches[0])


def displayed(rows, original):
    """Match literal text. Only a line boundary may consume spaces or split a word."""
    rest = original
    for row in rows:
        row = row.strip()
        if not row:
            return False
        if not rest.startswith(row):
            # A second column is separated from the message by a visible gap.
            gaps = [m.start() for m in re.finditer(r"[ \t]{2,}", row)]
            row = next((row[:i] for i in reversed(gaps) if rest.startswith(row[:i])), "")
            if not row:
                return False
        rest = rest[len(row) :].lstrip(" ")
        if not rest:
            return True
    return False


def reconcile(session, text):
    """Only restore messages actually read from the matching, ready Herdr pane."""
    if not session.get("runner") or not session.get("channel"):
        return text
    file = Path(session["runner"]) / "protokoll.txt"
    if not file.exists():
        return text
    if not file.is_file() or file.resolve() != file or file.stat().st_size > 10000:
        return ""
    original = file.read_text(encoding="utf-8").strip()
    if not valid(original, session["channel"]):
        return ""
    rows = text.splitlines()
    prefix = " ".join(original.split(" ")[:2]) + " "
    starts = []
    for index, row in enumerate(rows):
        candidate = row.lstrip(" \t│•●")
        if not candidate.startswith(prefix):
            continue
        if prefix.startswith("HF_PLAN "):
            number = candidate[len(prefix) :].partition(" ")[0]
            if re.fullmatch(r"[1-9][0-9]{0,7}", number) and int(number) <= session.get("processed", 0):
                continue
        rows[index] = candidate
        starts.append(index)
    if len(starts) > 1:
        raise RuntimeError("Mehrdeutige Meldung im Terminal. Keine Übernahme.")
    return original if starts and displayed(rows[starts[0] :], original) else ""
