"""No shortcuts across identities, check the idle path and duplicate reads."""

from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed
from test_leitstand import DeskBase

import capacity
import journal_git
import watch


class Efficiency(Managed):
    def test_idle_without_leaders_needs_no_git_model_or_issue_access(self):
        self.register("A")
        self.new("A")
        with (
            patch("subprocess.run", side_effect=AssertionError),
            patch("herdr_link.follow", side_effect=AssertionError),
        ):
            records = watch.tick(self.board, {}, capacity.settings(self.root), issues=False)
        self.assertEqual(len(records), 1)

    def test_write_only_checks_full_binding_at_admission_and_compare_swap(self):
        self.register("A")
        key = self.new("A")
        with patch("journal_git.check_repo", wraps=journal_git.check_repo) as checks:
            self.board.save(self.board.get(key), "Messung")
        self.assertEqual(checks.call_count, 2)

    def test_confirmation_does_not_repeat_the_entire_git_tree_walk(self):
        self.register("A")
        key = self.new("A")
        with patch("journal_git.tree", wraps=journal_git.tree) as trees:
            self.board.save(self.board.get(key), "Messung")
        self.assertEqual(trees.call_count, 1)


class Notices(DeskBase):
    def test_statistics_reach_only_matching_leaders_without_new_prompt_per_token(self):
        meta = self.run_hf("meta", "--bestaetigt")
        own = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.run_hf("orchestrator", "B", "--bestaetigt")
        key, worker = self.worker()
        counter = Path(worker["runner"]) / "zahlen.json"
        counter.write_text('{"input_tokens": 234,"private":"no-value"}')
        notices = self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(notices[0]["messwerte"]["input_tokens"], 234)
        self.assertEqual(
            {name for name, text in self.prompts if "234" in text and "input_tokens" in text},
            {meta["name"], own["name"]},
        )
        self.assertNotIn("no-value", str(self.prompts))
        count = len(self.prompts)
        counter.write_text('{"input_tokens": 345}')
        notices = self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(notices[0]["messwerte"]["input_tokens"], 345)
        self.assertEqual(len(self.prompts), count)
        self.run_hf("melden", key, "--bestaetigt")
        self.assertIn('"input_tokens": 345', self.prompts[-1][1])
        counter.write_text('{"input_tokens": 456,"limit_prozent": 93}')
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(
            {name for name, text in self.prompts if '"input_tokens": 456' in text}, {meta["name"], own["name"]}
        )


class Overview(DeskBase):
    def test_leadership_sees_question_key_choices_and_decision_but_no_raw_issue(self):
        key = self.new("A")
        t = self.run_hf("frage", key, "Farbe?", "--option", "Grün", "--option", "Rot")
        question = t["pending"]["key"]
        rows = self.run_hf("meta")["auftraege"]
        self.assertEqual(rows[0].get("frage_id"), question)
        self.assertEqual(rows[0].get("optionen"), ["Grün", "Rot"])
        self.assertFalse(self.run_hf("orchestrator", "B")["auftraege"])
        self.run_hf("antwort", question, "Grün")
        rows = self.run_hf("orchestrator", "A")["auftraege"]
        self.assertEqual(rows[0].get("entscheidung"), "Grün")
        self.assertEqual(rows[0].get("beantwortet"), question)
        self.assertNotIn("optionen", rows[0])
        self.assertNotIn("issue", rows[0])

    def test_long_inbox_can_open_with_pending_question_first(self):
        work = [dict(projekt="A", id=str(n), status="BEREIT", titel="🔵" * 4000) for n in range(34)]
        work.append(dict(projekt="B", id="konkrete Frage", status="WARTET", frage="Farbe?", optionen=["Rot", "Gelb"]))
        with patch("control.summary", return_value=work):
            self.run_hf("meta", "--bestaetigt")
        text = self.prompts[-1][1]
        self.assertLess(len(text.encode()), 60000)
        self.assertIn("konkrete Frage", text)
        self.assertIn('"gesamt": 35', text)
        self.assertIn('"ausgelassen":', text)

    def test_oversize_prior_context_never_truncates_a_live_question_or_rebills_it(self):
        self.run_hf("meta", "--bestaetigt")
        self.prompts.clear()
        text = "🟠" * 4000
        row = dict(
            id="HF-ABCDEF01",
            projekt="A",
            letztes=text,
            titel=text,
            entscheidung=text,
            frage=text,
            frage_id="HF-ABCDEF01-Q2",
            optionen=["Rot", "Gelb"],
        )
        state = {}
        import json

        for _ in range(2):
            self.assertFalse(list(watch.inform(self.board, state, [row])))
        self.assertEqual(len(self.prompts), 1)
        message = self.prompts[0][1]
        self.assertIn("ausgelassene_felder", message)
        data = json.loads(message[message.index("[{") :])
        self.assertEqual(data[0]["frage"], text)
        self.assertEqual(data[0]["optionen"], ["Rot", "Gelb"])
