"""Zeitgrenzen bleiben bei einem Rollenwechsel und einem Transfer erhalten."""

import os
import subprocess as sp
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from test_leitstand import DeskBase

import budget
import session_runner
import time_limit


class Limits(DeskBase):
    def begin(self, minutes=5):
        key = self.new("A")
        self.assertIsNone(self.run_hf("zeitlimit", key)["rest_sekunden"])
        self.run_hf("zeitlimit", key, "--minuten", str(minutes), "--bestaetigt")
        self.run_hf("start", key)
        return key, self.run_hf("sitzung", key, "--bestaetigt")["session"]

    def test_deadline_is_bound_to_session_and_cannot_be_extended_while_running(self):
        key, s = self.begin()
        self.assertEqual(s["frist"] - time_limit.epoch(s["started"]), 300)
        with self.assertRaises(ValueError):
            self.run_hf("zeitlimit", key, "--minuten", "10", "--bestaetigt")
        self.assertGreater(self.run_hf("zeitlimit", key)["rest_sekunden"], 0)
        with patch("time_limit.time.time", return_value=s["frist"] - 10):
            self.run_hf("leitstand", "--einmal")
            self.assertIn("Zeitlimit", self.board.get(key)["handoff"]["reason"])
        with patch("time_limit.time.time", return_value=s["frist"] + 1):
            with self.assertRaisesRegex(ValueError, "Zeitlimit"):
                budget.check_session(s)
            with self.assertRaisesRegex(ValueError, "Zeitlimit"):
                budget.check({"frist": s["frist"]}, reserve=True)
        self.assertEqual(len(self.prompts), 1)

    def test_verified_timeout_keeps_local_edits_and_releases_no_second_worker_until_decision(self):
        key, s = self.begin(1)
        directory = Path(s["runner"])
        clone = Path(self.board.get(key)["clone"])
        (clone / "test.py").write_text("value = 1\n")
        (directory / "zeitlimit").write_text("Zeitlimit.\n")
        (directory / "gestartet").touch()
        self.run_hf("leitstand", "--einmal")
        self.assertTrue(self.board.get(key)["session"])
        (directory / "beendet").write_bytes(b"Beendet\n")
        with patch("supervision.f.now", return_value="2099-01-01T00:00:00+00:00"):
            self.run_hf("leitstand", "--einmal")
        job = self.board.get(key)
        self.assertIsNone(job["session"])
        self.assertEqual(job["sessions"][-1]["ende"], "ZEITLIMIT")
        self.assertTrue(job["handoff"]["offen"])
        self.assertEqual((clone / "test.py").read_text(), "value = 1\n")
        self.assertEqual(self.run_hf("zeitlimit", key)["rest_sekunden"], 0)
        with self.assertRaisesRegex(ValueError, "Zeitlimit"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertEqual(len(self.panes), 1)
        row = self.run_hf("zeitlimit", key, "--minuten", "2", "--bestaetigt")
        self.assertEqual(row["rest_sekunden"], 60)
        with self.assertRaises(ValueError):
            self.run_hf("zeitlimit", key, "--minuten", "0")

    def test_import_never_resets_spent_minutes(self):
        first = dict(started="2026-01-01T00:00:00+00:00", ended="2026-01-01T00:01:30+00:00")
        t = dict(id="HF-12345678", zeitlimit=3, session=None, sessions=[first])
        data = {}
        time_limit.transfer(t, data)
        moved = dict(id=t["id"], session=None)
        time_limit.restore(moved, data)
        self.assertEqual(time_limit.status(moved)["rest_sekunden"], 90)
        with self.assertRaises(ValueError):
            time_limit.restore(moved, {"vorlauf": -1})


@unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Lokaler Kindprozess auf macOS")
class ProcessEnd(unittest.TestCase):
    def test_runner_reaches_deadline_without_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            program = sp.Popen(["/bin/cat"], start_new_session=True, stdin=sp.PIPE, stdout=sp.DEVNULL)
            try:
                now = time.time()
                values = dict(ticket=dict(frist=int(now) + 1), target={}, args=[])
                with patch("session_runner.os.isatty", return_value=False):
                    session_runner.monitor(program, directory, values, Mock())
                self.assertLess(time.time() - now, 3)
                self.assertTrue(time_limit.ended(dict(runner=str(directory), frist=int(now) + 1)))
            finally:
                session_runner.terminate(program)
                program.stdin.close()
                program.wait(timeout=5)
