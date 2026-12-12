"""Herdr 0.9.1 CLI-Vertrag. Alle ausführbaren Attrappen sind temporär."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import herdr_link as link

FAKE = r"""
import json,os,sys,shlex
from pathlib import Path
root=Path(__file__).parent
args=sys.argv[1:]
with (root/"calls").open("a") as out:
    print(json.dumps(args),file=out)
step=args[1]
if os.environ.get("TEST_FAIL")==step:sys.exit("DO_NOT_DISCLOSE")
if os.environ.get("TEST_OVERRIDE")==step:
    print(os.environ["TEST_RESPONSE"])
    sys.exit(0)
if step=="create":
    result={"type":"workspace_created","root_pane":{"pane_id":"w17:p98","terminal_id":"t98"}}
elif step=="read":
    print("Ask Codex to do anything")
    sys.exit(0)
elif step=="run":
    assert args[:3]==["pane","run","w17:p98"]
    path=Path(shlex.split(args[3])[-1])
    spec=json.loads(path.read_text())
    data={"target":spec["target"],"args":spec["args"]}
    if os.environ.get("TEST_DRIFT"):data["args"]=[]
    (path.parent/"bereit.json").write_text(json.dumps(data))
    sys.exit(0)
else:
    target=json.loads((root/"session-hf-42/start.json").read_text())["target"]
    target.update(agent_status="idle",interactive_ready=True)
    if step=="get":target.update(name=None)
    if step=="rename":assert args[2:]==["w17:p98","hf-42"]
    result={"type":"agent_prompted" if step=="prompt" else "agent_info","agent":target}
print(json.dumps({"result":result}))
"""


class HerdrLinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cwd = self.root / "Test für Herdr"
        self.cwd.mkdir()
        self.session = self.root / "session-hf-42"
        self.pack = self.session / "opencode"
        (self.pack / "skills").mkdir(parents=True)
        self.cli = self.root / "herdr"
        self.cli.write_text("#!" + sys.executable + "\n" + FAKE)
        self.cli.chmod(0o700)
        for k in ("opencode", "codex"):
            (self.root / k).symlink_to("/usr/bin/false")
        self.log = self.root / "calls"
        self.log.touch()
        for ctx in (
            patch.dict(
                os.environ,
                {
                    "PATH": str(self.root),
                    "HERDR_ENV": "1",
                    "HERDR_PANE_ID": "w1:p1",
                    "HF_LOKAL_PORT": "11434",
                    "HF_OPENAI_API_KEY": "test-only",
                },
                clear=True,
            ),
            patch("process_guard.available"),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.defaults = dict(
            cwd=self.cwd,
            name="hf-42",
            kind="codex",
            model="codex-test",
            role="tester",
            prompt="SECRET_PROMPT",
            session_dir=self.session,
        )

    def launch(self, **change):
        return link.launch(**(self.defaults | change))

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()]

    def names(self):
        return [x[1] for x in self.calls()]

    def clear(self):
        self.log.write_text("")
        for file in ("bereit.json", "start.json"):
            (self.session / file).unlink(missing_ok=True)

    def spec(self):
        return json.loads((self.session / "start.json").read_text())

    def test_records_pane_then_binds_guarded_agent_before_literal_prompt(self):
        def remember(pane):
            self.assertEqual(self.names(), ["create"])
            self.assertEqual(pane, "w17:p98")

        prompt = 'Wörtlich: $(false)\n"$HOME"'
        pane = self.launch(
            kind="opencode",
            model="local/sonnet",
            role="entwickler",
            agent="build",
            developer=True,
            skill_dir=self.pack,
            prompt=prompt,
            on_pane=remember,
            identity=dict(author="Alex", email="a@example.invalid"),
        )
        self.assertEqual(pane, "w17:p98")
        self.assertEqual(self.names(), ["create", "run", "get", "rename", "prompt"])
        self.assertEqual(self.calls()[-1], ["agent", "prompt", "hf-42", prompt])
        self.assertNotIn(prompt, str(self.calls()[:-1]))
        self.assertNotIn("test-only", str(self.calls()))
        self.assertEqual(self.calls()[0][3], str(self.session))
        self.assertEqual(self.spec()["args"], ["--model", "local/sonnet", "--agent", "build"])
        self.assertEqual(self.spec()["identity"]["author"], "Alex")
        self.assertEqual(self.spec()["cwd"], str(self.cwd))
        self.assertTrue(self.calls()[1][-1].startswith("exec "))

    def test_opencode_plan_requires_a_provider_model_and_distinct_session(self):
        args = dict(kind="opencode", role="architekt", agent="plan", skill_dir=self.pack, model="local/opus")
        for change in (
            dict(agent=None),
            dict(agent="other"),
            dict(model=None),
            dict(model="opus"),
            dict(skill_dir=self.cwd),
            dict(identity={"author": "A\n", "email": "a@example.invalid"}),
            dict(role="meta"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.launch(**(args | change))
        self.assertFalse(self.calls())
        self.launch(**args)
        self.assertEqual(self.spec()["args"], ["--model", "local/opus", "--agent", "plan"])

    def test_codex_requires_fixed_model_and_read_only_without_approvals(self):
        with self.assertRaises(ValueError):
            self.launch(model=None)
        self.assertFalse(self.calls())
        self.launch()
        self.assertEqual(
            self.spec()["args"],
            ["--model", "codex-test", "--no-daemon", "--sandbox", "read-only", "--ask-for-approval", "never"],
        )

    def test_missing_session_before_workspace(self):
        for key in ("HERDR_ENV", "HERDR_PANE_ID"):
            with patch.dict(os.environ, {key: ""}), self.assertRaises(RuntimeError):
                self.launch()
        self.assertFalse(self.calls())

    def test_unsafe_arguments_have_no_side_effects(self):
        for change in (
            dict(cwd=self.cli),
            dict(name="A"),
            dict(name="z" * 33),
            dict(kind="shell"),
            dict(prompt=" "),
            dict(prompt="a\0b"),
            dict(prompt="\x1b[A"),
            dict(model="--flag"),
            dict(on_pane="bad"),
            dict(session_dir=None),
            dict(developer=True),
            dict(role="prueflauf"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.launch(**change)
        self.assertFalse(self.calls())

    def stops(self, step, **env):
        self.clear()
        with patch.dict(os.environ, env), self.assertRaises(RuntimeError) as err:
            self.launch()
        for secret in ("SECRET_PROMPT", "DO_NOT_DISCLOSE", "test-only"):
            self.assertNotIn(secret, str(err.exception))
        order = ["create", "run", "get", "read", "rename", "prompt"]
        self.assertEqual(self.names(), order[: order.index(step) + 1])

    def test_missing_binary(self):
        self.cli.unlink()
        with self.assertRaisesRegex(RuntimeError, "Herdr"):
            self.launch()
        self.assertFalse(self.calls())

    def test_no_retry_of_writes_or_diagnostic_leak(self):
        for step in ("create", "run", "rename", "prompt"):
            with self.subTest(step=step):
                self.stops(step, TEST_FAIL=step)

    def test_invalid_pane_does_not_start_or_checkpoint(self):
        for pane in (
            None,
            {},
            {"pane_id": "wrong", "terminal_id": "t98"},
            {"pane_id": "w1:p1", "terminal_id": "t98"},
            {"pane_id": "w17:p98"},
        ):
            self.stops(
                "create",
                TEST_OVERRIDE="create",
                TEST_RESPONSE=json.dumps({"result": {"type": "workspace_created", "root_pane": pane}}),
            )

    def test_no_prompt_until_right_agent_is_ready(self):
        ready = dict(
            name="hf-42",
            agent="codex",
            pane_id="w17:p98",
            terminal_id="t98",
            agent_status="idle",
            interactive_ready=True,
        )
        for change in (
            dict(agent_status="blocked"),
            dict(interactive_ready=False),
            dict(name="other"),
            dict(agent="opencode"),
            dict(pane_id="w1:p1"),
            dict(terminal_id="other"),
        ):
            with self.subTest(change=change):
                response = json.dumps({"result": {"type": "agent_info", "agent": ready | change}})
                self.stops("rename", TEST_OVERRIDE="rename", TEST_RESPONSE=response)

    def test_malformed_receipt_is_not_success(self):
        for step, response in (
            ("create", "DO_NOT_DISCLOSE"),
            ("run", "{}"),
            ("prompt", '{"result":{}}'),
            ("prompt", "[]"),
        ):
            self.stops(step, TEST_OVERRIDE=step, TEST_RESPONSE=response)

    def test_changed_arguments_stop_before_model_prompt(self):
        self.stops("run", TEST_DRIFT="1")

    def test_wrong_recipient_is_never_retried(self):
        data = dict(name="hf-42", agent="codex", pane_id="w17:p98", terminal_id="t99")
        self.stops(
            "prompt",
            TEST_OVERRIDE="prompt",
            TEST_RESPONSE=json.dumps({"result": {"type": "agent_prompted", "agent": data}}),
        )

    def test_failing_checkpoint_stops_the_launch(self):
        def remember(_):
            raise OSError("DO_NOT_DISCLOSE")

        with self.assertRaises(RuntimeError) as err:
            self.launch(on_pane=remember)
        self.assertNotIn("DO_NOT_DISCLOSE", str(err.exception))
        self.assertEqual(self.names(), ["create"])
