"""Only the operator can ask and answer a personal question. No copy of a profile or automatic transfer."""

import json
from unittest.mock import patch

from test_leitstand import DeskBase

import ledger


class Personal(DeskBase):
    def setUp(self):
        super().setUp()
        self.key = self.run_hf("neu", "A", "Intern", "--ziel", "Vertraulicher Projektkontext",
                               "--datei", "private.py")["id"]
        self.args = ("persoenlich", self.key, "--frage", "Welche Randfälle hat eine leere Liste?")

    def test_preview_stays_manual_and_only_operator_returns_answer(self):
        previous = ledger.git(self.root / "A", "rev-parse", "factory/stand")
        preview = self.run_hf(*self.args)
        self.assertEqual(preview["status"], "Vorschau")
        self.assertIsNone(self.board.get(self.key)["pending"])
        self.assertEqual(ledger.git(self.root / "A", "rev-parse", "factory/stand"), previous)
        result = self.run_hf(*self.args, "--bestaetigt")
        self.assertEqual(result["vorlage"], preview["vorlage"])
        self.assertEqual(result["status"], "WARTET")
        self.assertEqual(self.run_hf("persoenlich", self.key), result)
        for text in ("private.py", "Projektkontext", str(self.root), self.key):
            self.assertNotIn(text, result["vorlage"])
        self.assertFalse(self.panes)
        self.assertFalse(self.prompts)
        question = result["kennung"]
        with patch("issue_bridge.publish", side_effect=AssertionError), self.assertRaisesRegex(ValueError, "Persönliche"):
            self.run_hf("senden", question, "Example/Repo", "3", "--erlaube", "Someone", "--bestaetigt")
        s = self.run_hf("meta", "--bestaetigt")
        self.assertNotIn("Randfälle", self.prompts[-1][1])
        self.outputs[s["name"]] = f"HF_PLAN {s['channel']} 1 ANTWORT {question} Überschreiben HF_ENDE"
        self.assertFalse(any("code" in row for row in self.run_hf("vorschlaege")))
        with self.assertRaises(ValueError):
            self.run_hf("antwort", question, "Bearer nicht-weiterreichen")
        answer = self.run_hf("antwort", question, "Leere Liste ausdrücklich testen.")
        self.assertEqual(answer["status"], "BEREIT")
        self.assertIsNone(answer["session"])
        self.assertEqual(len(self.panes), 1)
        record = json.loads(ledger.git(self.root / "A", "show", f"factory/stand:factory/Auftraege/{self.key}.json"))
        self.assertTrue(record["history"][0]["persoenlich"])
        self.assertNotIn("nicht-weiterreichen", str(record))
        self.run_hf("start", self.key)
        prompt = self.run_hf("brief", self.key)["prompt"]
        self.assertIn("Leere Liste ausdrücklich testen.", prompt)
        self.assertNotIn("Randfälle", prompt)

    def test_personal_codex_has_no_host_access_and_keeps_its_destination(self):
        preview = self.run_hf(*self.args, "--cli", "codex")
        self.assertIn("Codex", preview["hinweis"])
        self.assertFalse(self.board.get(self.key)["pending"])
        result = self.run_hf(*self.args, "--cli", "codex", "--bestaetigt")
        self.assertEqual(self.run_hf("persoenlich", self.key), result)
        with self.assertRaises(ValueError):
            self.run_hf("persoenlich", self.key, "--cli", "claude")
        self.assertEqual(result["vorlage"], preview["vorlage"])
        self.assertFalse(self.panes or self.prompts)

    def test_no_external_exchange_when_local_or_busy(self):
        self.run_hf("zugang", "--projekt", "A", "--modus", "lokal", "--bestaetigt")
        with self.assertRaisesRegex(ValueError, "lokalen Modellmodus"):
            self.run_hf(*self.args, "--bestaetigt")
        self.run_hf("zugang", "--projekt", "A", "--modus", "rollen", "--bestaetigt")
        self.run_hf("start", self.key)
        self.run_hf("sitzung", self.key, "--bestaetigt")
        with self.assertRaisesRegex(ValueError, "Sitzung"):
            self.run_hf(*self.args, "--bestaetigt")

    def test_credentials_never_become_a_personal_question(self):
        for secret in ("sk-ant-oat01-TEST", "GitHub_PAT_fake", "HF_OPENAI_API_KEY=probe", "TOKEN: demo"):
            with self.subTest(secret=secret), self.assertRaisesRegex(ValueError, "Zugangsdaten"):
                self.run_hf("persoenlich", self.key, "--frage", secret, "--bestaetigt")
        self.assertIsNone(self.board.get(self.key)["pending"])
