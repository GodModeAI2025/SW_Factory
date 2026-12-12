"""Leitstand wartet auf belegtes Sitzungsende, auch bei veralteter Herdr-Anzeige."""

import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import _paths  # noqa: F401
from test_leitstand import DeskBase

import herdr_link
import issue_ops


class LastMessage(DeskBase):
    def test_dead_runner_cannot_receive_another_prompt_or_submit_a_report(self):
        key, s = self.worker()
        folder = Path(s["runner"])
        for file in ("beendet", "stopp"):
            with self.subTest(file=file):
                (folder / file).touch()
                with self.assertRaises(RuntimeError):
                    herdr_link.follow(s, "Unzulässig")
                with self.assertRaises(RuntimeError):
                    herdr_link.report(s)
                (folder / file).unlink()
        self.assertEqual(len(self.prompts), 1)

    def test_statistics_survive_disconnect_and_manual_stop(self):
        key, s = self.worker()
        folder = Path(s["runner"])
        (folder / "zahlen.json").write_text(json.dumps({"input_tokens": 89, "anfragen": 2, "note": "privat"}))
        (folder / "beendet").touch()
        row = self.run_hf("statistik")[0]
        self.assertEqual(row["zustand"], "unknown")
        self.assertEqual(row["messwerte"], {"input_tokens": 89, "anfragen": 2})
        self.run_hf("abmelden", key, "--beendet")
        previous = self.board.get(key)["sessions"][-1]
        self.assertEqual(previous["messwerte"], row["messwerte"])

    def test_damaged_journal_blocks_issue_write_before_github_login(self):
        key = self.new("A")
        t = self.run_hf("frage", key, "Welche Farbe?")
        item = self.root / "A" / "factory" / "Auftraege" / (key + ".json")
        self.assertTrue(item.is_file())
        item.write_text("Verändert")
        args = SimpleNamespace(key=t["pending"]["key"], erlaube=["demo"], repo="Demo/Test", issue=2)
        with (
            patch("issue_ops.github", side_effect=AssertionError("GitHub already contacted")),
            self.assertRaises((ValueError, RuntimeError)),
        ):
            issue_ops.send(self.board, t, args)


class ProcessGroup(unittest.TestCase):
    def test_late_child_receives_stop_before_group_id_can_be_reused(self):
        import session_runner as runner

        calls = []
        proc = SimpleNamespace(pid=12345, returncode=None)
        proc.wait = lambda timeout: setattr(proc, "returncode", 0)

        def signal(group, number):
            self.assertEqual(group, proc.pid)
            calls.append(number)
            if proc.returncode is not None:
                self.assertEqual(number, 0)
                raise ProcessLookupError
            self.assertEqual(number, runner.signal.SIGKILL)
            if len(calls) == 3:
                raise PermissionError

        with (patch.object(runner, "running", return_value=False),
              patch.object(runner.os, "killpg", side_effect=signal),
              patch.object(runner.time, "sleep")):
            runner.terminate(proc)
        self.assertEqual(calls, [runner.signal.SIGKILL] * 3 + [0])

    def test_uncertain_group_end_blocks_release_without_signalling_a_reused_id(self):
        import session_runner as runner

        proc = SimpleNamespace(pid=12345, returncode=None)
        proc.wait = lambda timeout: setattr(proc, "returncode", 0)

        def signal(group, number):
            if proc.returncode is None:
                raise PermissionError
            self.assertEqual(number, 0)

        with (patch.object(runner, "running", return_value=False),
              patch.object(runner.os, "killpg", side_effect=signal),
              patch.object(runner.time, "monotonic", side_effect=[10, 10.1, 11.1]),
              patch.object(runner.time, "sleep"),
              self.assertRaisesRegex(RuntimeError, "noch aktiv")):
            runner.terminate(proc)

    @unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Sitzungsende mit echter Prozessgruppe")
    def test_group_exit_stops_background_writer_before_release(self):
        import select
        import subprocess
        import time

        import session_runner

        with subprocess.Popen(
            ["/bin/sh", "-c", "(trap '' TERM; echo START; sleep 6) & exit 0"],
            stdout=subprocess.PIPE,
            start_new_session=True,
        ) as proc:
            self.assertEqual(proc.stdout.readline(), b"START\n")
            os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT)
            start = time.monotonic()
            session_runner.terminate(proc)
            self.assertTrue(select.select([proc.stdout], [], [], 1)[0], "Background process still owns the terminal")
            self.assertEqual(proc.stdout.read(1), b"")
            self.assertLess(time.monotonic() - start, 2)
