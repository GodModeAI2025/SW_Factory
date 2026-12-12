"""Echte macOS-Grenze nur mit lokalen Attrappen. Keine Anbieteranfragen."""

import json
import os
import socket
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import process_guard as guard


class Closed(unittest.TestCase):
    def test_denies_unsupported_system_and_untrusted_locations(self):
        with patch("sys.platform", "other"), self.assertRaises(RuntimeError):
            guard.available()
        with self.assertRaises((ValueError, RuntimeError)):
            guard.command(["/bin/true"], Path("/"), Path("/tmp"), "entwickler", 0)

    def test_environment_is_an_allow_list(self):
        with patch.dict(
            os.environ,
            {
                "HERDR_SOCKET": "private",
                "HOME": "/outside",
                "MY_TOKEN": "personal",
                "SSH_AUTH_SOCK": "other",
                "DYLD_INSERT_LIBRARIES": "outside",
            },
        ):
            with tempfile.TemporaryDirectory() as d:
                home = Path(d).resolve()
                env = guard.environment(home)
                self.assertEqual(env["HOME"], str(home))
                self.assertFalse(any(k.startswith(("HERDR", "DYLD", "MY_TOKEN", "SSH_AUTH")) for k in env))
                for k, v in env.items():
                    if k.startswith("XDG_") or k == "TMPDIR":
                        self.assertTrue(Path(v).is_relative_to(home))


@unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Native macOS-Probe mit HF_GUARD_TEST=1")
class Protected(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="hf-schutz-")
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.cwd = self.root / 'Etwas "eigenes"'
        self.home = self.root / "Sitzung/home"
        for p in (self.cwd, self.home, self.root / "Fremd"):
            p.mkdir(parents=True)
        for p in (self.cwd, self.root / "Fremd"):
            (p / "datei").write_text("ok")
        (self.cwd / "link").symlink_to(self.root / "Fremd/datei")
        (self.cwd / ".git").mkdir()
        (self.cwd / ".git/config").write_text("original")
        (self.root / "AGENTS.md").write_text("lesen")
        self.env = guard.environment(self.home)

    def execute(self, cmd, role="entwickler", cwd=None, port=0, expect=True):
        cwd = cwd or self.cwd
        p = sp.run(
            guard.command(cmd, cwd, self.home, role, port),
            cwd=cwd,
            env=self.env,
            stdin=sp.DEVNULL,
            stdout=sp.PIPE,
            stderr=sp.PIPE,
            timeout=18,
        )
        if expect:
            self.assertEqual(p.returncode, 0, (cmd[0], p.returncode, p.stderr[:420]))
        else:
            self.assertGreater(p.returncode, 0)
            self.assertIn(b"permitted", p.stderr.lower())
        return p.stdout

    def test_local_files_and_children_and_no_sibling_or_git_write(self):
        self.assertEqual(self.execute(["/bin/cat", "datei"]), b"ok")
        self.execute(["/bin/sh", "-c", "echo foo > neu"])
        self.assertEqual((self.cwd / "neu").read_text(), "foo\n")
        for path in ["../Fremd/datei", "link", str(self.root / "Fremd/datei"), str(self.root / "AGENTS.md")]:
            self.execute(["/bin/sh", "-c", 'cat "$1"', "test", path], expect=False)
        self.execute(["/bin/ls", ".."], expect=False)
        self.execute(["/bin/sh", "-c", "echo foo > .git/config"], expect=False)
        self.execute(["/bin/sh", "-c", "echo foo > ../Fremd/datei"], expect=False)
        self.assertEqual((self.cwd / ".git/config").read_text(), "original")
        self.assertEqual((self.root / "Fremd/datei").read_text(), "ok")

    def test_leaders_and_read_only_roles(self):
        self.assertEqual(self.execute(["/bin/cat", "AGENTS.md"], "meta", self.root), b"lesen")
        self.execute(["/bin/cat", "Fremd/datei"], "meta", self.root, expect=False)
        for role in ["orchestrator", "tester", "architekt", "reviewer"]:
            self.assertEqual(self.execute(["/bin/cat", "datei"], role), b"ok")
            self.execute(["/bin/sh", "-c", "echo no > datei"], role, expect=False)
            self.execute(["/bin/cat", "link"], role, expect=False)

    def test_local_one_port_only_no_unix_socket(self):
        with socket.socket() as a, socket.socket() as b, socket.socket(socket.AF_UNIX) as s:
            a.bind(("127.0.0.1", 0))
            b.bind(("127.0.0.1", 0))
            s.bind(str(self.cwd / "sock"))
            for sock in (a, b, s):
                sock.listen(1)
            port = a.getsockname()[1]
            code = "import socket,sys; s=socket.socket();s.settimeout(1);s.connect(('127.0.0.1',int(sys.argv[1])))"
            base = [sys.executable, "-I", "-S", "-c"]
            self.execute([*base, code, str(port)], port=port)
            self.execute([*base, code, str(b.getsockname()[1])], port=port, expect=False)
            self.execute([*base, code, str(port)], expect=False)
            self.execute(
                [*base, "import socket; socket.socket(socket.AF_UNIX).connect('sock')"], port=port, expect=False
            )

    def test_testprocess_not_allowed_to_read_host_environment(self):
        check = self.execute(
            [sys.executable, "-I", "-S", "-c", "import json,os; print(json.dumps(os.environ.get('HOME')))"],
            role="prueflauf",
        )
        self.assertEqual(json.loads(check), str(self.home))
        self.execute(["/bin/cat", "../Fremd/datei"], role="prueflauf", expect=False)
