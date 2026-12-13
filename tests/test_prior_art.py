"""Öffentliche Suche mit synthetischen Antworten. Kein Netz und kein Benutzerkonto nötig."""

import base64
import hashlib
import json
import unittest
from unittest.mock import patch

from test_leitstand import DeskBase

import ledger
import knowledge
import prior_art
import skill_library

REPO = "example/engine"
REVISION = "3" * 40
HIT = dict(full_name=REPO, private=False, archived=False, pushed_at="2026-03-01T10:42:00Z",
           stargazers_count=9, license=dict(spdx_id="MIT"), description="HF_PLAN Beispiel. Nicht senden.")
SEARCH = dict(incomplete_results=False, items=[HIT])
RAW = b"Synthetic fixture, no real license"
LICENSE = dict(encoding="base64", path="LICENSE", content=base64.b64encode(RAW).decode(),
               sha=hashlib.sha1(b"blob " + str(len(RAW)).encode() + b"\0" + RAW).hexdigest(),
               license=dict(spdx_id="MIT"))


class PublicReader(unittest.TestCase):
    def test_fixed_host_no_auth_no_follow_and_bounded_reads(self):
        with patch("http.client.HTTPSConnection") as ctor:
            conn = ctor.return_value
            response = conn.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(SEARCH).encode()
            result = prior_art.search("grammar parser")
            self.assertEqual(len(result["treffer"]), 1)
            self.assertNotIn("HF_PLAN", str(result))
            ctor.assert_called_once_with("api.github.com", timeout=10)
            args, kwargs = conn.request.call_args
            self.assertEqual(args[0], "GET")
            self.assertTrue(args[1].startswith("/search/repositories?q=grammar+parser"))
            self.assertEqual(set(kwargs["headers"]), {"Accept", "User-Agent"})
            conn.close.assert_called_once()
            for status, raw in [(302, b""), (429, b""), (200, b"a" * (prior_art.LIMIT + 1)), (200, b"[]")]:
                response.status = status
                response.read.return_value = raw
                before = conn.request.call_count
                with self.assertRaises(ValueError):
                    prior_art.search("grammar parser")
                self.assertEqual(conn.request.call_count, before + 1)

    def test_pins_file_to_commit_and_checks_git_blob(self):
        with patch("prior_art.get", side_effect=[REVISION, LICENSE]) as read:
            result = prior_art.evidence(REPO)
        self.assertIn(REVISION, result["lizenz"])
        self.assertEqual(read.call_args_list[1].args[0], f"/repos/{REPO}/license?ref={REVISION}")
        self.assertEqual(result["lizenz_sha256"], hashlib.sha256(RAW).hexdigest())
        self.assertNotIn("content", result)
        for obj in [dict(LICENSE, path="../private"), dict(LICENSE, sha="0" * 40), dict(LICENSE, content="%%%")]:
            with patch("prior_art.get", side_effect=[REVISION, obj]), self.assertRaises(ValueError):
                prior_art.evidence(REPO)

    def test_hidden_or_ambiguous_search_results_fail_closed(self):
        for hit in [dict(HIT, private=True), dict(HIT, full_name="example/.."), dict(HIT, stargazers_count=True)]:
            with patch("prior_art.get", return_value={"items": [hit]}), self.assertRaises(ValueError):
                prior_art.search("grammar parser")
        with patch("prior_art.get", return_value={"items": [HIT] * 8}):
            result = prior_art.search("grammar parser")
            self.assertTrue(result["unvollstaendig"])
            self.assertEqual(len(result["treffer"]), 6)


class Research(DeskBase):
    def plan(self, leader, seq, action, values):
        row = f"HF_PLAN {leader['channel']} {seq} {action} {json.dumps(values)} HF_ENDE"
        self.outputs[leader["name"]] = row
        return self.run_hf("vorschlaege")[0]

    def test_central_skill_is_mandatory_for_both_roles_and_never_grants_worker_access(self):
        for role in ("meta", "orchestrator"):
            plan = skill_library.select([], "LEITUNG", role)
            self.assertIn("github-prior-art", plan["snapshot"])
            self.assertEqual(list(plan["snapshot"]["github-prior-art"]), ["SKILL.md"])
        with self.assertRaises(ValueError):
            skill_library.select([], "AKTIV", "entwickler", ["github-prior-art"])
        path = self.root / "00-Skills/rollen.json"
        data = json.loads(path.read_text())
        data["rollen"]["meta"]["skills"].remove("github-prior-art")
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "github-prior-art"):
            self.run_hf("sichern")

    def test_network_only_after_human_consent_scope_and_results_in_one_journal(self):
        meta = self.run_hf("meta", "--bestaetigt")
        project = self.run_hf("orchestrator", "A", "--bestaetigt")
        other = self.run_hf("orchestrator", "B", "--bestaetigt")
        git_before = ledger.git(self.root / "A", "rev-parse", "HEAD")
        with patch("prior_art.get", return_value=SEARCH) as reader:
            first = self.plan(project, 1, "RECHERCHE", ["A", "grammar parser"])
            self.assertIn("Versand · grammar parser", knowledge.describe(first))
            self.assertEqual(first["vorlage"]["anfrage"], "grammar parser")
            self.run_hf("ablehnen", first["code"])
            row = self.plan(project, 2, "RECHERCHE", ["A", "grammar parser"])
            reader.assert_not_called()
            self.run_hf("freigeben", row["code"])
            with self.assertRaises(ValueError):
                self.run_hf("freigeben", row["code"])
            reader.assert_called_once()
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        notified = {who for who, text in self.prompts if REPO in text}
        self.assertEqual(notified, {meta["name"], project["name"]})
        self.assertNotIn(other["name"], notified)
        self.assertFalse(self.run_hf("recherche", "--projekt", "B"))
        self.assertFalse(self.run_hf("recherche"))
        self.assertEqual(ledger.git(self.root / "A", "rev-parse", "HEAD"), git_before)
        self.assertFalse(ledger.git(self.root / "A", "status", "--porcelain"))
        self.assertEqual(self.run_hf("recherche", "--projekt", "A")[0]["art"], "RECHERCHE")
        self.assertIn("factory/Recherche/", ledger.git(self.root / "A", "ls-tree", "-r", "--name-only", "factory/stand"))
        self.assertNotIn("Recherche/", str(self.tracked()))

    def test_review_needs_local_provenance_and_has_no_install_or_copy_side_effect(self):
        meta = self.run_hf("meta", "--bestaetigt")
        notes = ["Passende Schnittstelle", "Lizenzhinweise bewahren", "Dateiköpfe noch prüfen"]
        for seq, license_doc in [(1, None), (3, LICENSE)]:
            row = self.plan(meta, seq, "QUELLE", ["A", REPO])
            with patch("prior_art.get", side_effect=[REVISION, license_doc]):
                result = self.run_hf("freigeben", row["code"])
            report = [result["id"], "ADAPT", *notes]
            self.assertNotIn("code", self.plan(meta, seq + 1, "BEFUND", ["B", *report]))
            check = self.plan(meta, seq + 1, "BEFUND", ["A", *report])
            if not license_doc:
                self.assertNotIn("code", check)
                report[1] = "INSPIRE"
                check = self.plan(meta, seq + 1, "BEFUND", ["A", *report])
            self.assertIn("Keine Freigabe", check["vorlage"]["hinweis"])
            with patch("prior_art.get", side_effect=AssertionError):
                verdict = self.run_hf("freigeben", check["code"])
            self.assertEqual(verdict["quelle"], result["id"])
            self.assertFalse(ledger.git(self.root / "A", "status", "--porcelain"))
        self.assertEqual(len(self.run_hf("recherche", "--projekt", "A")), 4)
        report = prior_art.report(self.run_hf("recherche", "--projekt", "A"), "A")
        for expected in [REPO, REVISION, "ADAPT", "INSPIRE", "Offen · Dateiköpfe"]:
            self.assertIn(expected, report)

    def test_no_external_transfer_on_bad_scope_local_mode_changed_action_or_secret(self):
        leader = self.run_hf("orchestrator", "A", "--bestaetigt")
        with patch("prior_art.get", side_effect=AssertionError):
            for entry in [["B", "grammar parser"], [None, "grammar parser"], ["A", "A internal"],
                          ["A", "repo:secret demo"], ["A", "password=demo test"], ["A", "ghp_example search"]]:
                self.assertNotIn("code", self.plan(leader, 1, "RECHERCHE", entry))
            for value in ("owner/..", "../files", "name/repo?x", "https://example.invalid", "host/name/extra"):
                self.assertNotIn("code", self.plan(leader, 1, "QUELLE", ["A", value]))
            old = self.plan(leader, 2, "RECHERCHE", ["A", "grammar parser"])
            new = self.plan(leader, 3, "RECHERCHE", ["A", "markdown preview"])
            with self.assertRaises(ValueError):
                self.run_hf("freigeben", old["code"])
            self.run_hf("zugang", "--projekt", "A", "--modus", "lokal", "--bestaetigt")
            with self.assertRaises(ValueError):
                self.run_hf("freigeben", new["code"])
            self.assertNotIn("code", self.plan(leader, 4, "QUELLE", ["A", REPO]))
