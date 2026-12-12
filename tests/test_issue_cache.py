"""Veränderte Folgeseiten, abweichende Konten und Rate-Limits ohne Internet."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import _paths  # noqa: F401

import github_reads as reads


def response(status=200, body=None, headers="", code=0):
    raw = f"HTTP/2.0 {status} Antwort\r\n{headers}\r\n"
    if body is not None:
        raw += json.dumps(body)
    return SimpleNamespace(stdout=raw.encode(), returncode=code)


class SafeReads(unittest.TestCase):
    def setUp(self):
        self.cache = reads.Window()
        self.a = {"GH_TOKEN": "first"}
        self.b = {"GH_TOKEN": "second"}
        self.path = "repos/demo/app/issues/1/comments?per_page=100"

    def test_one_authenticated_request_per_page_per_cycle_and_changed_later_page(self):
        link = 'Link: <https://api.github.com/repos/demo/app/issues/1/comments?per_page=100&page=2>; rel="next"\r\n'
        replies = [
            response(200, [1], 'ETag: "a"\r\n' + link),
            response(200, [2], 'ETag: "b"\r\n'),
            response(304),
            response(200, [3], 'ETag: "c"\r\n'),
        ]
        with patch("github_reads.sp.run", side_effect=replies) as run:
            with self.cache.cycle():
                for _ in range(3):
                    self.assertEqual(self.cache.pages(self.a, self.path), [[1], [2]])
            self.assertEqual(run.call_count, 2)
            with self.cache.cycle():
                self.assertEqual(self.cache.pages(self.a, self.path), [[1], [3]])
            self.assertEqual(run.call_count, 4)
            self.assertIn('If-None-Match: "a"', run.call_args_list[2].args[0])
            self.assertIn("page=2", " ".join(run.call_args_list[3].args[0]))
            self.assertNotIn("first", str(run.call_args_list[0].args[0]))

    def test_no_shared_user_data_or_error_reuse(self):
        with patch(
            "github_reads.sp.run",
            side_effect=[response(200, {"id": 1}, 'ETag: "a"\r\n'), response(200, {"id": 2}), response(503, code=1)],
        ) as run:
            with self.cache.cycle():
                self.assertEqual(self.cache.one(self.a, "user")["id"], 1)
                self.assertEqual(self.cache.one(self.b, "user")["id"], 2)
            self.assertNotIn("-H", run.call_args_list[-1].args[0])
            with self.cache.cycle(), self.assertRaises(RuntimeError):
                self.cache.one(self.a, "user")

    def test_missing_page_and_malformed_304_never_serve_a_decision(self):
        for bad in [
            response(304),
            response(302),
            SimpleNamespace(returncode=0, stdout=b"bad"),
            response(200, {"x": 3}),
        ]:
            with patch("github_reads.sp.run", return_value=bad), self.cache.cycle(), self.assertRaises(RuntimeError):
                self.cache.pages(self.a, self.path)

    def test_retry_after_applies_only_to_the_affected_login(self):
        replies = [response(429, headers="Retry-After: 80\r\n", code=1), response(200, {"ok": 1})]
        with patch("github_reads.sp.run", side_effect=replies) as run:
            for _ in range(2):
                with self.cache.cycle(), self.assertRaises(RuntimeError):
                    self.cache.one(self.a, "user")
            with self.cache.cycle():
                self.assertEqual(self.cache.one(self.b, "user"), {"ok": 1})
            self.assertEqual(run.call_count, 2)
