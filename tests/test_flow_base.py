"""Integration with real Git and real test processes. No accounts and no remotes."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

import setup_factory

APP = Path(__file__).resolve().parents[1] / "src/factory.py"


def git(root, *args):
    return subprocess.check_output(
        [
            "git",
            "-c",
            "user.name=Local Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            "-C",
            str(root),
            *args,
        ],
        text=True,
    ).strip()


class FlowBase(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve() / "Ablage"
        self.root.mkdir()
        self.home = self.root / "Kartei"
        self.src = self.root / "Quell Code"
        self.src.mkdir()
        git(self.src, "init", "-q", "-b", "main")
        self.save(self.src, "a.py", "wert = 0\n")
        self.before = git(self.src, "rev-parse", "HEAD")

    def save(self, src, file, text):
        (src / file).write_text(text)
        git(src, "add", "--", file)
        git(src, "commit", "-qm", "test")
        return git(src, "rev-parse", "HEAD")

    def cli(self, *args, fail=False, home=None, env=None):
        flags = (
            ["--hauptordner", str(self.root)]
            if getattr(self, "managed", False)
            else ["--state", str(home or self.home)]
        )
        # Synthetic pressure in the isolated child. The native capacity check has its own probe.
        run = [str(APP)]
        if getattr(self, "managed", False):
            harness = (
                "import sys,runpy; sys.path.insert(0," + repr(str(APP.parent)) + "); import capacity; "
                "capacity.measure=lambda root: dict(load=.2,memory_mib=8192,free_mib=30000,io_mbps=1,io_tps=5); "
                "sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')"
            )
            run = ["-c", harness, str(APP)]
        proc = subprocess.run(
            [sys.executable, "-B", *run, *flags, "--json", *map(str, args)],
            capture_output=True,
            text=True,
            env=env or os.environ,
            cwd=self.root,
            timeout=30,
        )
        self.assertNotIn("Traceback", proc.stderr)
        if fail:
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
            self.assertIn("Fehler", proc.stderr)
            return proc.stderr
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def setup_project(self):
        self.managed = True
        setup_factory.install(self.root)
        git(self.src, "remote", "add", "origin", "git@github.com:Beispielkonto/Projekt.git")
        self.cli(
            "projekt", self.src.name, "--autor", "Alex Eins", "--email", "eins@example.invalid", "--github", "Owner"
        )

    def neu(self, file="a.py", **kwargs):
        return self.cli(
            "neu",
            self.src.name if getattr(self, "managed", False) else self.src,
            "Wert korrigieren",
            "--ziel",
            "Test grün",
            "--datei",
            file,
            **kwargs,
        )

    def active(self):
        job = self.neu()["id"]
        clone = Path(self.cli("start", job)["clone"])
        self.assertEqual(git(clone, "remote"), "")
        return job, clone

    def checked(self):
        job, clone = self.active()
        head = self.save(clone, "a.py", "wert = 1\n")
        r = self.cli("test", job, "--", sys.executable, "-c", "import a; assert a.wert == 1")
        self.assertEqual(r["tested"]["head"], head)
        return job, clone, head
