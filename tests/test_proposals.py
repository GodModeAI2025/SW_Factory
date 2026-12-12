"""Kein Terminaltext wird zu einem auszuführenden Befehl."""

from unittest.mock import patch

from test_control import good
from test_leitstand import DeskBase


class Requests(DeskBase):
    def setUp(self):
        super().setUp()
        self.k = self.new("A")
        self.other = self.new("B")
        self.meta = self.run_hf("meta", "--bestaetigt")
        self.lead = self.run_hf("orchestrator", "A", "--bestaetigt")

    def suggest(self, leader, operation, index=1):
        self.outputs[leader["name"]] = f"HF_PLAN {leader['channel']} {index} {operation} HF_ENDE"
        return self.run_hf("vorschlaege")

    def test_only_own_leader_reaches_bound_action_no_auto_start(self):
        actions = self.suggest(self.lead, "START " + self.k)
        self.assertEqual(len(actions), 1)
        self.assertEqual(self.board.get(self.k)["status"], "BEREIT")
        token = actions[0]["code"]
        self.run_hf("freigeben", token)
        self.assertEqual(self.board.get(self.k)["status"], "AKTIV")
        with self.assertRaises(ValueError):
            self.run_hf("freigeben", token)
        actions = self.suggest(self.lead, "ARBEIT " + self.k + " entwickler", 2)
        self.assertFalse(self.board.get(self.k)["session"])
        self.run_hf("freigeben", actions[0]["code"])
        self.assertEqual(self.board.get(self.k)["session"]["role"], "entwickler")
        self.assertFalse(self.run_hf("vorschlaege"))

    def test_no_access_to_other_projects_or_shell(self):
        for op in (
            "START " + self.other,
            "DELEGIEREN " + self.k,
            "START " + self.k + " ; echo foo",
            "ARBEIT " + self.k + " meta",
            "PUSH " + self.k,
            'NEU ["B","T","Z",["a.py"]]',
        ):
            with self.subTest(op=op):
                self.assertFalse(any("code" in row for row in self.suggest(self.lead, op)))
        self.assertEqual(self.board.get(self.other)["status"], "BEREIT")

    def test_approval_is_invalidated_by_changed_request_or_job(self):
        token = self.suggest(self.meta, "START " + self.k)[0]["code"]
        self.suggest(self.meta, "START " + self.other)
        with self.assertRaises(ValueError):
            self.run_hf("freigeben", token)
        self.suggest(self.meta, "START " + self.k)
        self.run_hf("frage", self.k, "Weg?")
        with self.assertRaises(ValueError):
            self.run_hf("freigeben", token)
        self.assertEqual(self.board.get(self.k)["status"], "WARTET")

    def test_check_is_fresh_and_pressure_is_enforced_at_approval(self):
        token = self.suggest(self.meta, "START " + self.k)[0]["code"]
        self.metric = good(io_mbps=999999)
        with self.assertRaisesRegex(ValueError, "I/O"):
            self.run_hf("freigeben", token)
        self.assertFalse(self.board.get(self.k)["clone"])
        self.assertFalse(self.run_hf("vorschlaege"))

    def test_question_and_data_never_invoke_shell_or_grant_paths(self):
        row = self.suggest(self.meta, 'NEU ["A","Klein","$(false)",["test-2.py"]]')[0]
        self.assertEqual(len(self.board.all()), 2)
        item = self.run_hf("freigeben", row["code"])
        self.assertEqual(item["goal"], "$(false)")
        key = item["pending"]["key"]
        self.assertEqual(item["pending"]["thema"], "ziel")
        change = self.suggest(self.meta, "ANTWORT " + key + " Nord", 2)[0]
        self.run_hf("freigeben", change["code"])
        self.assertEqual(self.board.get(item["id"])["history"][0]["answer"], "Nord")
        self.assertFalse(self.run_hf("vorschlaege"))

    def test_model_pane_cannot_approve_its_own_suggestion(self):
        import os

        token = self.suggest(self.meta, "START " + self.k)[0]["code"]
        with patch.dict(os.environ, HERDR_PANE_ID=self.meta["pane"]), self.assertRaises(ValueError):
            self.run_hf("freigeben", token)
        self.assertFalse(self.board.get(self.k)["clone"])

    def test_planner_can_name_shared_resources_before_reservation(self):
        idea = 'NEU ["A","S","Z",["data.py"],["Simulator","port:9000"]]'
        row = self.suggest(self.meta, idea)[0]
        self.assertIn("code", row)
        other = self.run_hf("freigeben", row["code"])
        self.assertEqual(other["resources"], ["port:9000", "simulator"])
        for reply in ("Ziel", "Datei", "Sonderfall", "Test"):
            other = self.run_hf("antwort", other["pending"]["key"], reply)
        self.run_hf("start", other["id"])
        job = self.run_hf("neu", "B", "Andere App", "--ziel", "test", "--datei", "test.py", "--ressource", "Simulator")
        with self.assertRaisesRegex(ValueError, "Ressource"):
            self.run_hf("start", job["id"])
