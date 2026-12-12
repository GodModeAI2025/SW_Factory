"""Regression cases for contention, local account changes and interrupted delivery."""

from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed, good
from test_leitstand import DeskBase

import factory
import jobs


class Recovery(DeskBase):
    def test_no_prompt_after_pressure_changed_during_agent_start(self):
        key = self.new("A")
        self.run_hf("start", key)

        def pressure(expected, *args):
            result = self.rpc(expected, *args)
            if expected == "silent":
                self.metric = good(io_mbps=700)
            return result

        with patch("herdr_link._call", side_effect=pressure), self.assertRaisesRegex(ValueError, "I/O"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertFalse(self.prompts)
        self.assertFalse(self.board.get(key)["session"]["submitted"])
        self.assertTrue(self.board.get(key)["session"]["terminal"])

    def test_edited_handoff_and_changed_clone_block_reuse(self):
        key, s = self.worker()
        self.run_hf("abmelden", key, "--beendet")
        clone = Path(s["cwd"])
        (clone / "test.py").write_text("a=1")
        with self.assertRaisesRegex(ValueError, "Übergabe"):
            self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")
        self.run_hf("handoff", key)
        (clone / "test.py").write_text("a=2")
        with self.assertRaisesRegex(ValueError, "Übergabe"):
            self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")
        self.run_hf("handoff", key)
        handoff = self.root / "A/factory/Handoffs" / (key + ".md")
        handoff.write_text("manuelle Änderung")
        with self.assertRaises(ValueError):
            self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")
        self.assertEqual(handoff.read_text(), "manuelle Änderung")

    def test_ambiguous_lead_delivery_is_not_replayed(self):
        self.run_hf("meta", "--bestaetigt")
        self.new("A")

        def broken(expected, *args):
            result = self.rpc(expected, *args)
            if expected == "agent_prompted":
                return {"agent": {}}
            return result

        with patch("herdr_link._call", side_effect=broken):
            self.run_hf("leitstand", "--einmal", "--bestaetigt")
            self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(len(self.prompts), 2)

    def test_inbox_changed_comment_and_blocked_project_reach_meta(self):
        meta = self.run_hf("meta", "--bestaetigt")
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.agent[lead["name"]]["agent_status"] = "blocked"
        key = self.new("A")
        t = self.board.get(key)
        t["issue"] = {"url": "https://github.com/Test/A/issues/1"}
        self.board.save(t, "verknüpft")
        with (
            patch("issue_ops.github"),
            patch(
                "issue_bridge.activity", return_value={"fingerprint": "f1", "anzahl": 1, "letzter_hinweis": "neue Info"}
            ),
        ):
            self.run_hf("leitstand", "--einmal", "--bestaetigt")
            self.assertEqual(self.prompts[-1][0], meta["name"])
            self.assertIn("neue Info", self.prompts[-1][1])
            self.assertIn("block", self.prompts[-1][1].lower())
            self.agent[lead["name"]]["agent_status"] = "idle"
            self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertIn("neue Info", next(p for n, p in self.prompts[2:] if n == lead["name"]))
        self.assertEqual(self.board.get(key)["status"], "BEREIT")

    def test_api_rate_triggers_handoff_but_unrelated_subscription_does_not(self):
        key, _ = self.worker()
        self.run_hf("abmelden", key, "--beendet")
        s = self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")["session"]
        with patch("supervision.codex_quota", return_value={"verbraucht": 91}) as probe:
            self.run_hf("leitstand", "--einmal", "--codex-abo", "--bestaetigt", "--anfordern")
            probe.assert_not_called()
            self.assertNotIn("angefordert", self.board.get(key)["session"])
            (Path(s["runner"]) / "zahlen.json").write_text('{"limit_prozent": 93}')
            self.run_hf("leitstand", "--einmal", "--bestaetigt", "--anfordern")
        self.assertIn("API-Ratenlimit", self.board.get(key)["handoff"]["reason"])
        self.assertEqual(self.prompts[-1][0], s["name"])
        self.assertIn("HANDOFF", self.prompts[-1][1])

    def test_overlapping_launch_and_concurrent_check_fail_before_creating_a_lane(self):
        key = self.new("A")
        with jobs.lock(self.board.home / "slots.lock"):
            with self.assertRaises(RuntimeError):
                self.run_hf("start", key)
        self.assertIsNone(self.board.get(key)["clone"])

    def test_staged_manual_skill_without_commit_must_be_resolved_first(self):
        path = self.root / "00-Skills/hf-meta/SKILL.md"
        path.write_text(path.read_text() + "\nNeue fachliche Vorgabe.\n")
        with self.assertRaisesRegex(ValueError, "sichern"):
            self.run_hf("meta", "--bestaetigt")
        self.assertFalse(self.panes)
        self.run_hf("sichern")
        self.run_hf("meta", "--bestaetigt")
        self.assertIn("Neue fachliche Vorgabe", self.prompts[-1][1])


class ProfileTests(Managed):
    def test_working_copy_has_its_own_author_even_with_env_and_active_other_project(self):
        self.register("A")
        self.register("B")
        a = self.new("A")
        b = self.new("B")
        with patch("capacity.measure", return_value=good()):
            self.run_hf("start", a)
            self.run_hf("start", b)
        with self.assertRaises(ValueError):
            self.run_hf("projekt", "A", "--wechsel", "--lokal", "--autor", "Z", "--email", "z@example.invalid")
        self.run_hf("archivieren", a, "--bestaetigt")
        self.run_hf("projekt", "A", "--wechsel", "--lokal", "--autor", "Z", "--email", "z@example.invalid")
        self.assertEqual(self.board.get(a)["status"], "ARCHIVIERT")
        self.assertEqual(self.board.get(b)["status"], "AKTIV")
        self.assertEqual(self.board.get(a)["profile"]["author"], "A")
        self.assertEqual(factory.git(self.board.get(b)["clone"], "config", "--local", "user.name"), "B")

    def test_very_long_history_is_bounded_and_current_goal_is_never_truncated(self):
        self.register()
        key = self.new()
        t = self.board.get(key)
        t["notes"] = ["Note " + str(i) + "·" + "x" * 2600 for i in range(130)] + ["Aktueller Stand"]
        data = factory.brief(t)["prompt"]
        self.assertIn("Aktueller Stand", data)
        self.assertNotIn("Note 0·", data)
        self.assertIn("Test grün", data)
        self.assertLess(len(data.encode()), 56000)
