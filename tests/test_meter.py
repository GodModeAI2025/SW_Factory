import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import meter
import usage


class Readings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.session = {"runner": str(self.root), "kind": "codex", "cwd": str(self.root)}
        self.counter = meter.Counter(self.root)

    def test_fragmented_events_and_no_duplicate_output_or_user_text(self):
        stream = meter.Part(self.counter)
        event = b'data: {"type":"message_start","message":{"usage":{"input_tokens":8,"output_tokens":1}}}\n'
        event += b'data: {"type":"message_delta","message":"secret","usage":{"output_tokens":5}}\n'
        event += b'data: {"type":"message_delta","usage":{"output_tokens":8}}\n'
        for part in [event[:72], event[72:136], event[136:]]:
            stream.feed(part)
        stream.end(200, {})
        another = meter.Part(self.counter)
        another.feed(
            b'data: {"type":"response.completed","response":{"usage":{"input_tokens":10,"output_tokens":7,"input_tokens_details":{"cached_tokens":3}}}}\n'
        )
        another.end(200, {"x-ratelimit-limit-requests": "50", "x-ratelimit-remaining-requests": "2"})
        data = usage.read(self.session, {}, True)
        self.assertEqual(data["input_tokens"], 18)
        self.assertEqual(data["output_tokens"], 15)
        self.assertEqual(data["cached_tokens"], 3)
        self.assertEqual(data["anfragen"], 2)
        self.assertEqual(data["limit_prozent"], 96)
        self.assertNotIn("secret", (self.root / "zahlen.json").read_text())

    def test_rate_limit_without_reading_private_codex_profile(self):
        part = meter.Part(self.counter)
        part.end(429, {})
        info = {"agent_session": {"agent": "codex", "kind": "id", "value": "fixture"}}
        with patch("usage.rpc", side_effect=AssertionError):
            data = usage.read(self.session, info, True)
        self.assertEqual(data["limit_prozent"], 100)
        self.assertEqual(data["anfragen"], 1)
        self.assertNotIn("input_tokens", data)

    def test_distinguishes_rate_limits_billing_and_input_errors(self):
        for provider, status, error, expected in (
            ("openai", 429, {"code": "project_spend_limit_exceeded"}, True),
            ("openai", 429, {"code": "api_key_spend_limit_exceeded"}, True),
            ("openai", 429, {"code": "credit_balance_exhausted"}, True),
            ("openai", 429, {"code": "rate_limit_exceeded"}, False),
            ("openai", 400, {"code": "project_spend_limit_exceeded"}, False),
            ("anthropic", 400, {"type": "invalid_request_error",
                                "message": "You have reached your specified workspace API usage limits. Test."}, True),
            ("anthropic", 400, {"type": "invalid_request_error", "message": "Invalid effort"}, False),
            ("anthropic", 402, {"type": "billing_error"}, True),
            ("anthropic", 429, {"type": "rate_limit_error",
                                "details": {"error_code": "enforced_spend_limit_reached"}}, True),
            ("anthropic", 429, {"type": "rate_limit_error", "message": "Temporary limit"}, False),
            ("anthropic", 429, {"type": "rate_limit_error", "details": {"error_code": "unknown"}}, False),
            ("anthropic", 429, {"type": "rate_limit_error", "details": None}, False),
            ("anthropic", 429, {"type": "rate_limit_error", "message": "enforced_spend_limit_reached"}, False),
            ("local", 402, {"type": "billing_error"}, False),
        ):
            with self.subTest(provider=provider, status=status):
                response = io.BytesIO(json.dumps({"error": error}).encode())
                response.status = status
                self.assertEqual(meter.billing_stop(provider, response), expected)

    def test_json_response_unknown_header_and_excess_input(self):
        part = meter.Part(self.counter)
        part.feed(b'{"usage":{"completion_tokens":12,"prompt_tokens":15,"api_key":"private"}}')
        part.end(200, {"x-ratelimit-limit-tokens": "none"})
        self.assertEqual(usage.read(self.session, {}), {"anfragen": 1, "output_tokens": 12, "input_tokens": 15})
        part = meter.Part(self.counter)
        part.feed(b"x" * 400000)
        part.end(500, {})
        self.assertEqual(usage.read(self.session, {})["anfragen"], 2)
