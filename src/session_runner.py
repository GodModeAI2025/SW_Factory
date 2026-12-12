"""One private Herdr terminal, one guarded command and a model-only loopback endpoint."""

import json
import os
import shlex
import shutil
import signal
import subprocess as sp
import sys
import threading
import time
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import budget
import ledger
import model_bridge as mb
import process_guard as guard
from jobs import SLOTS, require


def doctor(main, project):
    tools = diagnosis(main, project)
    for program in ("git", "herdr", "opencode", "codex", "gh"):
        if not shutil.which(program):
            tools[program] = "nicht im Suchpfad"
            continue
        try:
            p = sp.run([program, "--version"], capture_output=True, timeout=8)
            tools[program] = (
                p.stdout.decode(errors="replace").strip().splitlines()[0] if p.returncode == 0 else "prüfen"
            )
        except (OSError, sp.TimeoutExpired, IndexError):
            tools[program] = "Version unklar"
    if shutil.which("herdr"):
        from herdr_link import protocol

        try:
            tools["herdr_schema"] = "Protokoll " + str(protocol()) + " · Antwortfelder vorhanden"
        except RuntimeError as err:
            tools["herdr_schema"] = str(err)
    return dict(
        python=sys.version.split()[0],
        **tools,
        in_herdr=bool(os.getenv("HERDR_ENV") == "1" and os.getenv("HERDR_PANE_ID")),
        slots=SLOTS,
    )


def diagnosis(main=None, project=None):
    """Configuration only. Do not send a request or read a personal CLI profile."""
    import skill_library as library

    checks = {}
    try:
        guard.available()
        checks["Prozessschutz"] = "macOS-Werkzeug vorhanden. Wirksamkeit wird beim Start geprüft."
    except RuntimeError as err:
        checks["Prozessschutz"] = str(err)
    board = None
    if main and (project or (main / ".herdr-factory/zustand/zugang.json").is_file()):
        from board import Board
        import project_profiles

        board = Board(main / ".herdr-factory/zustand", main)
        if project:
            project_profiles.load(main, project)
    for role in (("orchestrator", "architekt", "entwickler", "tester", "reviewer")
                 if project else ("meta", "entwickler", "tester")):
        try:
            plan = library.select([], "LEITUNG" if role in library.LEADERS else
                                  "GETESTET" if role == "reviewer" else "AKTIV", role)
            ticket = None
            if board and (project or role == "meta"):
                plan = budget.plan_for(board, project, plan)
                ticket = budget.ticket(board, project, plan)
            if not plan["resolved"]:
                checks[role] = "Modell fehlt. Mit ./hf modelle einrichten."
                continue
            dest = mb.route(plan["kind"], plan["resolved"], ticket)
            checks[role] = dest["provider"] + " konfiguriert. Kein Modellaufruf."
        except (ValueError, TypeError, KeyError, OSError) as exc:
            checks[role] = "Konfiguration prüfen · " + str(exc)
    return checks


def preflight(kind, model, ticket=None):
    guard.available()
    if ticket:
        budget.available(ticket)
    return mb.route(kind, model, ticket)


def prepare(folder, cwd, target, role, options, identity, model, channel=None, ticket=None):
    kind = target["agent"]
    require(not ticket or ticket["role"] == role, "Budgetrolle stimmt nicht überein.")
    dest = preflight(kind, model, ticket)
    require(
        folder.resolve() == folder and folder.name == "session-" + target["name"] and folder.is_dir(),
        "Falsche Sitzung.",
    )
    exe = shutil.which(kind)
    require(exe, "Modellprogramm fehlt.")
    path = folder / "start.json"
    values = {
        "channel": channel,
        "cwd": str(cwd),
        "target": target,
        "role": role,
        "cmd": str(Path(exe).resolve()),
        "args": options,
        "model": model,
        "dest": dest,
        "ticket": ticket,
        "identity": {k: identity[k] for k in ("author", "email")} if identity else None,
    }
    cmd = shlex.join(["exec", sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), str(path)])
    require(cmd.isprintable(), "Ungeeigneter Installationspfad.")
    with path.open("x", encoding="utf-8") as file:
        json.dump(values, file)
    return cmd


def check(folder, target, options, wait=15):
    until = time.monotonic() + wait
    running = folder / "bereit.json"
    while not running.exists() and time.monotonic() < until:
        if (folder / "beendet").exists() or (folder / "stopp").exists():
            break
        time.sleep(0.1)
    if (
        running.is_file()
        and not running.is_symlink()
        and not (folder / "beendet").exists()
        and not (folder / "stopp").exists()
    ):
        data = json.loads(running.read_text(encoding="utf-8"))
        if data == {"target": target, "args": options}:
            return
    raise RuntimeError("Schutz oder Sitzungsbindung nicht bestätigt. Kein Auftrag gesendet.")


def retire(session):
    if not session.get("runner"):
        return
    folder = Path(session["runner"])
    require(
        folder.is_dir()
        and folder == folder.resolve()
        and folder.name == "session-" + session.get("name", folder.name[8:]),
        "Sitzungsort geändert. Zustand prüfen.",
    )
    ledger.write(folder / "stopp", "Stopp\n")
    until = time.monotonic() + 8
    while (folder / "gestartet").exists() and not (folder / "beendet").exists():
        if time.monotonic() >= until:
            raise RuntimeError("Ende des geschützten Prozesses ist unklar. Keine Freigabe.")
        time.sleep(0.1)


def running(proc):
    # Keep the child PID reserved until its process group has been closed.
    if proc.returncode is not None:
        return False
    result = os.waitid(os.P_PID, proc.pid, os.WNOHANG | os.WEXITED | os.WNOWAIT)
    return not result or not result.si_pid


def terminate(proc):
    if proc.returncode is not None:
        return
    if running(proc):
        try:
            if os.getpgid(proc.pid) != proc.pid:
                raise RuntimeError("Prozessgruppe geändert.")
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        until = time.monotonic() + 4
        while running(proc) and time.monotonic() < until:
            time.sleep(0.04)
    # A fork in progress can miss a group signal. Keep the leader's PID reserved until the last send.
    for _ in range(10):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            break
        except PermissionError:
            # Darwin reports EPERM if only the unreaped group leader remains.
            if running(proc):
                raise
            break
        time.sleep(0.025)
    proc.wait(timeout=2)
    until = time.monotonic() + 1
    while time.monotonic() < until:
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            return
        except PermissionError:
            pass
        time.sleep(0.025)
    raise RuntimeError("Die eigene Prozessgruppe ist noch aktiv.")


def monitor(child, folder, values, server):
    deadline = (values.get("ticket") or {}).get("frist")
    stop = time.monotonic() + max(0, deadline - time.time()) if deadline else None
    tty = os.isatty(0)
    if tty:
        signal.signal(signal.SIGTTOU, signal.SIG_IGN)
        os.tcsetpgrp(0, child.pid)
        os.killpg(child.pid, signal.SIGCONT)
    service = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
    service.start()
    try:
        if running(child):
            ledger.write(folder / "bereit.json", ledger.text({"target": values["target"], "args": values["args"]}))
        while running(child) and not (folder / "stopp").exists():
            if deadline and (time.monotonic() >= stop or time.time() >= deadline):
                ledger.write(folder / "zeitlimit", "Zeitlimit.\n")
                break
            time.sleep(0.12)
    finally:
        server.shutdown()
        if tty:
            try:
                os.tcsetpgrp(0, os.getpgrp())
            except OSError:
                pass


def enter(path):
    folder = path.parent
    require(path.name == "start.json" and path == path.resolve() and not (folder / "stopp").exists(), "Start gesperrt.")
    values = json.loads(path.read_text(encoding="utf-8"))
    target = values["target"]
    require(
        folder.name == "session-" + target["name"] and os.getenv("HERDR_PANE_ID") == target["pane_id"], "Falsche Pane."
    )
    (folder / "gestartet").touch(exist_ok=False)
    child = None
    try:
        require(not (folder / "stopp").exists(), "Bereits beendet.")
        dest = preflight(target["agent"], values["model"], values.get("ticket"))
        ticket = values.get("ticket")
        require("key" not in dest or ticket, "API-Start ohne Budgetbindung abgelehnt.")
        if ticket:
            require(ticket["area"] == str(folder.parent) and ticket["role"] == values["role"],
                    "Budget und Sitzungsbereich stimmen nicht überein.")
        require(dest == values["dest"], "Modellweg im neuen Terminal abweichend.")
        home = folder / "home"
        home.mkdir(mode=0o700, exist_ok=True)
        require(home == home.resolve(), "Ungültiges Profil.")
        cwd = Path(values["cwd"])
        env = guard.environment(home, values.get("identity"))
        skills = None
        if target["agent"] == "opencode":
            skills = folder / "opencode"
            env["OPENCODE_CONFIG_DIR"] = str(skills)
        with mb.Server(dest, folder, values.get("channel")) as server:
            mb.client(dest, env, home, server.server_port, server.channel, cwd)
            args = [values["cmd"], *values["args"]]
            command = guard.command(args, cwd, home, values["role"], server.server_port, skills)
            # Same profile and environment as the CLI. The host control file must not be readable.
            probe = [
                *command[: -len(args)],
                "/bin/sh",
                "-c",
                'test -d "$HOME" && ! /bin/cat "$1" >/dev/null 2>&1',
                "probe",
                str(path),
            ]
            result = sp.run(probe, cwd=cwd, env=env, stdin=sp.DEVNULL, capture_output=True, timeout=10)
            require(result.returncode == 0 and not (folder / "stopp").exists(), "Ordnergrenze nicht bestätigt.")
            group = {"process_group": 0} if sys.version_info >= (3, 11) else {"preexec_fn": os.setpgrp}
            child = sp.Popen(command, cwd=cwd, env=env, close_fds=True, **group)
            monitor(child, folder, values, server)
    finally:
        if child:
            terminate(child)
        ledger.write(folder / "beendet", "Beendet\n")


if __name__ == "__main__":
    try:
        enter(Path(sys.argv[1]))
    except (KeyboardInterrupt, OSError, ValueError, TypeError, KeyError, RuntimeError, sp.SubprocessError):
        sys.exit("Geschützte Sitzung angehalten. Modellzugang, Ordner und macOS-Regeln prüfen.")
