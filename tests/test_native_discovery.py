"""Opt-in local inventory of the native CLIs, without a model turn or a user profile."""

import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401


@unittest.skipUnless(os.getenv("HF_NATIVE_TEST") == "1", "Native CLI-Prüfung mit HF_NATIVE_TEST=1")
class NativeDiscovery(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("skill_library"), "Skill-Bibliothek fehlt")
        self.library = importlib.import_module("skill_library")
        scratch = tempfile.TemporaryDirectory(prefix="hf-native-")
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name).resolve()
        self.project = root / "Python Projekt"
        self.session = root / "OpenCode Sitzung"
        for folder in (self.project, self.session, root / "home", root / "codex", root / "tmp"):
            folder.mkdir()
        # Never pass the parent process's credentials, providers or agent hooks.
        self.env = {
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(root / "home"),
            "CODEX_HOME": str(root / "codex"),
            "OPENCODE_CONFIG_DIR": str(self.session),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "TMPDIR": str(root / "tmp"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_DEFAULT_PLUGINS": "1",
            "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
            "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
            "DO_NOT_TRACK": "1",
        }
        (root / "codex/config.toml").write_text(
            'cli_auth_credentials_store = "file"\ncheck_for_update_on_startup = false\n[analytics]\nenabled = false\n',
            encoding="utf-8",
        )
        self.cli("git", "init", "-q", "--template=", "-b", "main", cwd=self.project)
        (self.project / "example.py").write_text("value = 1\n", encoding="utf-8")

    def cli(self, name, *args, cwd):
        binary = shutil.which(name)
        self.assertIsNotNone(binary, f"{name} fehlt für die native Prüfung.")
        # OpenCode 1.18.9 can truncate large inventories when stdout is a pipe.
        with tempfile.TemporaryFile(dir=self.env["TMPDIR"]) as out:
            proc = subprocess.run(
                [binary, *args],
                cwd=cwd,
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, f"{name} konnte das Inventar nicht prüfen.")
            out.seek(0)
            return out.read().decode("utf-8")

    def opencode_skills(self):
        output = self.cli("opencode", "debug", "skill", "--pure", cwd=self.project)
        names = []
        for entry in json.loads(output):
            if entry["location"] == "<built-in>":
                continue
            name = entry["name"]
            self.assertEqual(Path(entry["location"]), self.session / "skills" / name / "SKILL.md")
            names.append(name)
        return names

    def codex_skills(self):
        output = self.cli("codex", "debug", "prompt-input", "-c", "skills.bundled.enabled=false", cwd=self.project)
        blocks = [
            part["text"]
            for item in json.loads(output)
            if item.get("role") == "developer"
            for part in item["content"]
            if "<skills_instructions>" in part.get("text", "")
        ]
        self.assertEqual(len(blocks), 1)
        self.assertIn(str(self.project / ".agents/skills"), blocks[0])
        choices = {p.name for p in self.library.DEFAULT.iterdir() if p.is_dir()}
        return [s for s in re.findall(r"^- ([^:\s]+): ", blocks[0], re.MULTILINE) if s in choices]

    def check_inventory(self, role, role_skill, inspect, status="AKTIV"):
        plan = self.library.select([] if status == "LEITUNG" else ["example.py"], status, role=role)
        self.assertIn(role_skill, plan["skills"])
        self.assertIn("hf-basis", plan["skills"])
        self.assertEqual("github-prior-art" in plan["skills"], status == "LEITUNG")
        self.assertEqual("hf-python" in plan["skills"], status != "LEITUNG")
        self.library.stage(plan, self.session if plan["kind"] == "opencode" else self.project)
        seen = inspect()
        self.assertCountEqual(seen, plan["skills"])
        self.assertNotIn("hf-swift", seen)
        roles = {"hf-meta", "hf-orchestrator", "hf-architektur", "hf-entwicklung", "hf-tests", "hf-review"}
        self.assertEqual(set(seen) & roles, {role_skill})

    def test_opencode_architekt(self):
        self.check_inventory("architekt", "hf-architektur", self.opencode_skills)

    def test_opencode_entwickler(self):
        self.check_inventory("entwickler", "hf-entwicklung", self.opencode_skills)

    def test_codex_tester(self):
        self.check_inventory("tester", "hf-tests", self.codex_skills)

    def test_codex_reviewer(self):
        self.check_inventory("reviewer", "hf-review", self.codex_skills, "GETESTET")

    def test_opencode_meta(self):
        self.check_inventory("meta", "hf-meta", self.opencode_skills, "LEITUNG")

    def test_opencode_orchestrator(self):
        self.check_inventory("orchestrator", "hf-orchestrator", self.opencode_skills, "LEITUNG")
