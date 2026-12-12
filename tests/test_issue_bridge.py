"""Offline contract checks. The child's PATH contains only a temporary gh."""

import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_gh_fixture import FAKE_GH

KEY = "HF-7A09C234-Q1"
TARGET = ("demo/app", 52, KEY)
QUESTION = "Welches Format soll der Export haben?"
ANSWER = f"/answer {KEY} PDF"
ISSUE = {
    "number": 52,
    "state": "open",
    "title": "Export",
    "body": "  A\r\n\r\nB\r\n",
    "url": "https://api.github.com/repos/Demo/App/issues/52",
    "repository_url": "https://api.github.com/repos/Demo/App",
    "html_url": "https://github.com/Demo/App/issues/52",
}


def comment(number, body=ANSWER, login="Marie", kind="User"):
    return {"id": number, "body": body, "user": {"id": 45, "login": login, "type": kind}, "issue_url": ISSUE["url"]}


class BridgeFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        fake = Path(temp.name) / "gh"
        fake.write_text(f"#!{sys.executable}\n" + FAKE_GH)
        fake.chmod(0o700)
        self.store = fake.with_name("thread.json")
        self.issue = fake.with_name("issue.json")
        self.issue.write_text(json.dumps(ISSUE))
        self.save([[]])
        env = patch.dict(
            os.environ,
            {
                "PATH": temp.name,
                "GH_TOKEN": "foreign",
                "GITHUB_TOKEN": "foreign",
                "GITHUB_ENTERPRISE_TOKEN": "foreign",
                "GH_ENTERPRISE_TOKEN": "foreign",
                "GH_DEBUG": "api",
                "GH_HOST": "other.invalid",
            },
            clear=True,
        )
        env.start()
        self.addCleanup(env.stop)
        self.assertIsNotNone(importlib.util.find_spec("issue_bridge"), "GitHub-Adapter fehlt")
        self.api = importlib.import_module("issue_bridge")

    def save(self, pages):
        self.store.write_text(json.dumps(pages))


class AccountTests(BridgeFixture):
    def test_api_calls_fail_closed_without_binding(self):
        with self.assertRaisesRegex(RuntimeError, "Profil|Kontobindung"):
            self.api.read_issue(*TARGET[:2])

    def test_two_accounts_use_separate_credentials_and_restore_environment(self):
        self.assertTrue(hasattr(self.api, "account"))
        with self.api.account("Sender"):
            self.api.publish(*TARGET, QUESTION)
            self.assertEqual(os.environ["GH_TOKEN"], "foreign")
            with self.api.account("alex"):
                self.api.publish(*TARGET, QUESTION)
            self.assertEqual(self.api.publish(*TARGET, QUESTION), 100)
        self.assertEqual(os.environ["GH_TOKEN"], "foreign")
        comments = json.loads(self.store.read_text())[0]
        self.assertEqual([x["user"]["id"] for x in comments], [13, 14])
        self.assertNotIn("fixture-only-", self.store.read_text())
        with self.assertRaisesRegex(RuntimeError, "Profil|Kontobindung"):
            self.api.read_issue(*TARGET[:2])

    def test_missing_wrong_or_corrupt_account_cannot_read_or_post_or_leak_tokens(self):
        self.assertTrue(hasattr(self.api, "account"))
        for login in ("missing", "wrong", "invalid"):
            capture = io.StringIO()
            with self.subTest(login=login), redirect_stderr(capture), redirect_stdout(capture):
                with self.assertRaises(RuntimeError) as error, self.api.account(login):
                    self.fail("Kontoprüfung wurde übersprungen")
                self.assertNotIn("fixture-only-", str(error.exception) + capture.getvalue())
                self.assertEqual(json.loads(self.store.read_text()), [[]])
        with self.assertRaises(ValueError), self.api.account("--help"):
            self.fail("Ungültiger Benutzername")

    def test_exception_clears_the_binding(self):
        self.assertTrue(hasattr(self.api, "account"))
        with self.assertRaisesRegex(RuntimeError, "Stop"), self.api.account("sender"):
            raise RuntimeError("Stop")
        with self.assertRaisesRegex(RuntimeError, "Profil|Kontobindung"):
            self.api.read_issue(*TARGET[:2])


class GitHubBridgeTests(BridgeFixture):
    def setUp(self):
        super().setUp()
        self.assertTrue(hasattr(self.api, "account"))
        account = self.api.account("sender")
        account.__enter__()
        self.addCleanup(account.__exit__, None, None, None)

    def test_import_preserves_entire_body_and_target_url(self):
        self.assertTrue(hasattr(self.api, "read_issue"))
        for body in [ISSUE["body"], None, "ö" * 32768]:
            self.issue.write_text(json.dumps(dict(ISSUE, body=body)))
            self.assertEqual(
                self.api.read_issue(*TARGET[:2]), {"title": "Export", "body": body or "", "url": ISSUE["html_url"]}
            )

    def test_import_rejects_mismatched_redirects_prs_and_closed_issues(self):
        self.assertTrue(hasattr(self.api, "read_issue"))
        for change in (
            {"number": 53},
            {"state": "closed"},
            {"pull_request": {}},
            {"html_url": "https://github.com/Demo/App/issues/55"},
            {"html_url": "https://github.com.invalid/Demo/App/issues/52"},
            {"html_url": "http://github.com/Demo/App/issues/52"},
            {"url": "https://api.github.com/repos/other/app/issues/52"},
            {"repository_url": "https://api.github.com/repos/Demo/other"},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                self.issue.write_text(json.dumps(ISSUE | change))
                self.api.read_issue(*TARGET[:2])

    def test_import_rejects_missing_invalid_and_oversize_content(self):
        self.assertTrue(hasattr(self.api, "read_issue"))
        for item in [
            [],
            {k: v for k, v in ISSUE.items() if k != "body"},
            dict(ISSUE, title="one\ntwo"),
            dict(ISSUE, title="  "),
            dict(ISSUE, body="\0"),
            dict(ISSUE, body={"untrusted": True}),
            dict(ISSUE, body="ö" * 32768 + "a"),
        ]:
            with self.assertRaises(RuntimeError):
                self.issue.write_text(json.dumps(item))
                self.api.read_issue(*TARGET[:2])

    def test_publishing_twice_reuses_the_original_post_on_a_later_page(self):
        self.save([[comment(1)], []])
        self.assertEqual(self.api.publish(*TARGET, QUESTION), 101)
        self.assertEqual(self.api.publish(*TARGET, QUESTION), 101)
        posts = json.loads(self.store.read_text())[-1]
        self.assertEqual(len(posts), 1)
        self.assertIn(QUESTION, posts[0]["body"])
        self.assertIn(f"/answer {KEY} ", posts[0]["body"])

    def test_changed_question_under_same_key_stops(self):
        self.api.publish(*TARGET, QUESTION)
        with self.assertRaises(RuntimeError):
            self.api.publish(*TARGET, "Wie viele Zeilen?")

    def test_copied_marker_from_someone_else_cannot_replace_our_post(self):
        self.api.publish(*TARGET, QUESTION)
        body = json.loads(self.store.read_text())[0][0]["body"]
        self.save([[comment(41, body)]])
        self.assertEqual(self.api.publish(*TARGET, QUESTION), 101)

    def test_invalid_targets_or_questions_never_publish(self):
        for args in [
            ("../app", 52, KEY, QUESTION),
            ("demo/app", -1, KEY, QUESTION),
            ("demo/app", 52, "x\ny", QUESTION),
            (*TARGET, " "),
            (*TARGET, "a\0b"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.api.publish(*args)
        self.assertEqual(json.loads(self.store.read_text()), [[]])

    def test_accepts_authorized_later_reply_on_last_page(self):
        self.save([[comment(19, "Allgemeine Diskussion"), self.original()], [comment(51)]])
        result = self.api.read_answer(*TARGET, 30, ["marie"], question=QUESTION)
        self.assertEqual(result, {"id": 51, "author": "Marie", "text": "PDF"})

    def test_ignores_spoofs_bots_old_comments_empty_and_quoted_commands(self):
        self.save(
            [
                [
                    comment(29),
                    self.original(),
                    comment(32, login="fremd"),
                    comment(33, kind="Bot"),
                    comment(34, ANSWER.replace(KEY, KEY + "0")),
                    comment(35, "> " + ANSWER),
                    comment(36, ANSWER + "\nNoch eine Zeile"),
                    comment(37, f"/answer {KEY} "),
                    comment(38, ANSWER + "\x1b[31m"),
                ]
            ]
        )
        self.assertIsNone(self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION))

    def test_identical_replies_retain_first_id_but_disagreement_blocks(self):
        self.save([[self.original(), comment(31)], [comment(43)]])
        self.assertEqual(self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)["id"], 31)
        self.save([[self.original(), comment(31)], [comment(43, ANSWER.replace("PDF", "CSV"))]])
        with self.assertRaises(RuntimeError):
            self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)

    def test_empty_allowlist_is_invalid(self):
        with self.assertRaises(ValueError):
            self.api.read_answer(*TARGET, 30, [], question=QUESTION)

    def original(self):
        self.save([[]])
        self.api.publish(*TARGET, QUESTION)
        return dict(json.loads(self.store.read_text())[0][0], id=30)

    def test_missing_edited_wrong_sender_or_duplicated_original_blocks_reply(self):
        original = self.original()
        for originals in [
            [],
            [dict(original, body=original["body"].replace(QUESTION, "Andere Frage?"))],
            [dict(original, user={"id": 7, "type": "User", "login": "sender"})],
            [original, dict(original, id=35)],
            [dict(original, id=24)],
        ]:
            with self.subTest(originals=originals), self.assertRaises(RuntimeError):
                self.save([[*originals, comment(50)]])
                self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)

    def test_closed_issue_blocks_publication_and_polling(self):
        self.save([[self.original(), comment(50)]])
        self.issue.write_text(json.dumps(dict(ISSUE, state="closed")))
        with self.assertRaises(RuntimeError):
            self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)
        self.save([[]])
        with self.assertRaises(RuntimeError):
            self.api.publish(*TARGET, QUESTION)
        self.assertEqual(json.loads(self.store.read_text()), [[]])

    def test_comments_for_another_issue_cannot_influence_question_or_answer(self):
        original = self.original()
        incorrect = "https://api.github.com/repos/demo/app/issues/51"
        self.save([[dict(original, issue_url=incorrect)]])
        with self.assertRaises(RuntimeError):
            self.api.publish(*TARGET, QUESTION)
        self.save([[original, dict(comment(31), issue_url=incorrect)]])
        with self.assertRaises(RuntimeError):
            self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)

    def test_pagination_or_cli_failure_never_becomes_an_empty_result(self):
        for data in ["error", [{"id": 1}], [[{"id": 1, "body": 3}]]]:
            with self.subTest(data=data):
                self.save(data)
                with self.assertRaises(RuntimeError) as raised:
                    self.api.read_answer(*TARGET, 30, ["Marie"], question=QUESTION)
                self.assertNotIn("TOKEN_MUST_NOT_LEAK", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
