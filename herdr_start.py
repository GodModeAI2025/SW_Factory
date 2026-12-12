"""Herdr-Bindung vor der ersten Nachricht. Nur der eingeschränkte Codex-Start ist vorgesehen."""

import time

import session_runner as runner


def restricted(screen, cwd):
    # Codex 0.160.1, new private profile. Any other wording or target requires human inspection.
    rows = [row.strip() for row in screen.splitlines() if row.strip()]
    if not rows or rows[0] != "Folder access":
        return False
    path = str(cwd)
    index = 1
    while path and index < len(rows):
        if not path.startswith(rows[index]):
            return False
        path = path[len(rows[index]) :].lstrip(" ")
        index += 1
    if path:
        return False
    head = """Config, hooks, and exec policies from untrusted folders stay disabled.
    Trusted project folders can still contribute settings. Skills still load,
    and tools follow your permission settings. Opening will not change saved trust."""
    choice = "1. Open restricted 2. Quit enter continue · esc quit"
    visible = " ".join(" ".join(rows[index:]).split())
    return any(visible == " ".join((head + " " + marker + " " + choice).split()) for marker in ("›", "❯"))


def bind_agent(target, cwd, folder, options):
    from herdr_link import _call, ready

    pane = target["pane_id"]

    def identity():
        return _call("agent_info", "agent", "get", pane).get("agent")

    def visible():
        return _call("text", "agent", "read", pane, "--source", "visible", "--format", "text")

    sent = False
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            info = identity()
        except RuntimeError:
            info = None
        if isinstance(info, dict):
            if (
                any(info.get(k) != target[k] for k in ("pane_id", "terminal_id"))
                or info.get("agent") not in (None, target["agent"])
                or info.get("name") not in (None, "", target["name"])
            ):
                raise RuntimeError("Anderer Prozess, Name oder anderes Terminal.")
            if target["agent"] == info.get("agent") == "codex":
                screen = visible()
                if restricted(screen, cwd):
                    if not sent:
                        current = identity()
                        if (
                            "--no-daemon" not in options
                            or not isinstance(current, dict)
                            or any(current.get(k) != info.get(k) for k in target)
                            or visible() != screen
                        ):
                            raise RuntimeError("Codex-Startdialog hat gewechselt. Keine Eingabe.")
                        runner.check(folder, target, options, wait=0)
                        _call("ok", "agent", "send-keys", pane, "enter")
                        sent = True
                    time.sleep(0.25)
                    continue
                if any(
                    marker in screen
                    for marker in ("Folder access", "Trust and continue", "Open restricted", "Trust this folder?")
                ):
                    raise RuntimeError("Unbekannter Ordnerdialog. Ohne Freigabe angehalten.")
            if info.get("agent_status") == "blocked":
                raise RuntimeError("Agent blockiert. Dialog im Terminal prüfen.")
            if info.get("agent") == target["agent"] and ready(info):
                if not info.get("name"):
                    info = _call("agent_info", "agent", "rename", pane, target["name"]).get("agent")
                if isinstance(info, dict) and target.items() <= info.items() and ready(info):
                    return
                raise RuntimeError("Identität nicht bestätigt.")
        time.sleep(0.25)
    raise RuntimeError("Geschützter Agent nicht bereit. Kein Auftrag gesendet.")
