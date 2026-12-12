"""Freigaben, Meldungen, Projektgrenzen und nachvollziehbare Übernahmen mit synthetischen Konten."""

import json
from pathlib import Path
from unittest.mock import patch

from test_leitstand import DeskBase

import budget
import control
import ledger
import watch


class ApprovedRoutes(DeskBase):
    def config(self, *args):
        return self.run_hf("zugang", "--projekt", "A", "--bestaetigt", *args)

    def test_confirmations_follow_actual_access_not_merely_the_role(self):
        key = self.new("A")
        self.run_hf("start", key)
        meta = self.run_hf("meta", "--bestaetigt")
        self.outputs[meta["name"]] = f"HF_PLAN {meta['channel']} 1 ARBEIT {key} entwickler HF_ENDE"
        first = self.run_hf("vorschlaege")[0]
        self.assertIn("Denkstufe medium", first["start"])
        self.assertIn("unbekannt", first["start"])
        self.config("--profil", "ALPHA", "--anfragen", "5", "--rolle", "entwickler=4", "--budgetname", "Nord")
        second = self.run_hf("vorschlaege")[0]
        for word in ("Budgetname Nord", "ALPHA", "übrig 4"):
            self.assertIn(word, second["start"])
        self.assertNotEqual(first["code"], second["code"])
        self.run_hf("modelle", "--denkstufe", "entwickler=high")
        for code in (first["code"], second["code"]):
            with self.assertRaisesRegex(ValueError, "abgelaufen"):
                self.run_hf("freigeben", code)
        proposal = self.run_hf("vorschlaege")[0]
        self.assertIn("Denkstufe high", proposal["start"])
        session = self.run_hf("freigeben", proposal["code"])["session"]
        self.assertEqual(session["zugang"], self.run_hf("brief", key)["zugang"])
        self.assertEqual(session["denkstufe"], "high")
        self.assertNotIn("ALPHA", json.dumps(self.prompts))
        self.assertNotIn("ALPHA", (self.root / "A/factory/Auftraege" / (key + ".json")).read_text())

    def test_exhaustion_blocks_launch_and_followups_but_preserves_handoff(self):
        self.config("--anfragen", "1")
        key, s = self.worker()
        spec = json.loads((Path(s["runner"]) / "start.json").read_text())
        budget.check(spec["ticket"], reserve=True)
        before = len(self.prompts)
        result = self.run_hf("leitstand", "--einmal", "--bestaetigt", "--anfordern")
        self.assertIn("Budget", result[0]["meldung"])
        self.assertEqual(result[0]["messwerte"]["api_anfragen_rest"], 0)
        self.assertEqual(result[0]["messwerte"]["budget_prozent"], 100)
        self.assertIn("Budget", self.board.get(key)["handoff"]["reason"])
        self.assertEqual(len(self.prompts), before)
        self.run_hf("abmelden", key, "--beendet")
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertEqual(len(self.panes), 1)
        self.run_hf("ersatz", "--lokal", "local/demo")
        requested = self.run_hf("brief", key, "--uebernehmen", "lokal")
        self.assertEqual(requested["zugang"]["art"], "lokal")
        next_session = self.run_hf("sitzung", key, "--uebernehmen", "lokal", "--bestaetigt")["session"]
        self.assertEqual(next_session["cwd"], s["cwd"])
        self.assertIn("Budget", next_session["wechsel"]["grund"])
        self.assertEqual(next_session["wechsel"]["freigabe"], "direkt")

    def test_project_and_meta_are_independently_blocked(self):
        self.config("--anfragen", "0")
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.run_hf("orchestrator", "A", "--bestaetigt")
        self.assertEqual(self.panes, [])
        self.run_hf("zugang", "--meta", "--anfragen", "0", "--bestaetigt")
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.run_hf("meta", "--bestaetigt")
        self.run_hf("orchestrator", "B", "--bestaetigt")
        self.assertEqual(len(self.panes), 1)

    def test_cloud_leader_never_gets_local_project_inbox_or_issue_updates(self):
        self.run_hf("ersatz", "--lokal", "local/test")
        self.config("--modus", "lokal")
        key = self.new("A")
        self.run_hf("start", key)
        other = self.new("B")
        self.assertEqual([row["id"] for row in self.run_hf("meta")["auftraege"]], [other])
        remote = self.run_hf("meta", "--bestaetigt")
        self.assertIn(other, self.prompts[-1][1])
        self.assertNotIn(key, self.prompts[-1][1])
        with self.assertRaisesRegex(ValueError, "lokalen Meta"):
            self.run_hf("melden", key, "--bestaetigt")
        self.outputs[remote["name"]] = f"HF_PLAN {remote['channel']} 1 ARBEIT {key} entwickler HF_ENDE"
        self.assertFalse(any("code" in row for row in self.run_hf("vorschlaege")))
        local = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.assertEqual(local["resolved"], "local/test")
        self.prompts.clear()
        notices = [dict(id=key, projekt="A", hinweis="Privat"), dict(id=other, projekt="B", hinweis="Allgemein")]
        self.assertFalse(list(watch.inform(self.board, {}, notices)))
        self.assertEqual({name for name, msg in self.prompts if "Privat" in msg}, {local["name"]})
        self.assertEqual({name for name, msg in self.prompts if "Allgemein" in msg}, {remote["name"]})
        self.run_hf("meta", "--beendet")
        self.run_hf("zugang", "--meta", "--modus", "lokal", "--bestaetigt")
        self.assertEqual(self.run_hf("meta", "--bestaetigt")["resolved"], "local/test")
        self.assertIn(key, self.prompts[-1][1])

    def test_model_switch_with_reason_logged_on_project_branch_only(self):
        key, original = self.worker()
        self.run_hf("abmelden", key, "--beendet")
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        request = f"HF_PLAN {lead['channel']} 1 WECHSEL {key} codex Kontingent knapp HF_ENDE"
        self.outputs[lead["name"]] = request
        proposal = self.run_hf("vorschlaege")[0]
        self.assertIn("test-only", proposal["start"])
        code = proposal["code"]
        next_session = self.run_hf("freigeben", code)["session"]
        self.assertEqual(next_session["wechsel"], dict(von=original["resolved"], cli="opencode",
                                                      grund="Kontingent knapp", freigabe=code))
        handoff = ledger.git(self.root / "A", "show", f"factory/stand:factory/Handoffs/{key}.md")
        for text in ("Kontingent knapp", "Freigabe " + code, "Denkstufe · medium"):
            self.assertIn(text, handoff)
        for text in ("zugang.json", "HF_OPENAI", original["home"], "profil"):
            self.assertNotIn(text, handoff)
        self.assertFalse(ledger.git(self.root / "A", "ls-tree", "HEAD", "factory"))

    def test_switch_to_local_before_delivery_revokes_pending_cloud_notice(self):
        self.run_hf("meta", "--bestaetigt")
        self.prompts.clear()
        def switch(leader):
            self.config("--modus", "lokal")
            return dict(agent_status="idle", interactive_ready=True)
        notices = [dict(id="one", projekt="A", hinweis="Privat")]
        state = {}
        with patch("herdr_link.inspect", side_effect=switch):
            result = list(watch.inform(self.board, state, notices))
        self.assertIn("geändert", result[0]["hinweis"])
        self.assertFalse(state["unklar"])
        self.assertFalse(self.prompts)

    def test_budget_warning_requests_only_one_handoff(self):
        self.config("--anfragen", "10")
        key, s = self.worker()
        spec = json.loads((Path(s["runner"]) / "start.json").read_text())
        for _ in range(9):
            budget.check(spec["ticket"], reserve=True)
        self.prompts.clear()
        for _ in range(2):
            self.run_hf("leitstand", "--einmal", "--bestaetigt", "--anfordern")
        self.assertEqual(len(self.prompts), 1)
        self.assertIn("HANDOFF", self.prompts[0][1])
        stat = self.run_hf("statistik")[0]
        self.assertEqual(stat["zugang"]["rest"], 1)
        self.assertEqual(stat["budget_prozent"], 90)

    def test_routing_change_during_launch_prevents_prompt(self):
        key = self.new("A")
        self.run_hf("start", key)
        def change(expected, *args):
            result = self.rpc(expected, *args)
            if expected == "silent":
                self.config("--anfragen", "0")
            return result
        with patch("herdr_link._call", side_effect=change), self.assertRaisesRegex(ValueError, "geändert"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertFalse(self.prompts)
        self.assertFalse(self.board.get(key)["session"]["submitted"])

    def test_currently_active_leader_cant_spend_after_new_limits(self):
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.config("--anfragen", "0")
        with self.assertRaisesRegex(ValueError, "geändert"):
            budget.check_session(lead)
        self.assertTrue(list(watch.inform(self.board, {}, [dict(id="one", projekt="A")])))
        self.assertEqual(len(self.prompts), 1)
        self.run_hf("orchestrator", "A", "--beendet")
        self.assertFalse(control.read(control.location(self.board, "A")[1]))

    def test_provider_billing_stop_never_requires_another_paid_model_response(self):
        key, session = self.worker()
        (Path(session["runner"]) / "zahlen.json").write_text('{"anfragen": 2, "anbieter_stopp": 1}')
        self.prompts.clear()
        self.run_hf("leitstand", "--einmal", "--bestaetigt", "--anfordern")
        self.assertFalse(self.prompts)
        self.assertIn("Abrechnungsproblem", self.board.get(key)["handoff"]["reason"])
        self.assertTrue(self.run_hf("statistik")[0]["gesperrt"])
