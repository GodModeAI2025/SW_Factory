"""Contract checks use the installed Herdr binary without opening a session."""

import json
import os
import shutil
import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

import _paths  # noqa: F401

import herdr_link
import proposals


class InstalledCLI(unittest.TestCase):
    @unittest.skipUnless(shutil.which("herdr"), "Herdr optional")
    def test_installed_herdr_has_the_acknowledgements_we_consume(self):
        self.assertTrue(hasattr(herdr_link, "protocol"), "Offline-Schemaprüfung fehlt")
        self.assertIsInstance(herdr_link.protocol(), int)

    def test_reject_schema_without_pane_data(self):
        self.assertTrue(hasattr(herdr_link, "check_schema"), "Schutz gegen Schemaänderungen fehlt")
        with self.assertRaises(RuntimeError):
            herdr_link.check_schema({"protocol": 22, "schemas": {}})

    @unittest.skipUnless(shutil.which("herdr"), "Herdr optional")
    def test_controller_cannot_start_without_known_readback(self):
        import json
        import subprocess

        schema = json.loads(subprocess.check_output(["herdr", "api", "schema", "--json"], timeout=10))
        del schema["schemas"]["success_response"]["$defs"]["PaneReadResult"]["properties"]["text"]
        with self.assertRaises(RuntimeError):
            herdr_link.check_schema(schema)


class CliOutput(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, HERDR_ENV="1", HERDR_PANE_ID="w1:p1")
        env.start()
        self.addCleanup(env.stop)
        self.s = dict(name="hf-42", pane="w2:p1", kind="codex", terminal="x", submitted=True, channel="abc")
        self.info = dict(
            pane_id="w2:p1", terminal_id="x", name="hf-42", agent="codex", agent_status="idle", interactive_ready=True
        )
        self.changed = False
        self.commands = []

    def cli(self, cmd, **kwargs):
        self.commands.append(cmd)
        if cmd[2] == "read":
            if self.changed:
                self.info["terminal_id"] = "another"
            return CompletedProcess(cmd, 0, self.raw, b"")
        self.assertEqual(cmd[2], "get")
        data = {"result": {"type": "agent_info", "agent": self.info}}
        return CompletedProcess(cmd, 0, json.dumps(data).encode(), b"")

    @patch("herdr_link.subprocess.run")
    def test_real_cli_format_is_raw_text_for_worker_and_leader(self, spy):
        spy.side_effect = self.cli
        self.raw = "• HF_OUT abc HANDOFF weiter am Randfall HF_ENDE\n".encode()
        self.assertEqual(herdr_link.report(self.s), ("HANDOFF", "weiter am Randfall"))
        self.assertEqual([cmd[2] for cmd in self.commands], ["get", "read", "get"])
        self.assertEqual(self.commands[1][3], self.s["pane"])
        self.raw = b"HF_PLAN abc 1 START HF-1234ABCD HF_ENDE"
        self.assertEqual(proposals.read(self.s), (1, "START HF-1234ABCD"))

    @patch("herdr_link.subprocess.run")
    def test_terminal_display_of_socket_json_is_not_a_valid_report(self, spy):
        spy.side_effect = self.cli
        self.raw = json.dumps(
            {"result": {"type": "pane_read", "read": {"pane_id": "w2:p1", "text": "HF_OUT abc FERTIG text HF_ENDE"}}}
        ).encode()
        self.assertIsNone(herdr_link.report(self.s))

    @patch("herdr_link.subprocess.run")
    def test_changed_terminal_during_read_rejected(self, spy):
        spy.side_effect = self.cli
        self.raw = b"HF_OUT abc FERTIG Meldung HF_ENDE"
        self.changed = True
        with self.assertRaisesRegex(RuntimeError, "Terminal"):
            herdr_link.report(self.s)
