"""Role resolution must match both the real native skill tree and the submitted instructions."""

import importlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

ROOT = Path(__file__).resolve().parents[1] / "00-Skills"


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("skill_library"), "Zentraler Skill-Lader fehlt.")
        self.lib = importlib.import_module("skill_library")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "Test mit Umlauten ä"
        self.out.mkdir()
        self.source = self.root / "meine Skills"
        shutil.copytree(ROOT, self.source)

    def plan(self, role=None, state="AKTIV", files=None, extra=()):
        return self.lib.select(files or ["test.py"], state, role, extra, self.source)

    def configure(self, key, value):
        file = self.source / "rollen.json"
        data = json.loads(file.read_text())
        data["rollen"]["entwickler"][key] = value
        file.write_text(json.dumps(data))

    def test_role_defaults_exclude_other_roles(self):
        a, b, c, d = self.plan("architekt"), self.plan(), self.plan(None, "GETESTET"), self.plan("reviewer", "GETESTET")
        self.assertEqual(
            [(v["role"], v["kind"], v["model"]) for v in (a, b, c, d)],
            [
                ("architekt", "opencode", "opus"),
                ("entwickler", "opencode", "sonnet"),
                ("tester", "codex", None),
                ("reviewer", "codex", None),
            ],
        )
        for p, skill in zip([a, b, c, d], ["hf-architektur", "hf-entwicklung", "hf-tests", "hf-review"]):
            self.assertEqual(set(p["skills"]), {"hf-basis", "hf-python", skill})
        for name in ("entwickler", "architekt"):
            with self.assertRaises(ValueError):
                self.plan(name, "GETESTET")

    def test_changes_in_central_directory_apply_only_on_next_selection(self):
        p = self.plan()
        source = self.source / "hf-python" / "SKILL.md"
        source.write_text(source.read_text() + "\nNutzerzusatz\n")
        self.configure("modell", "opus")
        self.lib.stage(p, self.out)
        old = self.out / "skills/hf-python/SKILL.md"
        self.assertNotIn("Nutzerzusatz", old.read_text())
        current = self.plan()
        self.assertEqual(current["model"], "opus")
        self.assertNotEqual(p["digest"], current["digest"])
        self.assertIn("Nutzerzusatz", current["instructions"])

    def test_codex_sees_only_expected_native_files_and_keeps_existing_project_rules(self):
        folder = self.out / ".agents/skills/existing"
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("Mein Skill")
        p = self.plan("tester", "GETESTET", ["A.swift", "B.SWIFT", "test.ts"])
        self.lib.stage(p, self.out)
        self.assertEqual(
            sorted(x.name for x in folder.parent.iterdir()), ["existing", "hf-basis", "hf-swift", "hf-tests", "hf-web"]
        )
        self.assertEqual((folder / "SKILL.md").read_text(), "Mein Skill")
        self.assertFalse((self.out / ".claude").exists())

    def test_new_skill_and_resources_can_be_selected_without_editing_python(self):
        skill = self.source / "meine-regel"
        refs = skill / "references"
        refs.mkdir(parents=True)
        (refs / "sample.md").write_text("zusatz")
        (skill / "SKILL.md").write_text(
            "---\nname: meine-regel\ndescription: Projektregel für Probe\n---\nSonderfall prüfen.\n"
        )
        self.configure("skills", ["hf-entwicklung", "meine-regel"])
        current = self.plan(extra=["meine-regel"])
        self.lib.stage(current, self.out)
        self.assertEqual(current["skills"].count("meine-regel"), 1)
        self.assertTrue("Sonderfall prüfen." in current["instructions"])
        self.assertEqual((self.out / "skills/meine-regel/references/sample.md").read_text(), "zusatz")

    def test_unknown_or_broken_bindings_never_fall_back_to_other_roles(self):
        for r in ("sonnet", "admin", "../x"):
            with self.assertRaises(ValueError):
                self.plan(r)
        for k, v, undo in (
            ("modell", "mit leerzeichen", "sonnet"),
            ("cli", "shell", "opencode"),
            ("skills", ["../privat"], ["hf-entwicklung"]),
            ("skills", ["fehlt"], ["hf-entwicklung"]),
        ):
            self.configure(k, v)
            with self.assertRaises(ValueError):
                self.plan()
            self.configure(k, undo)
        (self.source / "hf-basis/SKILL.md").write_text("---\nname: fremd\ndescription: X\n---\nY")
        with self.assertRaises(ValueError):
            self.plan()

    def test_no_source_escape_or_link_to_outside_target(self):
        a = self.out / "skills"
        a.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.lib.stage(self.plan(), self.out)
        self.assertFalse((self.root / "skills").exists())
        (self.source / "hf-python/links").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.plan()

    def test_collision_never_overwrites_or_partially_installs(self):
        p = self.plan("tester", "GETESTET")
        dest = self.out / ".agents/skills/hf-tests"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("original")
        with self.assertRaises(ValueError):
            self.lib.stage(p, self.out)
        self.assertEqual((dest / "SKILL.md").read_text(), "original")
        self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_local_replacement_never_accepts_a_cloud_provider_or_endpoint(self):
        for value in ["anthropic/claude-opus-xyz", "openai/my-model", "example/test", "local/x/y", "local/x@y/z"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.lib.replacements(self.source, lokal=value)
        for provider in ("local", "lokal", "ollama"):
            value = provider + "/test:12b"
            self.assertEqual(self.lib.replacements(self.source, lokal=value)["lokal"], value)
        with self.assertRaises(ValueError):
            self.lib.replacements(self.source, openai="openai/x/y")

    def test_duplicate_keys_in_rules_rejected(self):
        path = self.source / "rollen.json"
        path.write_text('{"rollen": {},' + path.read_text()[1:])
        with self.assertRaises(ValueError):
            self.plan()

    def test_exact_models_require_matching_families_and_retain_mapping(self):
        self.assertIsNone(self.plan()["resolved"])
        f = self.source / "rollen.json"
        old = f.read_bytes()
        with self.assertRaises(ValueError):
            self.lib.models(self.source, "provider/sonnet-2", "provider/opus-2")
        self.assertEqual(f.read_bytes(), old)
        self.lib.models(self.source, "provider/opus-2", "provider/sonnet-2")
        self.assertEqual(self.plan("architekt")["resolved"], "provider/opus-2")
        self.assertEqual(self.plan()["resolved"], "provider/sonnet-2")
        self.assertIsNone(self.plan("tester")["resolved"])

    def test_explicit_extra_skill_never_mixes_role_instructions(self):
        with self.assertRaises(ValueError):
            self.plan("tester", "GETESTET", extra=["hf-entwicklung"])
        with self.assertRaises(ValueError):
            self.plan("architekt", "AKTIV", extra=["hf-review"])

    def test_headline_alone_does_not_override_invalid_default(self):
        file = self.source / "rollen.json"
        cfg = json.loads(file.read_text())
        cfg["standard"]["GETESTET"] = "entwickler"
        file.write_text(json.dumps(cfg))
        with self.assertRaises(ValueError):
            self.plan(None, "GETESTET")
