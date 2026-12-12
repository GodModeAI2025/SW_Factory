"""Kein ungeschützter Start, keine direkte Weitergabe der persönlichen Umgebung."""

import json
import os
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import session_runner as runner


class Launch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.spec = self.root / "session-hf-test"
        self.spec.mkdir()
        (self.spec / "opencode/skills").mkdir(parents=True)
        self.cwd = self.root / "Eine Kopie $(false)"
        self.cwd.mkdir()
        self.env = patch.dict(os.environ, {"HF_LOKAL_PORT": "11434", "HERDR_PANE_ID": "w7:p1", "GH_TOKEN": "sensitive"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.target = {"name": "hf-test", "agent": "opencode", "pane_id": "w7:p1", "terminal_id": "tty"}
        self.options = ["--model", "local/test", "--agent", "build"]

    def prepare(self):
        return runner.prepare(self.spec, self.cwd, self.target, "entwickler", self.options, None, "local/test")

    def test_exact_shell_entry_contains_no_prompt_or_login(self):
        with patch("process_guard.available"), patch("shutil.which", return_value="/bin/sh"):
            cmd = self.prepare()
        words = shlex.split(cmd)
        self.assertEqual(words[0], "exec")
        self.assertIn("-I", words)
        self.assertNotIn(str(self.cwd), cmd)
        self.assertNotIn("sensitive", cmd)
        path = Path(words[-1])
        self.assertEqual(path.parent, self.spec)
        self.assertNotIn("sensitive", path.read_text())
        self.assertEqual(json.loads(path.read_text())["args"], self.options)
        self.assertEqual(json.loads(path.read_text())["target"], self.target)
        with self.assertRaises((ValueError, RuntimeError, FileExistsError)):
            self.prepare()

    def test_no_model_start_without_os_or_model_binding(self):
        with patch("sys.platform", "other"), self.assertRaises(RuntimeError):
            self.prepare()
        with patch("process_guard.available"), patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual([x.name for x in self.spec.iterdir()], ["opencode"])

    def test_mismatched_target_stops_before_prompt(self):
        with patch("process_guard.available"), patch("shutil.which", return_value="/bin/sh"):
            self.prepare()
        for change in ({"pane_id": "w8:p1"}, {"agent": "codex"}, {"name": "other"}, {"terminal_id": "other"}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                runner.check(self.spec, self.target | change, self.options, wait=0)
        with self.assertRaises(RuntimeError):
            runner.check(self.spec, self.target, self.options, wait=0)

    def test_unconfirmed_start_can_be_retired_without_leaving_a_late_runner(self):
        with patch("process_guard.available"), patch("shutil.which", return_value="/bin/sh"):
            self.prepare()
        runner.retire({"runner": str(self.spec)})
        with self.assertRaises((ValueError, RuntimeError)):
            runner.enter(self.spec / "start.json")


@unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Geschützter Prozess im Testterminal")
class Terminal(unittest.TestCase):
    def test_isolated_program_and_graceful_release(self):
        import pty
        import select
        import time

        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            work = root / "Anderer Name"
            work.mkdir()
            (work / ".git").mkdir()
            (root / "nicht-lesen").write_text("privat")
            folder = root / "session-hf-01"
            (folder / "opencode/skills").mkdir(parents=True)
            target = dict(name="hf-01", agent="opencode", pane_id="w3:p1", terminal_id="tty")
            script = """test -t 0 || exit 2
test -z "$HERDR_PANE_ID$GH_TOKEN$HF_LOKAL_PORT" || exit 3
if cat ../nicht-lesen >/dev/null 2>&1; then exit 4; fi
if echo fremd > .git/file 2>/dev/null; then exit 5; fi
echo "$HOME" > home.txt
pwd > ort.txt
echo READY
read answer
"""
            opts = ["-c", script]
            with (
                patch.dict(os.environ, {"HF_LOKAL_PORT": "11434"}, clear=True),
                patch("shutil.which", return_value="/bin/sh"),
            ):
                start = runner.prepare(folder, work, target, "entwickler", opts, None, "local/test")
            args = shlex.split(start)[1:]
            pid, fd = pty.fork()
            if pid == 0:
                try:
                    os.chdir(folder)
                    os.execve(
                        args[0],
                        args,
                        {
                            "PATH": "/usr/bin:/bin",
                            "HERDR_PANE_ID": "w3:p1",
                            "HF_LOKAL_PORT": "11434",
                            "GH_TOKEN": "test-only",
                        },
                    )
                finally:
                    os._exit(10)
            try:
                trace = b""
                until = time.monotonic() + 12
                while b"READY" not in trace and time.monotonic() < until:
                    if select.select([fd], [], [], 0.2)[0]:
                        try:
                            part = os.read(fd, 4096)
                        except OSError:
                            break
                        if not part:
                            break
                        trace += part
                self.assertIn(b"READY", trace, trace[-400:])
                runner.check(folder, target, opts, wait=1)
                self.assertEqual((work / "ort.txt").read_text().strip(), str(work))
                self.assertEqual((work / "home.txt").read_text().strip(), str(folder / "home"))
                self.assertFalse((work / ".git/file").exists())
            finally:
                runner.retire({"runner": str(folder), "name": "hf-01"})
                os.close(fd)
                os.waitpid(pid, 0)
            self.assertTrue((folder / "beendet").exists())
            with self.assertRaises(RuntimeError):
                runner.check(folder, target, opts, wait=0)
