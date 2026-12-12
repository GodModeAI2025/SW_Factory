"""Keine Verbindung zu einem echten Modell oder Benutzerkonto."""

import json
import os
import unittest
from unittest.mock import patch

import _paths  # noqa: F401

import model_bridge as mb


class ModelBridge(unittest.TestCase):
    def test_bound_route_never_uses_implicit_keys_or_websites(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "no", "ANTHROPIC_API_KEY": "no"}, clear=True):
            for kind, model in [
                ("opencode", "anthropic/abc"),
                ("codex", "gpt-abc"),
                ("codex", None),
                ("opencode", "foo/bar"),
                ("opencode", "local/demo"),
                ("codex", "abc/../../x"),
                ("opencode", "anthropic/http://foreign"),
            ]:
                with self.subTest(model=model), self.assertRaises(ValueError):
                    mb.route(kind, model)
        with patch.dict(os.environ, {"HF_OPENAI_API_KEY": "test-only"}, clear=True):
            dest = mb.route("codex", "example")
            self.assertNotIn("test-only", str(dest))
            self.assertEqual(
                (dest["host"], dest["path"], dest["model"]), ("api.openai.com", "/v1/responses", "example")
            )

    def test_local_route_does_not_accept_urls(self):
        for port in ["99", "22", "5432/test", "https://example.invalid", "65536", "", "00000", "0"]:
            with (
                self.subTest(port=port),
                patch.dict(os.environ, {"HF_LOKAL_PORT": port}),
                self.assertRaises(ValueError),
            ):
                mb.route("opencode", "local/test")
        with patch.dict(os.environ, {"HF_LOKAL_PORT": "11434"}):
            dest = mb.route("opencode", "local/test")
            self.assertEqual((dest["host"], dest["port"], dest["path"]), ("127.0.0.1", 11434, "/v1/chat/completions"))

    def test_ordinary_model_input_and_local_functions_only(self):
        with patch.dict(os.environ, {"HF_OPENAI_API_KEY": "probe"}):
            dest = mb.route("codex", "example")
        data = {"model": "example", "tools": [{"type": "function", "name": "read"}], "input": "normal", "stream": True}
        self.assertEqual(json.loads(mb.check_body(dest, json.dumps(data).encode())), data | {"store": False})
        for modification in [
            {"model": "other"},
            {"store": True},
            {"tools": [{"type": "web_search"}]},
            {"tools": [{"type": "mcp", "server_url": "https://example.invalid"}]},
            {"tools": [{"type": "namespace", "tools": [{"type": "web_search"}]}]},
            {"input": [{"type": "input_image", "image_url": "https://example.invalid"}]},
            {"conversation": "anything"},
            {"previous_response_id": "old"},
            {"mcp_servers": [{}]},
        ]:
            with self.subTest(change=modification), self.assertRaises(ValueError):
                mb.check_body(dest, json.dumps(data | modification).encode())
        for raw in [b"{}", b"null", b'{"model":"x","model":"example"}', b'{"model":"example","cost":NaN}']:
            with self.assertRaises(ValueError):
                mb.check_body(dest, raw)

    def test_no_secret_in_child_or_ticket(self):
        with patch.dict(
            os.environ,
            {
                "HF_ANTHROPIC_API_KEY": "parent-only",
                "GH_TOKEN": "host-only",
                "HERDR_ENV": "1",
                "HOME": "/Users/private",
            },
        ):
            dest = mb.route("opencode", "anthropic/claude-sonnet-example")
            from pathlib import Path
            from tempfile import TemporaryDirectory

            import process_guard as guard

            with TemporaryDirectory() as d:
                home = Path(d).resolve()
                env = guard.environment(home)
                mb.client(dest, env, home, 30123, "abc", home.parent)
                self.assertEqual(env["HOME"], str(home))
                self.assertFalse(set(["GH_TOKEN", "HF_ANTHROPIC_API_KEY", "HERDR_ENV", "SSH_AUTH_SOCK"]) & env.keys())
                self.assertNotIn("parent-only", str(env))
                self.assertNotIn("/Users/private", str(env))
                self.assertNotIn("host-only", str(env))

    def test_doctor_checks_each_route_without_exposing_or_calling_a_provider(self):
        import shutil
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import session_runner
        import skill_library

        with TemporaryDirectory() as d:
            folder = Path(d) / "00-Skills"
            shutil.copytree(skill_library.DEFAULT, folder)
            with (
                patch.object(skill_library, "DEFAULT", folder),
                patch.dict(os.environ, {}, clear=True),
                patch("model_bridge.upstream", side_effect=AssertionError),
            ):
                self.assertIn("Modell", session_runner.diagnosis()["meta"])
                skill_library.models(folder, "anthropic/claude-opus-xyz", "anthropic/claude-sonnet-xyz", "gpt-xyz")
                self.assertIn("HF_ANTHROPIC_API_KEY", session_runner.diagnosis()["meta"])
                with patch.dict(os.environ, HF_ANTHROPIC_API_KEY="secret-only"):
                    report = session_runner.diagnosis()
                    self.assertIn("konfiguriert", report["meta"])
                    self.assertIn("HF_OPENAI_API_KEY", report["tester"])
                    self.assertNotIn("secret-only", str(report))
