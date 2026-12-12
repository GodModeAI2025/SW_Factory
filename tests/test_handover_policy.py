"""Reported cost, provider, workload and the session identity must stay independent."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from test_leitstand import DeskBase

import usage


class HandoverPolicy(DeskBase):
    def test_codex_development_uses_bound_author_and_read_only_report_survives(self):
        key, _ = self.worker()
        self.run_hf("abmelden", key, "--beendet")
        s = self.run_hf("sitzung", key, "--uebernehmen", "codex", "--bestaetigt")["session"]
        spec = json.loads((Path(s["runner"]) / "start.json").read_text())
        self.assertEqual(spec["identity"], {"author": "A", "email": "a@example.invalid"})
        self.assertEqual(s["home"], str(Path(s["runner"]) / "home"))
        self.assertTrue((Path(s["home"]) / ".agents/skills/hf-entwicklung/SKILL.md").is_file())
        self.agent[s["name"]].update(tokens={"input_tokens": "321", "garbage": "private value"}, agent_status="done")
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} HANDOFF Prüfen HF_ENDE"
        self.run_hf("leitstand", "--einmal")
        history = self.run_hf("statistik", "--verlauf", "--projekt", "A")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[-1]["messwerte"], {"input_tokens": 321})
        self.assertEqual(history[-1]["zustand"], "beendet")
        self.assertNotIn("private value", json.dumps(history))
        self.assertFalse(self.run_hf("statistik", "--verlauf", "--projekt", "B"))

    def test_disappearing_skill_is_not_a_valid_installation(self):
        from shutil import copy2, copytree

        import setup_factory

        package = self.root.parent / "bad"
        package.mkdir()
        original = Path(__file__).resolve().parents[1]
        for name in ("hf", "AGENTS.md", ".hf-root", ".gitignore", "betrieb.json"):
            copy2(original / name, package / name)
        for file in original.glob("*.py"):
            copy2(file, package)
        for folder in ("00-Skills", "01-ADRs"):
            copytree(original / folder, package / folder)
        (package / "00-Skills/hf-meta/SKILL.md").rename(package / "missing")
        dest = self.root.parent / "target"
        with patch.object(setup_factory, "ROOT", package), patch.object(setup_factory, "APP", package):
            with self.assertRaises(ValueError):
                setup_factory.install(dest)
        self.assertFalse(dest.exists())

    def test_profile_and_control_files_are_isolated_after_archive(self):
        key = self.new("A")
        self.run_hf("archivieren", key, "--bestaetigt")
        self.run_hf("projekt", "A", "--wechsel", "--lokal", "--autor", "Z", "--email", "z@example.invalid")
        self.assertFalse(self.run_hf("leitstand", "--einmal"))
        self.assertEqual(self.run_hf("projekte")[0]["author"], "Z")


class Limits(unittest.TestCase):
    def test_reported_budget_exhaustion_takes_precedence_over_a_missing_percentage(self):
        q = usage.quota({"rateLimits": {"rateLimitReachedType": "rate_limit_reached"}}, 0)
        self.assertEqual(q["verbraucht"], 100)
