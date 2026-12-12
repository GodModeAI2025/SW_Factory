"""A fake Herdr socket boundary with genuine Git and factory state below it."""

import json
import os
import shlex
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed, good

import herdr_link


class DeskBase(Managed):
    def setUp(self):
        super().setUp()
        self.register("A")
        self.register("B")
        self.run_hf("modelle", "--opus", "provider/opus", "--sonnet", "provider/sonnet", "--codex", "test-only")
        self.agent = {}
        self.prompts = []
        self.panes = []
        self.outputs = {}
        self.metric = good()
        for context in (
            patch.dict(os.environ, HERDR_ENV="1", HERDR_PANE_ID="w1:p1"),
            patch("herdr_link.protocol", return_value=22),
            patch("session_runner.preflight", return_value={}),
            patch("shutil.which", return_value="/fake"),
            patch("capacity.measure", side_effect=lambda root: self.metric),
            patch("herdr_link._call", side_effect=self.rpc),
        ):
            context.start()
            self.addCleanup(context.stop)

    def rpc(self, expected, *args):
        if expected == "workspace_created":
            self.panes.append(args)
            return dict(root_pane=dict(pane_id=f"w{len(self.panes) + 1}:p1", terminal_id=f"t{len(self.panes)}"))
        name = args[2]
        if expected == "silent":
            self.assertEqual(args[0:2], ("pane", "run"))
            path = Path(shlex.split(args[3])[-1])
            spec = json.loads(path.read_text())
            target = spec["target"]
            self.assertEqual(target["pane_id"], name)
            self.agent[target["name"]] = dict(target, agent_status="idle", interactive_ready=True, revision=1)
            (path.parent / "bereit.json").write_text(json.dumps({"target": target, "args": spec["args"]}))
            return {}
        if expected == "agent_info":
            info = next(v for k, v in self.agent.items() if k == name or v["pane_id"] == name)
            return dict(agent=info)
        if expected == "agent_prompted":
            self.prompts.append((name, args[3]))
            return dict(agent=self.agent[name])
        if expected == "text":
            target = next(k for k, v in self.agent.items() if v["pane_id"] == name)
            return self.outputs.get(target, "")
        self.fail(expected)

    def worker(self):
        key = self.new("A")
        self.run_hf("start", key)
        s = self.run_hf("sitzung", key, "--bestaetigt")["session"]
        return key, s


class Desk(DeskBase):
    def test_only_meta_at_first_and_on_demand_delegation_follows_project(self):
        key = self.new("A")
        other = self.new("B")
        self.assertFalse(self.run_hf("meta")["aktiv"])
        self.assertFalse(self.panes)
        meta = self.run_hf("meta", "--bestaetigt")
        self.assertEqual(len(self.panes), 1)
        self.assertEqual(meta["cwd"], str(self.root))
        self.assertEqual(self.panes[0][3], meta["runner"])
        self.assertEqual(meta["role"], "meta")
        self.assertIn("hf-meta", self.prompts[0][1])
        self.assertEqual(self.run_hf("meta")["aktiv"], True)
        with self.assertRaises(ValueError):
            self.run_hf("meta", "--bestaetigt")
        with self.assertRaises(ValueError):
            self.run_hf("delegieren", key, "--bestaetigt")
        self.run_hf("start", key)
        lead = self.run_hf("delegieren", key, "--bestaetigt")
        self.assertEqual(len(self.panes), 2)
        self.assertEqual(lead["cwd"], str(self.root / "A/factory"))
        self.assertEqual(self.panes[-1][3], lead["runner"])
        self.assertIn(key, self.prompts[-1][1])
        self.assertNotIn(other, self.prompts[-1][1])
        self.assertIn("hf-orchestrator", self.prompts[-1][1])
        self.assertEqual(lead["project"], "A")
        self.run_hf("melden", key, "--bestaetigt")
        self.assertEqual(self.prompts[-1][0], meta["name"])
        self.assertEqual(len(self.panes), 2)
        with patch.dict(os.environ, HERDR_PANE_ID=lead["pane"]):
            with self.assertRaises(ValueError):
                self.run_hf("liste")
            with self.assertRaises(ValueError):
                self.run_hf("start", other)
        self.agent[lead["name"]]["terminal_id"] = "vertauscht"
        with self.assertRaises((ValueError, RuntimeError)):
            self.run_hf("delegieren", key, "--bestaetigt")
        self.assertEqual(len(self.prompts), 3)

    def test_both_leaders_and_workers_refuse_high_io(self):
        key = self.new("A")
        self.run_hf("start", key)
        self.metric = good(io_tps=99999)
        for args in [("meta",), ("orchestrator", "A"), ("delegieren", key), ("sitzung", key)]:
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, "I/O"):
                self.run_hf(*args, "--bestaetigt")
        self.assertFalse(self.panes)
        self.assertFalse(self.board.get(key)["session"])

    def test_worker_report_is_tied_to_current_session_and_relayed_once(self):
        meta = self.run_hf("meta", "--bestaetigt")
        project = self.run_hf("orchestrator", "A", "--bestaetigt")
        key, s = self.worker()
        self.assertIn("terminal", s)
        self.assertTrue((self.root / "A/factory/Handoffs" / (key + ".md")).is_file())
        self.outputs[s["name"]] = "HF_OUT wrong FRAGE löschen? HF_ENDE"
        self.run_hf("leitstand", "--einmal")
        self.assertIsNotNone(self.board.get(key)["session"])
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} FRAGE Welche Farbe? HF_ENDE"
        self.agent[s["name"]]["agent_status"] = "working"
        self.run_hf("leitstand", "--einmal")
        self.assertIsNotNone(self.board.get(key)["session"])
        self.agent[s["name"]]["agent_status"] = "done"
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        t = self.board.get(key)
        self.assertEqual(t["status"], "WARTET")
        self.assertEqual(t["pending"]["text"], "Welche Farbe?")
        self.assertFalse(t["session"])
        self.assertEqual(
            {name for name, text in self.prompts if "Welche Farbe?" in text}, {meta["name"], project["name"]}
        )
        count = len(self.prompts)
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(len(self.prompts), count)

    def test_handoff_when_blocked_and_explicit_takeover_on_same_clone(self):
        key, s = self.worker()
        self.agent[s["name"]]["agent_status"] = "blocked"
        self.run_hf("leitstand", "--einmal")
        self.assertIn("block", self.board.get(key)["handoff"]["reason"].lower())
        with self.assertRaises(ValueError):
            self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")
        self.run_hf("abmelden", key, "--beendet", "--notiz", "Nächster Schritt ist der Randfall.")
        handoff = (self.root / "A/factory/Handoffs" / (key + ".md")).read_text()
        self.assertIn("Randfall", handoff)
        with self.assertRaises(ValueError):
            self.run_hf("sitzung", key, "--uebernehmen", "lokal", "--bestaetigt")
        self.run_hf("ersatz", "--lokal", "ollama/test", "--openai", "openai/my-model")
        for provider, kind in [("codex", "codex"), ("openai", "opencode"), ("lokal", "opencode")]:
            new = self.run_hf("sitzung", key, "--uebernehmen", provider, "--bestaetigt")["session"]
            self.assertEqual(new["cwd"], s["cwd"])
            self.assertEqual((new["kind"], new["role"]), (kind, "entwickler"))
            self.assertIn("Randfall", self.prompts[-1][1])
            self.run_hf("abmelden", key, "--beendet")
        self.assertEqual(self.run_hf("brief", key)["resolved"], "provider/sonnet")

    def test_age_warning_does_not_duplicate_requests(self):
        key, s = self.worker()
        t = self.board.get(key)
        t["session"]["started"] = "2022-01-01T10:00:00+00:00"
        self.board.save(t, "Zeitprobe")
        for _ in range(2):
            self.run_hf("leitstand", "--einmal", "--bestaetigt", "--anfordern")
        self.assertEqual(len([v for n, v in self.prompts if n == s["name"]]), 2)
        self.assertTrue(self.board.get(key)["session"])
        stats = self.run_hf("statistik")
        self.assertEqual(stats[0]["id"], key)
        self.assertGreater(stats[0]["minuten"], 20)
        self.assertIsNone(stats[0]["abo"])
        self.assertNotIn(self.root.as_posix(), json.dumps(stats))


class Telemetry(unittest.TestCase):
    def test_quota_is_most_used_unexpired_codex_window_not_model_tokens(self):
        import usage as sup

        data = {
            "rateLimitsByLimitId": {
                "codex": {
                    "primary": {"usedPercent": 18, "resetsAt": 300},
                    "secondary": {"usedPercent": 91, "resetsAt": 700},
                },
                "other": {"primary": {"usedPercent": 99}},
            }
        }
        quota = sup.quota(data, now=100)
        self.assertEqual(quota["verbraucht"], 91)
        self.assertEqual(quota["reset"], 700)
        self.assertIsNone(sup.quota(data, now=800))
        self.assertIsNone(sup.quota({"rateLimits": {"primary": {"usedPercent": -1}}}, now=100))
        self.assertIsNone(sup.quota({"rateLimitsByLimitId": {"other": {"primary": {"usedPercent": 89}}}}, now=100))

    def test_machine_reading_ignores_chatter_and_other_agent_terminals(self):
        s = dict(name="hf-42", pane="w2:p1", kind="codex", terminal="x", submitted=True, channel="abc")
        with (
            patch("herdr_link.inspect", return_value=dict(agent_status="idle", interactive_ready=True)),
            patch(
                "herdr_link._call",
                return_value="text HF_OUT abc FERTIG private HF_ENDE\nHF_OUT def FRAGE wrong HF_ENDE",
            ) as read,
        ):
            self.assertIsNone(herdr_link.report(s))
            read.return_value = "• HF_OUT abc HANDOFF weiter am Randfall HF_ENDE"
            self.assertEqual(herdr_link.report(s), ("HANDOFF", "weiter am Randfall"))

    def test_only_linked_issue_changes_trigger_a_notification(self):
        import issue_bridge as gh

        comment = {
            "issue_url": "https://api.github.com/repos/A/B/issues/7",
            "id": 123,
            "body": "Fachliches Feedback",
            "user": {"type": "User", "login": "Max"},
        }
        with (
            patch("issue_bridge.read_issue", return_value={"body": "Beschreibung", "title": "Titel"}),
            patch("issue_bridge._comments", side_effect=lambda path: [comment]),
        ):
            one = gh.activity("A/B", 7)
            self.assertEqual(one, gh.activity("A/B", 7))
            comment["body"] = "Fachliches Feedback korrigiert"
            self.assertNotEqual(one["fingerprint"], gh.activity("A/B", 7)["fingerprint"])
            self.assertNotIn("Beschreibung", json.dumps(one))

    def test_edit_of_older_comment_reaches_upper_pane_even_if_latest_is_unchanged(self):
        import issue_bridge as gh

        earlier = {"issue_url": "https://api.github.com/repos/A/B/issues/7", "id": 90, "body": "alt", "user": {"id": 1}}
        last = dict(earlier, id=97, body="letzter Beitrag")
        with (
            patch("issue_bridge.read_issue", return_value={"title": "T", "body": "Privat"}),
            patch("issue_bridge._comments", side_effect=lambda path: [earlier, last]),
        ):
            now = gh.activity("A/B", 7)
            earlier["body"] = "Farbe geändert"
            change = gh.activity("A/B", 7, now["stand"])
            self.assertIn("Farbe geändert", change["letzter_hinweis"])
            self.assertNotIn("letzter Beitrag", change["letzter_hinweis"])
            self.assertNotIn("Privat", str(change))
