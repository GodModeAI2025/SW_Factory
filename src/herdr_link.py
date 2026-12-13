"""Launch one Herdr 0.9.1 agent. Submission does not imply completion."""

import json
import os
import re
import subprocess
from pathlib import Path

import protocol_lines
import budget
import session_runner as runner
from herdr_start import bind_agent


def _call(expected, *args):
    """Run once. Errors may contain the prompt or user data, so never echo them."""
    step = " ".join(args[:2])
    try:
        proc = subprocess.run(["herdr", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=45)
    except FileNotFoundError:
        raise RuntimeError("Herdr fehlt im Suchpfad.") from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError(f"Herdr {step} fehlgeschlagen. Zustand in Herdr prüfen.") from None
    if expected == "silent" and not proc.returncode and not proc.stdout.strip():
        return {}
    try:
        if expected == "text" and not proc.returncode:
            return proc.stdout.decode("utf-8")
        data = json.loads(proc.stderr if proc.returncode else proc.stdout)
    except (ValueError, RecursionError):
        raise RuntimeError(f"Herdr {step} lieferte kein gültiges JSON. Sitzung prüfen.") from None
    if not isinstance(data, dict) or proc.returncode or "error" in data:
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict) and err.get("code") in ("agent_blocked", "agent_not_ready"):
            raise RuntimeError("Herdr-Agent blockiert. Dialog im Terminal prüfen.")
        raise RuntimeError(f"Herdr {step} fehlgeschlagen. Sitzung prüfen.")
    result = data.get("result")
    if not isinstance(result, dict) or result.get("type") != expected:
        raise RuntimeError(f"Herdr {step} wurde nicht eindeutig bestätigt. Sitzung prüfen.")
    return result


def launch(
    cwd: Path,
    name: str,
    kind: str,
    prompt: str,
    model: str | None = None,
    on_pane=None,
    *,
    agent: str | None = None,
    skill_dir: Path | None = None,
    identity: dict | None = None,
    on_target=None,
    before_prompt=None,
    developer=False,
    meta=False,
    session_dir=None,
    role=None,
    channel=None,
    ticket=None,
) -> str:
    """Return the new pane ID only after one acknowledged prompt submission."""
    if os.getenv("HERDR_ENV") != "1" or not os.getenv("HERDR_PANE_ID", "").strip():
        raise RuntimeError("Start nur innerhalb einer aktiven Herdr-Sitzung möglich.")
    if not isinstance(cwd, Path) or not cwd.is_dir():
        raise ValueError("Das Arbeitsverzeichnis fehlt.")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name):
        raise ValueError("Ungültiger Herdr-Agentenname.")
    if kind not in ("opencode", "codex"):
        raise ValueError("Agent muss opencode oder codex sein.")
    if model is not None and (
        not isinstance(model, str) or not re.fullmatch(r"[^\s-]\S*", model) or not model.isprintable()
    ):
        raise ValueError("Ungültiger Modellname.")
    if not isinstance(prompt, str) or not prompt.strip() or re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", prompt):
        raise ValueError("Der Auftrag ist leer oder enthält Steuerzeichen.")
    if on_pane is not None and not callable(on_pane):
        raise ValueError("Ungültige Funktion zum Speichern der Pane-ID.")

    if (
        not isinstance(session_dir, Path)
        or session_dir.name != "session-" + name
        or session_dir.resolve() != session_dir
        or not session_dir.is_dir()
    ):
        raise ValueError("Eigener Sitzungsbereich fehlt.")
    if (
        role not in runner.guard.ROLES
        or role == "prueflauf"
        or developer != (role == "entwickler")
        or meta != (role == "meta")
        or (role in ("meta", "orchestrator") and kind != "opencode")
    ):
        raise ValueError("Unzulässige Rollenbindung.")
    options = ["--model", model] if model else []
    if kind == "codex":
        if agent is not None or skill_dir is not None:
            raise ValueError("Codex erwartet seine Skills direkt im Prüfklon.")
        options.extend(
            [
                "--no-daemon",
                "--sandbox",
                "workspace-write" if developer else "read-only",
                "--ask-for-approval",
                "never",
            ]
        )
    else:
        if agent not in ("plan", "build") or not model or not re.fullmatch(r"[^/]+/[^/].*", model):
            raise ValueError("OpenCode benötigt plan oder build und ein Modell im Format Anbieter/Modell.")
        if (
            not isinstance(skill_dir, Path)
            or skill_dir.is_symlink()
            or not (skill_dir / "skills").is_dir()
            or (skill_dir / "skills").is_symlink()
            or skill_dir != session_dir / "opencode"
        ):
            raise ValueError("Ein eigener OpenCode-Sitzungsordner mit skills/ ist erforderlich.")
        options.extend(["--agent", agent])
    if identity is not None:
        if not isinstance(identity, dict) or not all(
            isinstance(identity.get(key), str) and identity[key].isprintable() and identity[key].strip()
            for key in ("author", "email")
        ):
            raise ValueError("Unvollständige Git-Identität.")
    runner.preflight(kind, model, ticket)
    created = _call(
        "workspace_created",
        "workspace",
        "create",
        "--cwd",
        str(session_dir),
        "--label",
        name,
        "--focus" if meta else "--no-focus",
    )
    root = created.get("root_pane")
    pane = root.get("pane_id") if isinstance(root, dict) else None
    if (
        not isinstance(pane, str)
        or not re.fullmatch(r"w[0-9]+:p[0-9]+", pane)
        or pane == os.getenv("HERDR_PANE_ID")
        or not isinstance(root.get("terminal_id"), str)
        or not root["terminal_id"].strip()
    ):
        raise RuntimeError("Herdr hat keine eindeutige neue Pane mit Terminal-ID geliefert.")
    target = {"pane_id": pane, "terminal_id": root["terminal_id"], "name": name, "agent": kind}
    if on_target:
        on_target(pane, root["terminal_id"])
    if on_pane is not None:
        try:
            on_pane(pane)
        except Exception:
            raise RuntimeError("Pane-ID konnte nicht gesichert werden. Agent nicht gestartet.") from None
    cmd = runner.prepare(session_dir, cwd, target, role, options, identity, model, channel, ticket)
    _call("silent", "pane", "run", pane, cmd)
    runner.check(session_dir, target, options)
    bind_agent(target, cwd, session_dir, options)
    runner.check(session_dir, target, options, wait=0)
    if before_prompt:
        before_prompt()
    if ticket:
        budget.available(ticket)
    runner.check(session_dir, target, options, wait=0)
    receipt = _call("agent_prompted", "agent", "prompt", name, prompt).get("agent")
    if not isinstance(receipt, dict) or not target.items() <= receipt.items():
        raise RuntimeError("Empfänger unklar. Vor erneuter Übermittlung die Herdr-Sitzung prüfen.")
    return pane


def check_schema(data):
    """Check only the parts of Herdr's bundled response schema we use."""
    try:
        defs = data["schemas"]["success_response"]["$defs"]
        fields = {v["properties"]["type"]["const"]: set(v["required"]) for v in defs["ResponseResult"]["oneOf"]}
        if (
            type(data["protocol"]) is int
            and "root_pane" in fields["workspace_created"]
            and {"agent", "argv"} <= fields["agent_started"]
            and "agent" in fields["agent_prompted"]
            and "agent" in fields["agent_info"]
            and "read" in fields["pane_read"]
            and {"text", "pane_id"} <= set(defs["PaneReadResult"]["properties"])
            and {"pane_id", "terminal_id"} <= set(defs["PaneInfo"]["properties"])
            and {"pane_id", "terminal_id", "interactive_ready", "agent_status", "agent", "name"}
            <= set(defs["AgentInfo"]["properties"])
        ):
            return data["protocol"]
    except (TypeError, KeyError, ValueError):
        pass
    raise RuntimeError("Das installierte Herdr-Schema passt nicht zum Adapter.")


def protocol():
    try:
        raw = subprocess.check_output(
            ["herdr", "api", "schema", "--json"], stdin=subprocess.DEVNULL, timeout=10, stderr=subprocess.DEVNULL
        )
        return check_schema(json.loads(raw))
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError("Herdr-Schema ist nicht verfügbar.") from None


def _matches(s, info):
    return (
        isinstance(info, dict)
        and bool(s.get("terminal"))
        and bool(s.get("pane"))
        and info.get("terminal_id") == s["terminal"]
        and info.get("pane_id") == s["pane"]
        and info.get("agent") == s["kind"]
        and info.get("name") == s["name"]
    )


def inspect(s):
    if os.getenv("HERDR_ENV") != "1" or not os.getenv("HERDR_PANE_ID", "").strip():
        raise RuntimeError("Herdr-Terminal erforderlich.")
    if not s.get("submitted") or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", s["name"]):
        raise RuntimeError("Unbestätigte Sitzung. Pane prüfen.")
    if s.get("runner"):
        folder = Path(s["runner"])
        if (
            folder.name != "session-" + s["name"]
            or not folder.is_dir()
            or folder.resolve() != folder
            or not (folder / "bereit.json").is_file()
            or any((folder / f).exists() for f in ("beendet", "stopp"))
        ):
            raise RuntimeError("Geschützter Prozess nicht mehr bereit. Sitzung prüfen.")
    info = _call("agent_info", "agent", "get", s["name"]).get("agent")
    if not _matches(s, info):
        raise RuntimeError("Name, CLI, Pane oder Terminal stimmt nicht mehr. Keine Übermittlung.")
    return info


def ready(info):
    return info.get("agent_status") in ("idle", "done") and info.get("interactive_ready") is True


def follow(s, prompt, *, working=False):
    budget.check_session(s)
    if not prompt.strip() or len(prompt.encode()) >= 60000 or re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", prompt):
        raise ValueError("Unzulässige oder zu lange Meldung.")
    info = inspect(s)
    if not (ready(info) or working and info.get("agent_status") == "working"):
        raise RuntimeError("Empfänger noch nicht bereit. Meldung zurückgestellt.")
    receipt = _call("agent_prompted", "agent", "prompt", s["name"], prompt).get("agent")
    if not _matches(s, receipt):
        raise RuntimeError("Empfang nicht bestätigt. Vor Wiederholung prüfen.")


def terminal_text(s, lines):
    """The CLI prints terminal text. Check the named agent on both sides of the pane read."""
    if not ready(inspect(s)):
        return ""
    text = _call(
        "text", "agent", "read", s["pane"], "--source", "recent-unwrapped", "--lines", str(lines), "--format", "text"
    )
    if not isinstance(text, str) or not ready(inspect(s)):
        raise RuntimeError("Sitzungswechsel während der Rückmeldung.")
    return protocol_lines.reconcile(s, text)


def report(s):
    """Only take a complete, channel-specific marker from the current idle terminal."""
    text = terminal_text(s, 100)
    found = re.findall(
        r"(?m)^[ \t│•●]*HF_OUT "
        + re.escape(s["channel"])
        + r" (FRAGE|HANDOFF|WERKZEUG|ADR|FERTIG) ([^\r\n]{1,1800}?) HF_ENDE[ \t│]*$",
        text,
    )
    if len(found) > 1:
        raise RuntimeError("Mehrdeutige Abschlussmeldung.")
    return found[0] if found else None
