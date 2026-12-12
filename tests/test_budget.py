"""Meter admission at the real request boundary. No credentials, real models or external HTTP."""

import concurrent.futures
import hashlib
import http.client
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
import test_streams
from test_control import Managed

import budget
import model_bridge as mb
import skill_library as library


class Access(Managed):
    def setUp(self):
        super().setUp()
        self.register("A")
        self.register("B")
        self.run_hf("modelle", "--opus", "anthropic/claude-opus-xyz", "--sonnet", "anthropic/claude-sonnet-xyz",
                    "--codex", "gpt-xyz")
        self.directory = self.root / "A/.git/herdr-factory"
        self.path = self.directory / "zugang.json"

    def update(self, *args):
        return self.run_hf("zugang", "--projekt", "A", *args, "--bestaetigt")

    def get_ticket(self, role="entwickler", project="A"):
        stage = "LEITUNG" if role in library.LEADERS else "AKTIV"
        plan = budget.plan_for(self.board, project, library.select([], stage, role))
        return budget.ticket(self.board, project, plan)

    def test_require_confirmation_bounds_and_project_binding(self):
        before = self.path.read_bytes()
        for change in (["--anfragen", "-1"], ["--rolle", "meta=5"], ["--rolle", "x=offen"],
                       ["--rolle", "entwickler=4", "--rolle", "entwickler=2"],
                       ["--ausgabe", "0"], ["--profil", "PRIVATE-KEY"], ["--budgetname", "a\nb"]):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.update(*change)
        with self.assertRaises(ValueError):
            self.run_hf("zugang", "--projekt", "A", "--anfragen", "5")
        self.assertEqual(self.path.read_bytes(), before)
        self.path.write_bytes((self.root / "B/.git/herdr-factory/zugang.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "Projekt"):
            self.get_ticket()

    def test_atomic_project_and_role_caps_and_separate_meta(self):
        self.update("--anfragen", "9", "--rolle", "entwickler=6")
        t = self.get_ticket()

        def reserve(i):
            try:
                budget.check(t, reserve=True)
                return 1
            except ValueError as exc:
                self.assertIn("erschöpft", str(exc))
                return 0
        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            self.assertEqual(sum(pool.map(reserve, range(28))), 6)
        with self.assertRaisesRegex(ValueError, "erschöpft"):
            self.get_ticket()
        other = self.get_ticket("architekt")
        self.assertEqual(budget.check(other)["rest"], 3)
        for _ in range(3):
            budget.check(other, reserve=True)
        for role in ("architekt", "orchestrator", "tester"):
            with self.assertRaisesRegex(ValueError, "erschöpft"):
                self.get_ticket(role)
        self.assertEqual(self.run_hf("zugang", "--projekt", "B")["verbraucht"], {})
        self.assertEqual(self.run_hf("zugang", "--meta")["verbraucht"], {})
        self.assertNotIn("zugang.json", self.tracked())

    def test_existing_label_and_reservations_survive_the_new_name(self):
        state = json.loads(self.path.read_text())
        rules = state["regeln"]
        rules.pop("budgetname")
        rules.update(kostenstelle="Studio", anfragen=3)
        state["verbraucht"] = {"entwickler": 1}
        digest = hashlib.sha256(json.dumps([state["stand"], rules], sort_keys=True).encode()).hexdigest()
        self.path.write_text(json.dumps(state))
        before = self.path.read_bytes()
        view = self.run_hf("zugang", "--projekt", "A")
        self.assertEqual((view["budgetname"], view["rest"]), ("Studio", 2))
        self.assertNotIn("kostenstelle", view)
        self.assertEqual(self.path.read_bytes(), before)
        ticket = self.get_ticket()
        self.assertEqual(ticket["rule"], digest)
        self.assertEqual(budget.check(ticket, reserve=True)["rest"], 1)
        saved = json.loads(self.path.read_text())["regeln"]
        self.assertEqual(saved["budgetname"], "Studio")
        self.assertNotIn("kostenstelle", saved)
        self.assertEqual(self.update("--kostenstelle", "Kunst")["budgetname"], "Kunst")
        with self.assertRaisesRegex(ValueError, "geändert"):
            budget.check(ticket)
        self.assertEqual(self.update("--budgetname", "Schule")["rest"], 1)

    def test_ambiguous_label_does_not_change_limits(self):
        state = json.loads(self.path.read_text())
        state["regeln"].update(kostenstelle="Alt", budgetname="Neu")
        self.path.write_text(json.dumps(state))
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "Budgetname doppelt"):
            self.update("--anfragen", "1")
        self.assertEqual(before, self.path.read_bytes())

    def test_new_limit_counts_earlier_attempts_and_invalidates_old_session(self):
        ticket = self.get_ticket()
        budget.check(ticket, reserve=True)
        result = self.update("--anfragen", "1")
        self.assertEqual(result["rest"], 0)
        with self.assertRaisesRegex(ValueError, "geändert"):
            budget.check(ticket, reserve=True)
        self.update("--anfragen", "offen", "--rolle", "entwickler=offen")
        with self.assertRaisesRegex(ValueError, "geändert"):
            budget.check(ticket, reserve=True)
        self.assertEqual(budget.check(self.get_ticket())["rest"], None)
        self.assertEqual(self.update()["verbraucht"], {"entwickler": 1})

    def test_month_boundary_never_resets_on_backwards_or_corrupt_clock_data(self):
        self.update("--anfragen", "1")
        t = self.get_ticket()
        with patch("jobs.now", return_value="2099-12-31T23:59:59+00:00"):
            budget.check(t, reserve=True)
        with patch("jobs.now", return_value="2100-01-01T00:00:00+00:00"):
            self.assertEqual(budget.check(t)["rest"], 1)
            budget.check(t, reserve=True)
        with self.assertRaisesRegex(ValueError, "Budgetmonat"):
            budget.check(t, reserve=True)

    def test_missing_linked_or_invalid_counts_fail_closed(self):
        ticket = self.get_ticket()
        saved = self.path.with_suffix(".bak")
        self.path.rename(saved)
        with self.assertRaises(ValueError):
            budget.check(ticket, reserve=True)
        with self.assertRaisesRegex(ValueError, "Sicherung"):
            budget.initialize(self.directory, "A")
        with self.assertRaisesRegex(ValueError, "Sicherung"):
            self.update("--anfragen", "50")
        self.assertFalse(self.path.exists())
        self.path.symlink_to(saved)
        with self.assertRaises(ValueError):
            budget.check(ticket, reserve=True)
        self.path.unlink()
        for counts in ({"entwickler": False}, {"tester": -1}, {"meta": 1}):
            self.path.write_text(json.dumps(json.loads(saved.read_text()) | {"verbraucht": counts}))
            with self.assertRaises(ValueError):
                budget.check(ticket, reserve=True)

    def test_project_profile_never_falls_back_to_shared_host_key(self):
        self.update("--profil", "TEAM_A", "--budgetname", "STUDIO")
        ticket = self.get_ticket()
        env = dict(HF_ANTHROPIC_API_KEY="shared", CLAUDE_CODE_OAUTH_TOKEN="personal")
        with patch.dict(os.environ, env, clear=True):
            for token in ("", "personal", "sk-ant-oat01-test", "sk-ant-sid-test", "sk-ant-admin-test"):
                os.environ["HF_TEAM_A_ANTHROPIC_API_KEY"] = token
                with self.assertRaisesRegex(ValueError, "HF_TEAM_A_ANTHROPIC_API_KEY"):
                    mb.route("opencode", "anthropic/claude-sonnet-xyz", ticket)
            os.environ["HF_TEAM_A_ANTHROPIC_API_KEY"] = "bound-key"
            dest = mb.route("opencode", "anthropic/claude-sonnet-xyz", ticket)
            self.assertEqual(dest["key"], "HF_TEAM_A_ANTHROPIC_API_KEY")
            self.assertNotIn("bound-key", str(dest) + self.path.read_text())
            self.assertEqual(mb.route("opencode", "anthropic/claude-sonnet-xyz",
                                      self.get_ticket(project="B"))["key"], "HF_ANTHROPIC_API_KEY")

    def test_rolling_out_local_only_without_cloud_model_or_key(self):
        self.run_hf("ersatz", "--lokal", "local/demo")
        self.update("--modus", "lokal", "--anfragen", "0")
        for role in library.MODES:
            if role == "meta":
                continue
            with self.subTest(role=role):
                state = "LEITUNG" if role == "orchestrator" else "GETESTET" if role == "reviewer" else "AKTIV"
                plan = budget.plan_for(self.board, "A", library.select([], state, role))
                self.assertEqual((plan["resolved"], plan["kind"], plan["denkstufe"]), ("local/demo", "opencode", "standard"))
                ticket = budget.ticket(self.board, "A", plan)
                self.assertEqual(budget.check(ticket, reserve=True), {})
                with self.assertRaises(ValueError):
                    mb.route("codex", "my-model", ticket)
        with self.assertRaisesRegex(ValueError, "lokale"):
            budget.plan_for(self.board, "A", library.takeover(library.select([], "AKTIV"), "codex"))
        self.assertEqual(self.update()["verbraucht"], {})

    def test_reasoning_and_output_cap_at_final_provider_boundary(self):
        self.run_hf("modelle", "--denkstufe", "entwickler=low", "--denkstufe", "tester=xhigh")
        self.update("--ausgabe", "4096")
        for role, kind, model, section, key, level in (
            ("entwickler", "opencode", "anthropic/claude-sonnet-xyz", "output_config", "max_tokens", "low"),
            ("tester", "codex", "gpt-xyz", "reasoning", "max_output_tokens", "xhigh"),
            ("entwickler", "opencode", "openai/gpt-xyz", "reasoning", "max_output_tokens", "low"),
        ):
            with self.subTest(role=role), patch.dict(os.environ, HF_ANTHROPIC_API_KEY="t", HF_OPENAI_API_KEY="t"):
                dest = mb.route(kind, model, self.get_ticket(role))
                for requested, effective in [(100, 100), (5000, 4096), (None, 4096)]:
                    item = {"model": dest["model"], section: {"effort": "high"}}
                    if requested is not None:
                        item[key] = requested
                    data = json.loads(mb.check_body(dest, json.dumps(item).encode()))
                    self.assertEqual((data[section]["effort"], data[key]), (level, effective))
                with self.assertRaises(ValueError):
                    mb.check_body(dest, json.dumps({"model": dest["model"], section: []}).encode())

    def test_invalid_effort_changes_nothing(self):
        file = self.root / "00-Skills/rollen.json"
        old = file.read_bytes()
        for value in ("entwickler=unknown", "tester=max", "none=high", "meta=HIGH", "high"):
            with self.assertRaises(ValueError):
                self.run_hf("modelle", "--denkstufe", value)
            self.assertEqual(old, file.read_bytes())

    def test_explicit_replacement_effort_or_role_inheritance(self):
        self.run_hf("ersatz", "--lokal", "local/small", "--denkstufe", "lokal=low", "--denkstufe", "codex=xhigh")
        base = library.select([], "AKTIV")
        self.assertEqual(library.takeover(base, "codex")["denkstufe"], "xhigh")
        self.update("--modus", "lokal")
        with patch.dict(os.environ, HF_LOKAL_PORT="11434"):
            route = mb.route("opencode", "local/small", self.get_ticket())
            self.assertEqual(json.loads(mb.check_body(route, b'{"model":"small"}'))["reasoning_effort"], "low")
        self.run_hf("ersatz", "--denkstufe", "lokal=rolle")
        self.assertEqual(self.get_ticket()["effort"], "medium")
        with self.assertRaises(ValueError):
            self.run_hf("ersatz", "--denkstufe", "lokal=unsafe")


class NetworkBudget(unittest.TestCase):
    def test_api_stops_after_provider_spend_error_and_never_logs_the_text(self):
        self.assert_spend_stop("codex", "gpt-test", {"code": "credit_balance_exhausted"})

    def test_anthropic_monthly_cap_blocks_retries_and_is_not_reported_as_a_rate_limit(self):
        error = {"type": "rate_limit_error", "details": {"error_code": "enforced_spend_limit_reached"}}
        self.assert_spend_stop("opencode", "anthropic/claude-test", error)

    def assert_spend_stop(self, kind, model, error):
        import io
        import meter

        keys = dict(HF_OPENAI_API_KEY="test", HF_ANTHROPIC_API_KEY="test")
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, keys):
            folder = Path(temp).resolve()
            dest = mb.route(kind, model)
            failure = io.BytesIO(json.dumps({"error": error | {"message": "private-detail"}}).encode())
            failure.status = 429
            with patch("model_bridge.upstream", return_value=(None, failure)) as send, mb.Server(dest, folder) as server:
                threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
                try:
                    for expected in (429, 402):
                        with self.subTest(expected=expected):
                            client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                            client.request("POST", "/" + server.channel + dest["path"], json.dumps({"model": dest["model"]}),
                                           {"Content-Type": "application/json"})
                            response = client.getresponse()
                            self.assertEqual((response.status, response.read()), (expected, b""))
                            client.close()
                finally:
                    server.shutdown()
                self.assertEqual(send.call_count, 1)
            self.assertEqual(meter.read({"runner": str(folder)}), {"anfragen": 1, "anbieter_stopp": 1})
            self.assertNotIn("private-detail", (folder / "zahlen.json").read_text())

    def test_malformed_request_free_valid_request_counted_retries_blocked(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, HF_OPENAI_API_KEY="test"):
            folder = Path(temp).resolve()
            budget.initialize(folder, "A")
            with budget.locked(folder, "A") as (path, state):
                state["regeln"]["anfragen"] = 1
                path.write_text(json.dumps(state))
            ticket = dict(area=str(folder), rule=budget.fingerprint(state), project="A", role="tester",
                          profil="STANDARD", effort="high", output=None)
            dest = mb.route("codex", "gpt-test", ticket)
            seen = []

            def endpoint(dest, body):
                seen.append(json.loads(body))
                return None, test_streams.response(dest)

            with patch("model_bridge.upstream", side_effect=endpoint), mb.Server(dest, folder) as server:
                thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
                thread.start()
                try:
                    for m, status in (("bad", 403), ("gpt-test", 200), ("gpt-test", 402)):
                        client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                        client.request("POST", "/" + server.channel + dest["path"], json.dumps({"model": m}),
                                       {"Content-Type": "application/json"})
                        result = client.getresponse()
                        result.read()
                        client.close()
                        self.assertEqual(result.status, status)
                finally:
                    server.shutdown()
            self.assertEqual(len(seen), 1)
            self.assertEqual(budget.check(ticket)["rest"], 0)
