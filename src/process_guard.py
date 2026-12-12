"""Private macOS process environment. No inherited login, Herdr client or general network."""

import os
import shutil
import subprocess as sp
import sys
from pathlib import Path

import runtime_files
from jobs import require

SANDBOX = "/usr/bin/sandbox-exec"
CLT = "/Library/Developer/CommandLineTools"
ROLES = ("meta", "orchestrator", "architekt", "entwickler", "tester", "reviewer", "prueflauf")

BASE = r"""
(version 1)
(deny default)
(allow process-exec process-fork)
(allow process-info* signal (target same-sandbox))
(allow sysctl-read (sysctl-name-prefix "hw.") (sysctl-name-prefix "machdep.cpu.")
  (sysctl-name "kern.osversion") (sysctl-name "kern.argmax") (sysctl-name "kern.maxfilesperproc")
  (sysctl-name "kern.osrelease") (sysctl-name "kern.ostype") (sysctl-name "kern.osproductversion")
  (sysctl-name "kern.usrstack64") (sysctl-name "kern.version") (sysctl-name "kern.maxproc")
  (sysctl-name "kern.hostname") (sysctl-name "vm.loadavg"))
(allow system-mac-syscall (mac-policy-name "vnguard"))
(allow system-mac-syscall (require-all (mac-policy-name "Sandbox") (mac-syscall-number 67)))
(allow file-read* file-map-executable (subpath "/usr/lib") (subpath "/usr/bin")
  (subpath "/bin") (subpath "/System/Library") (subpath "/usr/share")
  (subpath "/Library/Developer/CommandLineTools") (subpath "/Library/Apple")
  (literal (param "BIN")))
(allow file-read* (literal "/") (literal "/dev/random") (literal "/dev/urandom")
  (subpath "/private/var/db/timezone") (literal "/private/etc/localtime"))
(allow file-read* file-write-data (literal "/dev/null") (literal "/dev/zero") (subpath "/dev/fd"))
(allow file-read* file-write-data file-ioctl (literal "/dev/tty"))
(allow file-ioctl (regex #"^/dev/ttys[0-9]+$"))
(allow file-read-metadata file-test-existence (path-ancestors (param "WORK"))
  (path-ancestors (param "BIN")) (path-ancestors (param "HOME"))
  (literal (param "WORK")) (literal "/etc") (literal "/var") (literal "/tmp"))
(allow file-read* file-write* (subpath (param "HOME")))
"""


def available():
    if (
        sys.platform != "darwin"
        or not os.access(SANDBOX, os.X_OK)
        or not all(hasattr(os, x) for x in ("waitid", "WNOWAIT", "P_PID"))
    ):
        raise RuntimeError("Kein geprüfter macOS-Prozessschutz. Kein Start ohne Ordner- und Netzgrenze.")


def environment(home, identity=None):
    private = {
        "TMPDIR": "tmp",
        "XDG_CONFIG_HOME": "config",
        "XDG_CACHE_HOME": "cache",
        "XDG_DATA_HOME": "data",
        "XDG_STATE_HOME": "state",
    }
    env = dict(
        HOME=str(home),
        PATH=CLT + "/usr/bin:/usr/bin:/bin",
        TERM="xterm-256color",
        LANG="en_US.UTF-8",
        SHELL="/bin/sh",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_OPTIONAL_LOCKS="0",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
        PYTHONDONTWRITEBYTECODE="1",
        OPENCODE_DISABLE_MODELS_FETCH="1",
        OPENCODE_DISABLE_AUTOUPDATE="1",
        OPENCODE_DISABLE_EXTERNAL_SKILLS="1",
        OPENCODE_DISABLE_PROJECT_CONFIG="1",
        OPENCODE_DISABLE_DEFAULT_PLUGINS="1",
        DO_NOT_TRACK="1",
    )
    for k, item in private.items():
        path = home / item
        path.mkdir(mode=0o700, exist_ok=True)
        require(not path.is_symlink(), "Verlinktes Sitzungsprofil.")
        env[k] = str(path)
    if Path(CLT).is_dir():
        env["DEVELOPER_DIR"] = CLT
    if identity:
        for role in ("AUTHOR", "COMMITTER"):
            env["GIT_" + role + "_NAME"] = identity["author"]
            env["GIT_" + role + "_EMAIL"] = identity["email"]
    runtime_files.enable(home, env)
    return env


def command(argv, cwd, home, role, port=0, skills=None):
    available()
    require(role in ROLES and type(port) is int and (port == 0 or 1024 <= port <= 65535), "Unzulässige Prozessregel.")
    require(role != "prueflauf" or not port, "Tests ohne Modellverbindung starten.")
    require(
        all(p.is_dir() and p == p.resolve() and p != Path("/") for p in (cwd, home))
        and not cwd.is_relative_to(home)
        and (role == "meta" or not home.is_relative_to(cwd)),
        "Arbeits- und Profilordner trennen.",
    )
    name = argv[0]
    given = (cwd / name) if "/" in name else shutil.which(name)
    runtime = runtime_files.prepared(home)
    if runtime:
        require(role not in ("meta", "orchestrator"), "Keine Laufzeit im Leitungsprofil.")
        if "/" not in name and (runtime / "bin" / name).is_file():
            given = runtime / "bin" / name
    require(given, "Programm fehlt.")
    binary = Path(given).resolve(strict=True)
    require(binary.is_file() and os.access(binary, os.X_OK), "Programm ist nicht ausführbar.")
    params = dict(WORK=cwd, HOME=home, BIN=binary)
    policy = BASE
    if runtime:
        params["TOOLS"] = runtime
        policy += '(allow file-read* file-map-executable (subpath (param "TOOLS")))\n'
    if role == "meta":
        params["DEF"] = cwd / "AGENTS.md"
        policy += '(allow file-read* (literal (param "DEF")) (literal (param "WORK")))\n'
    else:
        policy += '(allow file-read* file-map-executable (subpath (param "WORK")))\n'
    if role in ("entwickler", "prueflauf"):
        params["GIT"] = cwd / ".git"
        policy += '(allow file-write* (subpath (param "WORK")))\n(deny file-write* (subpath (param "GIT")))\n'
    if skills:
        require(
            skills.is_dir() and skills == skills.resolve() and skills == home.parent / "opencode",
            "Ungültige Skill-Kopie.",
        )
        params["SKILLS"] = skills
        policy += '(allow file-read* (subpath (param "SKILLS")))\n'
    if binary.name == "codex":
        policy += """
(allow mach-lookup (global-name "com.apple.cfprefsd.daemon") (global-name "com.apple.cfprefsd.agent")
 (local-name "com.apple.cfprefsd.agent"))
(allow user-preference-read (preference-domain "com.openai.codex"))
(allow ipc-posix-shm-read* (ipc-posix-name-prefix "apple.cfprefs."))
"""
    if binary == Path(sys.executable).resolve():
        params["PY"] = Path(sys.base_prefix).resolve()
        require(params["PY"] != Path("/") and not cwd.is_relative_to(params["PY"]), "Ungeeignete Python-Installation.")
        policy += '(allow file-read* file-map-executable (subpath (param "PY")))\n'
    if port:
        policy += f'(allow network-outbound (remote ip "localhost:{port}"))\n'
    options = [part for key, value in params.items() for part in ("-D", f"{key}={value}")]
    return [SANDBOX, *options, "-p", policy, str(binary), *argv[1:]]


def test_run(cmd, cwd):
    home = cwd.parent / "home"
    home.mkdir(mode=0o700)
    env = environment(home)
    return sp.run(
        command(cmd, cwd, home, "prueflauf"),
        cwd=cwd,
        env=env,
        stdin=sp.DEVNULL,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        timeout=900,
    )
