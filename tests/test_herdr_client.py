"""Echte Herdr-CLI an einer temporären, inerten Testgegenstelle ohne Herdr-Server."""

import json
import os
import secrets
import shutil
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import herdr_link as link
import proposals


@unittest.skipUnless(os.getenv("HF_NATIVE_TEST") == "1", "Herdr-CLI mit lokaler Testschnittstelle")
class HerdrClient(unittest.TestCase):
    def setUp(self):
        binary = shutil.which("herdr")
        self.assertTrue(binary)
        tmp = tempfile.TemporaryDirectory(prefix="hf-", dir="/tmp")
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        addr = str(home / "test.sock")
        env = patch.dict(
            os.environ,
            {
                "HOME": str(home),
                "PATH": str(Path(binary).parent) + ":/usr/bin:/bin",
                "XDG_DATA_HOME": str(home),
                "XDG_CONFIG_HOME": str(home),
                "HERDR_SOCKET_PATH": addr,
                "HERDR_ENV": "1",
                "HERDR_PANE_ID": "w7:p8",
            },
            clear=True,
        )
        env.start()
        self.addCleanup(env.stop)
        self.s = dict(
            name="hf-probe-" + secrets.token_hex(4),
            pane="w99:p9",
            kind="codex",
            terminal="fixture",
            submitted=True,
            channel="abc",
        )
        self.agent = dict(
            name=self.s["name"],
            terminal_id="fixture",
            pane_id=self.s["pane"],
            agent="codex",
            agent_status="idle",
            interactive_ready=True,
        )
        self.proto = link.protocol()
        self.received = []
        self.text = ""
        reply = self.reply

        class Example(socketserver.StreamRequestHandler):
            def handle(self):
                self.connection.settimeout(3)
                message = json.loads(self.rfile.readline(65536))
                data = {"id": message["id"], "result": reply(message)}
                self.wfile.write((json.dumps(data) + "\n").encode())

        unix = socketserver.UnixStreamServer(addr, Example)
        self.addCleanup(unix.server_close)
        self.thread = threading.Thread(target=unix.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()
        self.addCleanup(unix.shutdown)

    def reply(self, message):
        key = message["id"]
        if key == "api-client:status":
            return dict(type="pong", version="0.9.1", protocol=self.proto)
        self.received.append(message)
        if key == "cli:agent:read":
            return {"type": "pane_read", "read": {"text": self.text, "pane_id": self.s["pane"]}}
        if key == "cli:agent:prompt":
            return {"type": "agent_prompted", "agent": self.agent}
        return {"type": "agent_info", "agent": self.agent}

    def test_terminal_response_and_proposal_are_visible_with_real_cli(self):
        self.text = "• HF_OUT abc HANDOFF Grün geprüft HF_ENDE\n"
        self.assertEqual(link.report(self.s), ("HANDOFF", "Grün geprüft"))
        self.assertEqual([x["id"] for x in self.received], ["cli:agent:get", "cli:agent:read", "cli:agent:get"])
        self.assertIn(self.s["pane"], str(self.received[1]))
        self.text = "HF_PLAN abc 1 START HF-B0123DEC HF_ENDE"
        self.assertEqual(proposals.read(self.s), (1, "START HF-B0123DEC"))
        self.text = "Hinweis ohne Kanal"
        self.assertIsNone(link.report(self.s))
        self.assertIsNone(proposals.read(self.s))

    def test_acknowledgement_is_for_the_bound_synthetic_agent(self):
        # Check that this CLI reached the disposable socket before sending any synthetic text.
        self.assertEqual(link.inspect(self.s), self.agent)
        self.assertEqual([item["id"] for item in self.received], ["cli:agent:get"])
        link.follow(self.s, "Test der fiktiven Sortierung")
        self.assertEqual(self.received[-1]["id"], "cli:agent:prompt")
        self.assertIn("Test der fiktiven Sortierung", str(self.received[-1]))
