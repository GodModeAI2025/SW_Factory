"""Lokale Modellattrappe. Nur die vom Betriebssystem erlaubte Loopback-Verbindung."""

import http.client
import json
import os
import shutil
import subprocess as sp
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
import test_streams

import budget
import meter
import model_bridge as mb
import process_guard as guard
import skill_library as library


@unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Geschützte lokale CLI-Proben")
class Native(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Beispiel"
        self.root.mkdir()
        (self.root / "AGENTS.md").write_text("Lokaler Test")
        self.area = self.root / "Zwei Projekte/.git/herdr-factory"
        self.area.mkdir(parents=True)
        self.calls = []
        # Even if the client ignores its proxy, the OS only allows this session's local endpoint.
        for item in [
            patch.dict(os.environ, HF_OPENAI_API_KEY="fixture", HF_ANTHROPIC_API_KEY="fixture", HF_LOKAL_PORT="11434"),
            patch("model_bridge.upstream", side_effect=self.endpoint),
        ]:
            item.start()
            self.addCleanup(item.stop)

    def endpoint(self, dest, body):
        self.calls.append((dest, json.loads(body)["model"]))
        self.payload = json.loads(body)

        if getattr(self, "success", False):
            return None, test_streams.response(dest)

        # Controlled rejection for negative tests.
        class Stub:
            status = 400

        return None, Stub()

    def prepare(self, role, model, takeover=False):
        stage = "LEITUNG" if role in library.LEADERS else "GETESTET" if role == "reviewer" else "AKTIV"
        plan = library.select([] if stage == "LEITUNG" else ["code.py"], stage, role)
        if takeover:
            plan.update(kind="codex")
        area = self.root / ".herdr-factory/zustand" if role == "meta" else self.area
        session = area / ("session-hf-" + role)
        self.home = session / "home"
        self.home.mkdir(mode=0o700, parents=True)
        self.env = guard.environment(self.home)
        if role == "meta":
            self.cwd = self.root
        elif role == "orchestrator":
            self.cwd = self.root / "Zwei Projekte/factory"
            self.cwd.mkdir(exist_ok=True)
            (self.cwd / "AGENTS.md").write_text("Projektleitung")
        else:
            parent = area / "HF-1234ABCD" if role == "entwickler" else session / "arbeit"
            self.cwd = parent / "Zwei Projekte"
            self.cwd.mkdir(parents=True)
            sp.run(["git", "init", "-q", "--template=", "-b", "main"], cwd=self.cwd, check=True)
            (self.cwd / "code.py").write_text("x = 1")
        self.skills = None
        if plan["kind"] == "opencode":
            self.skills = session / "opencode"
            self.skills.mkdir()
            self.env["OPENCODE_CONFIG_DIR"] = str(self.skills)
        library.stage(plan, self.home if takeover else self.skills or self.cwd)
        self.role = role
        self.kind = plan["kind"]
        ticket = None
        if getattr(self, "success", False):
            budget.initialize(area, "Zwei Projekte")
            with budget.locked(area, "Zwei Projekte") as (path, limits):
                limits["regeln"].update(anfragen=10, ausgabe=2048)
                path.write_text(json.dumps(limits))
            local = model.startswith("local/")
            ticket = dict(area=str(area), rule=budget.fingerprint(limits), project="Zwei Projekte", role=role,
                          profil=None if local else "STANDARD", effort="standard" if local else plan["denkstufe"],
                          output=None if local else 2048)
        self.server = mb.Server(mb.route(self.kind, model, ticket), session)
        self.addCleanup(self.server.server_close)
        self.server.timeout = 0.1
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()
        self.addCleanup(self.server.shutdown)
        mb.client(self.server.dest, self.env, self.home, self.server.server_port, self.server.channel, self.cwd)
        return plan

    def cli(self, *args, ok=True):
        binary = shutil.which(self.kind)
        cmd = guard.command([binary, *args], self.cwd, self.home, self.role, self.server.server_port, self.skills)
        with tempfile.TemporaryFile() as output:
            result = sp.run(
                cmd, cwd=self.cwd, env=self.env, stdin=sp.DEVNULL, stdout=output, stderr=sp.PIPE, timeout=25
            )
            output.seek(0)
            out = output.read().decode(errors="replace")
        if ok:
            self.assertEqual(result.returncode, 0, (self.role, result.stderr[-700:], out[-380:]))
        self.err = result.stderr[-700:]
        return out

    def test_inventory(self):
        for role in ["meta", "orchestrator", "architekt", "entwickler", "tester", "reviewer"]:
            with self.subTest(role=role):
                plan = self.prepare(role, "test-model" if role in ("tester", "reviewer") else "local/fixture")
                if self.kind == "opencode":
                    raw = self.cli("debug", "skill", "--pure")
                    seen = {item["name"] for item in json.loads(raw) if item["location"] != "<built-in>"}
                else:
                    raw = self.cli("debug", "prompt-input", "-c", "skills.bundled.enabled=false")
                    seen = {p.name for p in library.DEFAULT.iterdir() if p.is_dir() and ("- " + p.name + ": ") in raw}
                self.assertEqual(seen, set(plan["skills"]))

    def test_codex_developer_skills_in_private_home_only(self):
        plan = self.prepare("entwickler", "gpt-5.4", takeover=True)
        raw = self.cli("debug", "prompt-input", "-c", "skills.bundled.enabled=false")
        seen = {p.name for p in library.DEFAULT.iterdir() if p.is_dir() and ("- " + p.name + ": ") in raw}
        self.assertEqual(seen, set(plan["skills"]))
        self.assertIn(str(self.home / ".agents/skills"), raw)
        self.assertFalse((self.cwd / ".agents").exists())

    def check_reply(self, role, model):
        self.success = True
        self.prepare(role, model)
        if self.kind == "opencode":
            raw = self.cli("run", "--model", model, "--format", "json", "probe")
        else:
            raw = self.cli("exec", "--model", model, "--sandbox", "read-only", "--json", "probe")
        self.assertIn("HFOK", raw, (self.err, raw[-700:]))
        self.assertTrue(self.calls)
        ticket = self.server.dest["ticket"]
        if ticket["profil"]:
            claude = model.startswith("anthropic/")
            self.assertEqual(self.payload["output_config" if claude else "reasoning"]["effort"], ticket["effort"])
            self.assertLessEqual(self.payload["max_tokens" if claude else "max_output_tokens"], 2048)
            self.assertEqual(budget.check(ticket)["rest"], 10 - len(self.calls))
        else:
            self.assertEqual(budget.check(ticket), {})
        totals = meter.read({"runner": str(self.home.parent)})
        self.assertEqual(totals["input_tokens"], 10 * len(self.calls))
        self.assertEqual(totals["output_tokens"], 2 * len(self.calls))
        self.assertNotIn("HFOK", (self.home.parent / "zahlen.json").read_text())

    def test_codex_stream_to_completion_and_count(self):
        self.check_reply("tester", "gpt-5.4")

    def test_opencode_local_stream_to_completion_and_count(self):
        self.check_reply("entwickler", "local/fixture")

    def test_opencode_anthropic_stream_to_completion_and_count(self):
        self.check_reply("entwickler", "anthropic/claude-sonnet-4-6")

    def test_opencode_openai_stream_to_completion_and_count(self):
        self.check_reply("architekt", "openai/gpt-5.4")

    def test_only_local_model_for_opencode(self):
        self.prepare("entwickler", "local/fixture")
        raw = self.cli("run", "--model", "local/fixture", "--format", "json", "probe", ok=False)
        self.assertIn("fixture", [item[1] for item in self.calls], (self.err, raw[-700:]))

    def test_anthropic_route_with_local_stub(self):
        self.prepare("entwickler", "anthropic/claude-sonnet-4-5")
        raw = self.cli("run", "--model", "anthropic/claude-sonnet-4-5", "--format", "json", "probe", ok=False)
        self.assertIn("claude-sonnet-4-5", [item[1] for item in self.calls], (self.err, raw[-700:]))

    def test_openai_route_with_local_stub(self):
        self.prepare("architekt", "openai/gpt-5.4")
        raw = self.cli("run", "--model", "openai/gpt-5.4", "--format", "json", "probe", ok=False)
        self.assertIn("gpt-5.4", [item[1] for item in self.calls], (self.err, raw[-700:]))

    def test_only_local_model_for_codex(self):
        self.prepare("tester", "gpt-5.4")
        raw = self.cli("exec", "--model", "gpt-5.4", "--sandbox", "read-only", "--json", "probe", ok=False)
        self.assertIn("gpt-5.4", [item[1] for item in self.calls], (self.err, raw[-700:]))

    def test_no_forward_or_redirection(self):
        self.prepare("tester", "gpt-example")
        for path, body, status in [
            ("/v1/responses", {"model": "gpt-example"}, 400),
            ("/v1/responses?url=https://example.invalid", {"model": "gpt-example"}, 403),
            ("/v1/messages", {"model": "gpt-example"}, 403),
            ("/v1/responses", {"model": "another"}, 403),
            ("/v1/responses", {"model": "gpt-example", "tools": [{"type": "web_search"}]}, 403),
        ]:
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
            conn.request(
                "POST", "/" + self.server.channel + path, json.dumps(body), {"Content-Type": "application/json"}
            )
            with conn.getresponse() as resp:
                self.assertEqual(resp.status, status)
            conn.close()
        self.assertEqual(len(self.calls), 1)
