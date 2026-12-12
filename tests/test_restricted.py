"""Beim bestätigten Start ist nur die eingeschränkte Ansicht des neuen Codex zulässig."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import herdr_link as link
import model_bridge as mb

SCREEN = """Folder access
  {path}

Config, hooks, and exec policies from untrusted folders stay disabled.
Trusted project folders can still contribute settings. Skills still load,
and tools follow your permission settings. Opening will not change saved trust.

› 1. Open restricted
  2. Quit
  enter continue · esc quit"""


class Restricted(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cwd = self.root / 'Zwei "Öfen"'
        self.cwd.mkdir()
        self.screen = SCREEN.format(path=self.cwd)
        self.target = dict(pane_id="w12:p9", terminal_id="term", agent="codex", name="hf-test")
        self.blocked = dict(self.target, agent_status="blocked", interactive_ready=False, name=None)
        self.active = dict(self.target, agent_status="idle", interactive_ready=True)
        self.keys = []
        self.entries = 0
        self.options = ["--model", "gpt-xyz", "--no-daemon", "--sandbox", "read-only", "--ask-for-approval", "never"]

    def rpc(self, expected, *args):
        if expected == "agent_info":
            return {"agent": self.active if self.keys and not self.stuck else self.blocked}
        if expected == "text":
            self.assertEqual(args[2], self.target["pane_id"])
            self.assertIn("visible", args)
            self.entries += 1
            if self.keys and not self.stuck:
                return "Ask Codex to do anything"
            return self.screen if self.entries == 1 else self.again
        if expected == "ok":
            self.keys.append(args)
            return {"type": "ok"}
        self.fail(expected)

    def verify(self, again=None, stuck=False):
        self.stuck = stuck
        self.again = self.screen if again is None else again
        with patch("herdr_link._call", side_effect=self.rpc), patch("session_runner.check"):
            link.bind_agent(self.target, self.cwd, self.root, self.options)

    def test_only_exact_fresh_restricted_choice(self):
        self.verify()
        self.assertEqual(self.keys, [("agent", "send-keys", "w12:p9", "enter")])

    def test_changed_or_unknown_dialog_is_never_confirmed(self):
        for other in (
            self.screen.replace("Open restricted", "Trust and continue"),
            self.screen.replace("Öfen", "Fremd"),
            self.screen + "\nAllow command?",
            "Approve?",
            "",
        ):
            with self.subTest(other=other[-20:]), self.assertRaises(RuntimeError):
                self.entries = 0
                self.verify(again=other)
            self.assertFalse(self.keys)

    def test_no_retry_of_keys_when_dialog_does_not_change(self):
        with patch("herdr_start.time.monotonic", side_effect=[0, 1, 2, 33]), self.assertRaises(RuntimeError):
            self.verify(stuck=True)
        self.assertEqual(len(self.keys), 1)

    def test_profile_marks_exact_codex_cwd_untrusted(self):
        home = self.root / "home"
        home.mkdir()
        mb.client({"kind": "codex"}, {}, home, 13451, "abc", self.cwd)
        config = (home / ".codex/config.toml").read_text()
        self.assertIn('trust_level = "untrusted"', config)
        self.assertNotIn('trust_level = "trusted"', config)
        self.assertIn('Zwei \\"Öfen\\"', config)

    def test_path_spaces_and_user_selection_must_match(self):
        from herdr_start import restricted

        self.assertFalse(restricted(self.screen.replace('Zwei "', 'Zwei"'), self.cwd))
        self.assertFalse(restricted(self.screen.replace("›", ""), self.cwd))
        self.assertTrue(restricted(self.screen.replace('Zwei "', 'Zwei\n  "'), self.cwd))
        self.assertTrue(restricted(self.screen.replace("Zwei", "Zw\n  ei"), self.cwd))
