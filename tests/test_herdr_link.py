"""Herdr 0.9.1 CLI contract tests. PATH contains only a temporary executable."""

import importlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

FAKE_HERDR = r"""
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with Path(__file__).with_name("calls").open("a") as out:
    print(json.dumps(args), file=out)
step = args[1]
agent = {"name":"hf-42", "agent":os.environ["TEST_KIND"], "agent_status":"idle",
         "terminal_id":"t98", "interactive_ready":True, "pane_id":"w17:p98",
         "workspace_id":"w17", "tab_id":"w17:t1", "focused":False, "revision":1}
result = {
    "create": {"type":"workspace_created", "workspace":{"workspace_id":"w17"},
               "tab":{"tab_id":"w17:t1"}, "root_pane":{"pane_id":"w17:p98", "terminal_id":"t98"}},
    "start": {"type":"agent_started", "agent":agent, "argv":[agent["agent"], *args[8:]]},
    "prompt": {"type":"agent_prompted", "agent":agent},
}[step]
if os.environ.get("TEST_FAIL") == step:
    sys.exit("DO_NOT_DISCLOSE")
if os.environ.get("TEST_OVERRIDE") == step:
    print(os.environ["TEST_RESPONSE"])
    sys.exit(0)
print(json.dumps({"id":"cli:test", "result":result}))
"""


class HerdrLinkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cwd = self.root / "Test für Herdr"
        self.cwd.mkdir()
        self.pack = self.root / "OpenCode Sitzung"
        (self.pack / "skills").mkdir(parents=True)
        self.cli = self.root / "herdr"
        self.cli.write_text(f"#!{sys.executable}\n" + FAKE_HERDR)
        self.cli.chmod(0o700)
        self.log = self.root / "calls"
        self.log.touch()
        env = patch.dict(
            os.environ,
            {
                "PATH": str(self.root),
                "HERDR_ENV": "1",
                "HERDR_PANE_ID": "w1:p1",
                "TEST_KIND": "codex",
                "TEST_FAIL": "",
                "TEST_OVERRIDE": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.assertIsNotNone(importlib.util.find_spec("herdr_link"), "Herdr-Adapter fehlt")
        self.launch = importlib.import_module("herdr_link").launch

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_records_new_pane_before_start_and_sends_one_literal_prompt_by_name(self):
        def remember(pane):
            with self.log.open("a") as out:
                print(json.dumps(["remember", pane]), file=out)

        prompt = 'Prüfe "A & B".\nWörtlich: $(false) und $HOME'
        os.environ["TEST_KIND"] = "opencode"
        pane = self.launch(
            self.cwd,
            "hf-42",
            "opencode",
            prompt,
            "local/sonnet",
            remember,
            agent="build",
            skill_dir=self.pack,
            identity={"author": "Alex A", "email": "a@example.org"},
        )
        self.assertEqual(pane, "w17:p98")
        self.assertEqual(
            self.calls(),
            [
                [
                    "workspace",
                    "create",
                    "--cwd",
                    str(self.cwd),
                    "--label",
                    "hf-42",
                    "--no-focus",
                    "--env",
                    f"OPENCODE_CONFIG_DIR={self.pack}",
                    "--env",
                    "GIT_AUTHOR_NAME=Alex A",
                    "--env",
                    "GIT_AUTHOR_EMAIL=a@example.org",
                    "--env",
                    "GIT_COMMITTER_NAME=Alex A",
                    "--env",
                    "GIT_COMMITTER_EMAIL=a@example.org",
                ],
                ["remember", "w17:p98"],
                [
                    "agent",
                    "start",
                    "hf-42",
                    "--kind",
                    "opencode",
                    "--pane",
                    "w17:p98",
                    "--",
                    "--model",
                    "local/sonnet",
                    "--agent",
                    "build",
                ],
                ["agent", "prompt", "hf-42", prompt],
            ],
        )

    def test_opencode_plan_requires_a_provider_model_and_a_session_directory(self):
        os.environ["TEST_KIND"] = "opencode"
        args = dict(
            cwd=self.cwd,
            name="hf-42",
            kind="opencode",
            prompt="Plan",
            model="local/opus",
            agent="plan",
            skill_dir=self.pack,
        )
        for invalid in (
            dict(agent=None),
            dict(agent="other"),
            dict(model=None),
            dict(model="opus"),
            dict(skill_dir=self.cwd),
            dict(identity={"author": "A\n", "email": "a@example.org"}),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.launch(**(args | invalid))
        self.assertEqual(self.calls(), [])
        self.launch(**args)
        self.assertEqual(self.calls()[1][-4:], ["--model", "local/opus", "--agent", "plan"])

    def test_codex_uses_read_only_without_approvals_even_with_an_explicit_model(self):
        for model in (None, "test-model"):
            with self.subTest(model=model):
                self.launch(self.cwd, "hf-42", "codex", "Review", model)
                self.assertNotIn("--env", self.calls()[-3])
                self.assertEqual(
                    self.calls()[-2],
                    [
                        "agent",
                        "start",
                        "hf-42",
                        "--kind",
                        "codex",
                        "--pane",
                        "w17:p98",
                        "--",
                        *(["--model", "test-model"] if model else []),
                        "--sandbox",
                        "read-only",
                        "--ask-for-approval",
                        "never",
                    ],
                )

    def test_refuses_missing_session_before_creating_a_workspace(self):
        for key in ("HERDR_ENV", "HERDR_PANE_ID"):
            with self.subTest(key=key), patch.dict(os.environ, {key: ""}):
                with self.assertRaises(RuntimeError):
                    self.launch(self.cwd, "hf-42", "codex", "Test")
                self.assertEqual(self.calls(), [])

    def test_unsafe_or_invalid_arguments_have_no_side_effects(self):
        defaults = dict(cwd=self.cwd, name="hf-42", kind="codex", prompt="Test")
        for invalid in (
            dict(cwd=self.cli),
            dict(name="A"),
            dict(name="z" * 33),
            dict(kind="shell"),
            dict(prompt="  "),
            dict(prompt="a\0b"),
            dict(prompt="\x1b[A"),
            dict(model="--extra-flag"),
            dict(on_pane="bad"),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.launch(**(defaults | invalid))
                self.assertEqual(self.calls(), [])

    def assert_stops_at(self, step, **env):
        self.log.write_text("")
        with patch.dict(os.environ, env), self.assertRaises(RuntimeError) as error:
            self.launch(self.cwd, "hf-42", "codex", "SECRET_PROMPT")
        for secret in ("SECRET_PROMPT", "DO_NOT_DISCLOSE"):
            self.assertNotIn(secret, str(error.exception))
        order = ["create", "start", "prompt"]
        self.assertEqual([cmd[1] for cmd in self.calls()], order[: order.index(step) + 1])

    def test_missing_cli_is_reported_without_starting_anything(self):
        self.cli.unlink()
        with self.assertRaisesRegex(RuntimeError, "[Hh]erdr"):
            self.launch(self.cwd, "hf-42", "codex", "Test")
        self.assertEqual(self.calls(), [])

    def test_no_retry_or_diagnostic_leak_on_any_nonzero_exit(self):
        for step in ("create", "start", "prompt"):
            with self.subTest(step=step):
                self.assert_stops_at(step, TEST_FAIL=step)

    def test_invalid_pane_does_not_start_an_agent_or_record_a_placeholder(self):
        for pane in (
            None,
            {},
            {"pane_id": "trockenlauf-pane", "terminal_id": "t98"},
            {"pane_id": "w1:p1", "terminal_id": "t98"},
            {"pane_id": "w17:p98"},
        ):
            with self.subTest(pane=pane):
                result = {"type": "workspace_created", "root_pane": pane}
                self.assert_stops_at("create", TEST_OVERRIDE="create", TEST_RESPONSE=json.dumps({"result": result}))

    def test_no_prompt_until_right_agent_is_ready_in_the_new_terminal(self):
        ready = {
            "name": "hf-42",
            "agent": "codex",
            "terminal_id": "t98",
            "pane_id": "w17:p98",
            "agent_status": "idle",
            "interactive_ready": True,
        }
        for change in (
            dict(agent_status="blocked"),
            dict(interactive_ready=False),
            dict(name="other"),
            dict(agent="opencode"),
            dict(pane_id="w1:p1"),
            dict(terminal_id="t99"),
        ):
            with self.subTest(change=change):
                result = {
                    "type": "agent_started",
                    "agent": ready | change,
                    "argv": ["codex", "--sandbox", "read-only", "--ask-for-approval", "never"],
                }
                self.assert_stops_at("start", TEST_OVERRIDE="start", TEST_RESPONSE=json.dumps({"result": result}))

    def test_error_or_malformed_acknowledgement_is_never_counted_as_success(self):
        for step, response in (
            ("create", "DO_NOT_DISCLOSE"),
            ("start", '{"error":{"code":"agent_not_ready"}}'),
            ("prompt", '{"result":{}}'),
            ("prompt", "[]"),
        ):
            with self.subTest(step=step, response=response):
                self.assert_stops_at(step, TEST_OVERRIDE=step, TEST_RESPONSE=response)

    def test_no_prompt_when_start_acknowledges_different_arguments(self):
        target = {
            "name": "hf-42",
            "agent": "codex",
            "terminal_id": "t98",
            "pane_id": "w17:p98",
            "agent_status": "idle",
            "interactive_ready": True,
        }
        response = {"result": {"type": "agent_started", "agent": target, "argv": ["codex"]}}
        self.assert_stops_at("start", TEST_OVERRIDE="start", TEST_RESPONSE=json.dumps(response))

    def test_receipt_for_another_terminal_is_not_valid_and_never_retried(self):
        target = {"name": "hf-42", "agent": "codex", "terminal_id": "t99", "pane_id": "w17:p98"}
        response = {"result": {"type": "agent_prompted", "agent": target}}
        self.assert_stops_at("prompt", TEST_OVERRIDE="prompt", TEST_RESPONSE=json.dumps(response))

    def test_failing_checkpoint_stops_the_launch(self):
        def remember(_):
            raise OSError("DO_NOT_DISCLOSE")

        with self.assertRaises(RuntimeError) as error:
            self.launch(self.cwd, "hf-42", "codex", "Test", on_pane=remember)
        self.assertNotIn("DO_NOT_DISCLOSE", str(error.exception))
        self.assertEqual([cmd[1] for cmd in self.calls()], ["create"])
