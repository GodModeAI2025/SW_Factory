"""Fachlicher Stand aus bestätigten Antwortformaten. Keine Werkzeugtexte oder Eingabewerte speichern."""

import json
import re
from pathlib import Path

import ledger

LABELS = {
    "PLAN": "Arbeit planen",
    "LESEN": "Quelltext untersuchen",
    "CODE": "Änderung umsetzen",
    "TEST": "Tests ausführen",
    "REVIEW": "Änderungen prüfen",
    "DOKU": "Dokumentation bearbeiten",
    "BEFEHL": "Lokalen Befehl vorbereiten",
}
TOOLS = {
    "todowrite": "PLAN", "update_plan": "PLAN",
    "read": "LESEN", "read_file": "LESEN", "grep": "LESEN", "glob": "LESEN", "list_dir": "LESEN",
    "apply_patch": "CODE", "write": "CODE", "edit": "CODE",
    "exec_command": "BEFEHL", "bash": "BEFEHL", "shell": "BEFEHL",
}
SOURCES = ("Plan", "Werkzeugaufruf", "Rollenmeldung")


def checked(data):
    if not isinstance(data, dict) or data.get("quelle") not in SOURCES or data.get("taetigkeit") not in LABELS.values():
        return {}
    result = dict(quelle=data["quelle"], taetigkeit=data["taetigkeit"])
    if data["quelle"] != "Werkzeugaufruf" or "gesamt" in data:
        step, count, done = (data.get(key) for key in ("schritt", "gesamt", "erledigt"))
        if not (all(type(v) is int for v in (step, count, done)) and 1 <= step <= count <= 100 and 0 <= done <= count):
            return {}
        result.update(schritt=step, gesamt=count, erledigt=done)
    return result


def read(session):
    if not session.get("runner") or session.get("ended"):
        return checked(session.get("fortschritt"))
    try:
        path = Path(session["runner"]) / "fortschritt.json"
        if path == path.resolve() and path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size <= 1024:
            return checked(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def plan(data):
    items = data.get("plan", data.get("todos")) if isinstance(data, dict) else None
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        return {}
    states = [item.get("status") if isinstance(item, dict) else None for item in items]
    if any(v not in ("pending", "in_progress", "completed") for v in states) or states.count("in_progress") > 1:
        return {}
    current = "in_progress" if "in_progress" in states else "pending"
    step = states.index(current) + 1 if current in states else len(states)
    return dict(schritt=step, gesamt=len(items), erledigt=states.count("completed"))


class Observer:
    def __init__(self):
        self.tool = None
        self.counts = {}
        self.parts = {}
        self.complete = False

    def record(self, name, args):
        if not isinstance(name, str) or name.lower() not in TOOLS:
            return
        self.tool = TOOLS[name.lower()]
        if self.tool == "PLAN":
            if isinstance(args, str) and len(args) <= 16384:
                args = json.loads(args)
            self.counts = plan(args)

    def event(self, data):
        if self.complete:
            return
        kind = data.get("type")
        idx = data.get("index")
        try:
            if kind == "content_block_start":
                tool = data.get("content_block", {})
                if tool.get("type") == "tool_use" and type(idx) is int and len(self.parts) < 16:
                    self.parts[idx] = (tool.get("name"), "", tool.get("input"))
            elif kind == "content_block_delta" and idx in self.parts:
                part = data.get("delta", {}).get("partial_json")
                name, buf, args = self.parts[idx]
                if name in ("todowrite", "update_plan") and isinstance(part, str):
                    if len(buf) + len(part) > 16384:
                        del self.parts[idx]
                        return
                    self.parts[idx] = (name, buf + part, args)
            elif kind == "content_block_stop" and idx in self.parts:
                name, buf, args = self.parts.pop(idx)
                self.record(name, buf or args)
            elif kind == "message_stop":
                self.complete = True
            elif kind in ("response.output_item.done", "response.completed"):
                items = [data.get("item")] if kind.endswith("done") else data.get("response", {}).get("output", [])
                for item in items[:32]:
                    if isinstance(item, dict) and item.get("type") == "function_call":
                        self.record(item.get("name"), item.get("arguments"))
                self.complete = kind == "response.completed"
            elif isinstance(data.get("choices"), list) and len(data["choices"]) == 1:
                choice = data["choices"][0]
                msg = choice.get("message", choice.get("delta", {}))
                for call in msg.get("tool_calls", [])[:16]:
                    tool = call.get("function", {})
                    self.record(tool.get("name"), tool.get("arguments"))
                self.complete = choice.get("finish_reason") in ("stop", "tool_calls")
        except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
            return

    def save(self, folder, channel, text):
        if not self.complete or not isinstance(channel, str) or not re.fullmatch(r"[a-f0-9]{16}", channel):
            return
        rows = re.findall(r"(?m)^HF_SCHRITT " + channel + r" ([0-9]{1,3})/([0-9]{1,3}) ([A-Z]+) HF_ENDE$", text or "")
        if len(rows) == 1 and rows[0][2] in LABELS:
            step, count, kind = rows[0]
            data = dict(schritt=int(step), gesamt=int(count), erledigt=int(step) - 1,
                        quelle="Rollenmeldung", taetigkeit=LABELS[kind])
        elif self.tool:
            data = dict(quelle="Plan" if self.counts else "Werkzeugaufruf", taetigkeit=LABELS[self.tool], **self.counts)
            if not self.counts and (old := read(dict(runner=str(folder)))).get("gesamt"):
                data = old | data
        else:
            return
        if result := checked(data):
            file = ledger.safe(folder, "fortschritt.json")
            if read(dict(runner=str(folder))) != result:
                ledger.write(file, ledger.text(result))
