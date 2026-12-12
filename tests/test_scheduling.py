"""Wartende Aufträge überstehen einen Neustart. Keine zweite Sitzung bei unklarem Prozessende."""

from pathlib import Path
from unittest.mock import patch

from test_control import good
from test_leitstand import DeskBase

import scheduling
import jobs


class Scheduling(DeskBase):
    def follow(self, key, text="Bitte den Sonderfall prüfen."):
        return self.run_hf("fortsetzen", key, "--text", text, "--bestaetigt")

    def test_follow_keeps_exact_conversation_and_does_not_duplicate_a_submission(self):
        key, s = self.worker()
        current = self.follow(key)["session"]
        for field in ("name", "channel", "home", "pane", "terminal", "denkstufe", "resolved"):
            self.assertEqual(s[field], current[field])
        self.assertIn("Sonderfall", self.prompts[-1][1])
        self.assertTrue(current["fortsetzung"]["empfangen"])
        self.assertNotIn("Sonderfall", str(current))
        with self.assertRaisesRegex(ValueError, "bereits übermittelt"):
            self.follow(key)
        self.assertEqual((len(self.panes), len(self.prompts)), (1, 2))
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} FERTIG Erledigt HF_ENDE"
        with self.assertRaisesRegex(ValueError, "Abschluss"):
            self.follow(key, "Noch etwas.")
        self.run_hf("leitstand", "--einmal")
        self.assertIsNone(self.board.get(key)["session"])

    def test_follow_checks_load_route_agent_and_input(self):
        key, s = self.worker()
        self.metric["io_mbps"] = 100000
        with self.assertRaises((ValueError, RuntimeError)):
            self.follow(key)
        self.metric = good()
        self.agent[s["name"]]["agent_status"] = "working"
        with self.assertRaisesRegex(ValueError, "bereit"):
            self.follow(key)
        self.agent[s["name"]]["agent_status"] = "idle"
        with self.assertRaisesRegex(ValueError, "Zugangsdaten"):
            self.follow(key, "token=example")
        self.run_hf("modelle", "--sonnet", "provider/new-sonnet")
        with self.assertRaisesRegex(ValueError, "Regelstand|Modellzugang"):
            self.follow(key)
        self.assertEqual(len(self.prompts), 1)

    def test_no_retry_after_unknown_receipt(self):
        key, _ = self.worker()
        with patch("herdr_link.follow", side_effect=RuntimeError("Herdr unterbrochen")), self.assertRaises(RuntimeError):
            self.follow(key)
        with self.assertRaisesRegex(ValueError, "Empfang unklar"):
            self.follow(key, "Anderer Text")
        self.assertEqual(len(self.prompts), 1)

    def test_project_lead_can_only_suggest_a_follow_up(self):
        key, worker = self.worker()
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.outputs[lead["name"]] = f"HF_PLAN {lead['channel']} 1 WEITER {key} Grenze prüfen. HF_ENDE"
        row, = self.run_hf("vorschlaege")
        self.assertEqual(len(self.prompts), 2)
        self.run_hf("freigeben", row["code"])
        self.assertEqual(self.prompts[-1][0], worker["name"])
        self.assertEqual(len(self.panes), 2)

    def enqueue(self, name, file):
        key = self.new(name, file)
        self.run_hf("einreihen", key, "--bestaetigt")
        return key

    def test_one_busy_ticket_does_not_interrupt_unrelated_reservations(self):
        first = self.enqueue("A", "kasse.py")
        second = self.enqueue("B", "export.py")
        with jobs.lock(self.board.home / (first + ".lock")):
            rows = self.run_hf("warteschlange", "--bestaetigt")
        self.assertIn("Wartet", rows[0]["reservierung"])
        self.assertEqual(self.board.get(first)["status"], "BEREIT")
        self.assertEqual(self.board.get(second)["status"], "AKTIV")

    def test_queue_skips_conflicts_and_reserves_in_a_later_desk_without_model(self):
        actual = self.new("A", "kasse.py")
        self.run_hf("start", actual)
        first = self.enqueue("A", "kasse.py")
        second = self.enqueue("B", "kasse.py")
        rows = self.run_hf("warteschlange")
        self.assertEqual([r["id"] for r in rows], [first, second])
        self.assertIn("Wartet", rows[0]["reservierung"])
        self.assertIn("möglich", rows[1]["reservierung"])
        self.run_hf("leitstand", "--einmal")
        self.assertFalse(self.board.get(second)["clone"])
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertFalse(self.board.get(first)["clone"])
        self.assertEqual(self.board.get(second)["status"], "AKTIV")
        self.run_hf("pause", actual)
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(self.board.get(first)["status"], "AKTIV")
        self.assertEqual(self.run_hf("warteschlange"), [])
        self.assertFalse(self.prompts or self.panes)

    def test_queue_rechecks_pressure_and_does_not_run_cancelled_work(self):
        self.metric = good(io_mbps=700)
        key = self.enqueue("A", "app.py")
        row, = self.run_hf("warteschlange", "--bestaetigt")
        self.assertIn("I/O", row["reservierung"])
        self.assertIsNone(self.board.get(key)["clone"])
        self.run_hf("austragen", key)
        self.metric = good()
        self.assertEqual(self.run_hf("warteschlange", "--bestaetigt"), [])
        self.assertFalse(self.board.get(key)["clone"])
        self.run_hf("einreihen", key, "--bestaetigt")
        self.run_hf("frage", key, "Welche Farbe?")
        self.assertFalse(self.run_hf("warteschlange"))

    def test_changed_basis_blocks_reuse(self):
        key = self.enqueue("A", "app.py")
        with patch("board.head", return_value="0" * 40):
            result = self.run_hf("warteschlange", "--bestaetigt")
        self.assertIn("Projektbasis", result[0]["reservierung"])
        self.assertIsNone(self.board.get(key)["clone"])

    def test_unreachable_pane_is_not_proof_of_shutdown(self):
        key, s = self.worker()
        self.assertEqual(self.run_hf("wiederanlauf", key)["zustand"], "verbunden")
        self.agent[s["name"]]["terminal_id"] = "unrelated"
        self.assertEqual(self.run_hf("wiederanlauf", key)["zustand"], "unklar")
        with self.assertRaises(ValueError):
            self.run_hf("wiederanlauf", key, "--bestaetigt")
        self.assertTrue(self.board.get(key)["session"])
        self.assertFalse((Path(s["runner"]) / "stopp").exists())

    def test_crash_recovery_preserves_edits_and_never_automatically_reopens_a_pane(self):
        key, s = self.worker()
        change = Path(s["cwd"]) / "test.py"
        change.write_text("wert = 99")
        root = Path(s["runner"])
        (root / "beendet").write_text("Beendet\n")
        row = self.run_hf("wiederanlauf")[0]
        self.assertEqual(row["zustand"], "unterbrochen")
        self.run_hf("wiederanlauf", key, "--bestaetigt")
        item = self.board.get(key)
        self.assertIsNone(item["session"])
        self.assertEqual(item["handoff"]["head"], s["head"])
        self.assertTrue(item["handoff"]["offen"])
        self.assertEqual(change.read_text(), "wert = 99")
        self.assertEqual(len(self.panes), 1)
        self.assertEqual(self.run_hf("wiederanlauf", key)["zustand"], "reserviert")
        self.assertIn("Unterbrechung", self.run_hf("brief", key)["prompt"])

    def test_recovery_rejects_marker_from_another_directory(self):
        key, s = self.worker()
        foreign = self.root / "beendet"
        foreign.write_text("Beendet\n")
        (Path(s["runner"]) / "beendet").symlink_to(foreign)
        self.assertEqual(scheduling.inspect(self.board, self.board.get(key))["zustand"], "unklar")
        with self.assertRaises(ValueError):
            self.run_hf("wiederanlauf", key, "--bestaetigt")
