"""Zwei unabhängige Git-Projekte, synthetische Antworten im echten Herdr-Protokoll."""

import json
import os
import re
from unittest.mock import patch

from test_leitstand import DeskBase

import adr_review
import decision_log
import decisions
import ledger
import protocol_lines

VALUES = [
    "Beträge in Cent speichern",
    "Rundung verfälscht einzelne Beträge.",
    "Jeder Betrag wird in ganzen Cent gespeichert.",
    "Dezimalzahlen erfordern eine einheitliche Rundung.",
    "Bestandsdaten müssen migriert werden.",
    "Testet die Summe aus zehn Beträgen von je zehn Cent.",
    "Die Standardbibliothek unterstützt ganze Zahlen.",
]
CHECKS = [
    "Kollidiert mit keiner Vorgabe aus ADR-0002 bis ADR-0005.",
    "Die Migration muss auch negative Beträge abdecken.",
    "Ein Test prüft zehn mal zehn Cent und eine Rückbuchung.",
]


class Governance(DeskBase):
    def plan(self, leader, seq, action, values):
        raw = values if isinstance(values, str) else json.dumps(values, ensure_ascii=False)
        self.outputs[leader["name"]] = f"HF_PLAN {leader['channel']} {seq} {action} {raw} HF_ENDE"
        return self.run_hf("vorschlaege")

    def copy(self, folder, name="ADR-0006-entwurf.md", values=VALUES):
        text = (self.root / "01-ADRs/ADR-0000-vorlage.md").read_text()
        template = iter(values)
        text = re.sub(r"<[^!>][^>\n]*>", lambda _: next(template), text)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        path.write_text(text)
        return path

    def test_worker_to_meta_to_human_only_the_matching_project_gets_the_rule(self):
        meta = self.run_hf("meta", "--bestaetigt")
        project = self.run_hf("orchestrator", "A", "--bestaetigt")
        other = self.run_hf("orchestrator", "B", "--bestaetigt")
        key, worker = self.worker()
        self.assertIn("github-prior-art", meta["skills"])
        self.assertIn("github-prior-art", project["skills"])
        self.assertNotIn("github-prior-art", worker["skills"])
        head = ledger.git(self.root / "A", "rev-parse", "HEAD")
        marker = f"HF_OUT {worker['channel']} ADR {json.dumps(VALUES)} HF_ENDE"
        self.assertTrue(protocol_lines.valid(marker, worker["channel"]))
        self.outputs[worker["name"]] = marker
        rows = self.run_hf("leitstand", "--einmal", "--bestaetigt")
        draft = next(r for r in rows if "entwurf" in r)["entwurf"]
        self.assertIn(VALUES[0], next(text for name, text in reversed(self.prompts) if name == meta["name"]))
        self.assertNotIn(VALUES[0], str([p for name, p in self.prompts if name == other["name"]]))
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "A"))
        with self.assertRaisesRegex(ValueError, "QS"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertNotIn("code", self.plan(project, 1, "ADR_QS", [draft, *CHECKS])[0])
        self.outputs.pop(project["name"])
        row, = self.plan(meta, 1, "ADR_QS", [draft, *CHECKS])
        self.assertEqual(row["geltung"], "Projekt A")
        self.assertEqual(row["vorlage"]["entwurf"]["inhalt"]["Titel"], VALUES[0])
        with patch.dict(os.environ, HERDR_PANE_ID=meta["pane"]), self.assertRaisesRegex(ValueError, "Modell-Pane"):
            self.run_hf("freigeben", row["code"])
        decision = self.run_hf("freigeben", row["code"])
        with self.assertRaises(ValueError):
            self.run_hf("freigeben", row["code"])
        path = self.root / decision["datei"]
        self.assertIn("A/factory/ADRs/ADR-5000-", decision["datei"])
        self.assertIn(decision["datei"], {v["datei"] for v in self.run_hf("adr", "--aktiv")})
        self.assertIn(CHECKS[0], path.read_text())
        self.assertNotIn(CHECKS[0], decisions.rules(self.root, "A"))
        self.assertEqual(ledger.git(self.root / "A", "rev-parse", "HEAD"), head)
        self.assertFalse(ledger.git(self.root / "A", "status", "--porcelain"))
        self.assertFalse(any("ADRs/ADR-5000" in p for p in self.tracked()))
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "B"))
        self.assertIn(VALUES[0], self.run_hf("brief", key)["prompt"])
        self.assertNotIn("code", self.plan(project, 2, "START", key)[0])
        stale = self.run_hf("adr", "--aktualisieren")
        self.assertEqual({s["bisher"] for s in stale}, {meta["name"], project["name"]})
        self.run_hf("adr", "--aktualisieren", "--bestaetigt")
        self.assertFalse(self.run_hf("adr", "--aktualisieren"))
        for _, body in self.prompts[-2:]:
            self.assertIn(VALUES[0], body)
        path.write_text(path.read_text().replace("Cent", "Euro"))
        with self.assertRaises(ValueError):
            self.run_hf("brief", key)

    def test_external_files_are_inert_until_screened_changed_source_invalidates_code(self):
        meta = self.run_hf("meta", "--bestaetigt")
        path = self.copy(self.root / "A/docs/adr")
        path.write_text(path.read_text().replace("Entwurf", "Angenommen"))
        (path.parent / "ADR-0009-link.md").symlink_to(self.root / "privat.txt")
        self.copy(self.root / "Unbekannt/ADRs")
        collection = self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(len(collection), 1)
        self.assertNotIn(VALUES[0], str(self.prompts))
        self.assertNotIn("ADR-0006-entwurf.md", str(self.prompts))
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "A"))
        with self.assertRaises(ValueError):
            self.run_hf("adr", "--einreichen", collection[0]["fund"])
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertEqual(len(self.prompts), 2)
        self.copy(path.parent)
        fund, = self.run_hf("adr")
        self.assertNotEqual(fund["fund"], collection[0]["fund"])
        draft = self.run_hf("adr", "--einreichen", fund["fund"])["entwurf"]
        msg, = self.plan(meta, 1, "ADR_QS", [draft, *CHECKS])
        path.write_text(path.read_text().replace("Cent", "Euro"))
        with self.assertRaisesRegex(ValueError, "abgelaufen"):
            self.run_hf("freigeben", msg["code"])
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "A"))
        back, = self.plan(meta, 2, "ADR_ZURUECK", [draft, "Geänderte Quelle erneut prüfen."])
        self.assertIn("abgelehnt", self.run_hf("freigeben", back["code"]))
        rows = self.run_hf("adr")
        self.assertEqual(len(rows), 2)
        self.assertTrue(any("Geänderte Quelle" in r.get("grund", "") for r in rows))

    def test_no_status_git_or_save_bypass_and_global_rule_reaches_both(self):
        path = self.copy(self.root / "01-ADRs", "ADR-0032-vorschlag.md")
        path.write_text(path.read_text().replace("Entwurf", "Angenommen"))
        self.run_hf("sichern")
        self.assertNotIn("01-ADRs/" + path.name, self.tracked())
        ledger.commit(self.root, [path.relative_to(self.root)], "Extern angelegt")
        meta = self.run_hf("meta", "--bestaetigt")
        self.assertNotIn(VALUES[0], self.prompts[-1][1])
        self.copy(path.parent, path.name)
        row, = self.run_hf("adr")
        draft = self.run_hf("adr", "--einreichen", row["fund"])["entwurf"]
        msg, = self.plan(meta, 1, "ADR_QS", [draft, *CHECKS])
        self.assertEqual(msg["geltung"], "Gesamte Factory")
        result = self.run_hf("freigeben", msg["code"])
        self.assertIn(result["datei"], self.tracked())
        for project in ("A", "B"):
            for role in ("architekt", "entwickler", "tester"):
                self.assertIn(VALUES[0], self.run_hf("brief", self.new(project), "--rolle", role)["prompt"])
        self.assertNotIn("ADR-0000", decisions.rules(self.root))
        (self.root / "01-ADRs/ADR-0002-qualitaet.md").write_text("Status · Angenommen")
        with self.assertRaisesRegex(ValueError, "Basis-ADR"):
            self.run_hf("sichern")

    def test_rejection_with_reason_revised_submission_and_action_bound_to_human(self):
        meta = self.run_hf("meta", "--bestaetigt")
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        for target in (None, "B"):
            self.assertNotIn("code", self.plan(lead, 1, "ADR_ENTWURF", [target, *VALUES])[0])
        proposal, = self.plan(lead, 2, "ADR_ENTWURF", ["A", *VALUES])
        draft = self.run_hf("freigeben", proposal["code"])["entwurf"]
        self.assertNotIn("code", self.plan(meta, 1, "ADR_QS", [draft, "OK"])[0])
        self.assertNotIn("code", self.plan(meta, 1, "ADR_QS", [draft, "Gemäß ADR-9999.", *CHECKS[1:]])[0])
        msg, = self.plan(meta, 2, "ADR_QS", [draft, *CHECKS])
        self.run_hf("ablehnen", msg["code"], "--grund", "Rückbuchungen ergänzen.")
        self.assertNotIn("code", self.plan(meta, 3, "ADR_QS", [draft, *CHECKS])[0])
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "A"))
        self.outputs.pop(meta["name"])
        revised, = self.plan(lead, 3, "ADR_ENTWURF", ["A", *VALUES[:-2], CHECKS[-1], VALUES[-1]])
        second = self.run_hf("freigeben", revised["code"])["entwurf"]
        self.assertNotEqual(second, draft)
        msg, = self.plan(meta, 4, "ADR_QS", [second, *CHECKS])
        key, worker = self.worker()
        with self.assertRaisesRegex(ValueError, "Übergabe"):
            self.run_hf("freigeben", msg["code"])
        self.run_hf("abmelden", key, "--beendet")
        self.run_hf("freigeben", msg["code"])
        self.assertIn(CHECKS[-1], decisions.rules(self.root, "A"))

    def test_external_clone_detection_and_only_local_meta_can_see_private_submission(self):
        self.run_hf("ersatz", "--lokal", "ollama/test")
        self.run_hf("zugang", "--projekt", "A", "--modus", "lokal", "--bestaetigt")
        meta = self.run_hf("meta", "--bestaetigt")
        key = self.new("A")
        t = self.run_hf("start", key)
        self.copy(self.root / t["clone"] / "docs/architecture/decisions", "0042-cents.md")
        found, = self.run_hf("adr")
        draft = self.run_hf("adr", "--einreichen", found["fund"])["entwurf"]
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertNotIn(VALUES[0], str(self.prompts))
        self.assertNotIn("code", self.plan(meta, 1, "ADR_QS", [draft, *CHECKS])[0])
        self.run_hf("meta", "--beendet")
        self.run_hf("zugang", "--meta", "--modus", "lokal", "--bestaetigt")
        local = self.run_hf("meta", "--bestaetigt")
        self.run_hf("leitstand", "--einmal", "--bestaetigt")
        self.assertIn(VALUES[0], self.prompts[-1][1])
        self.assertIn("code", self.plan(local, 1, "ADR_QS", [draft, *CHECKS])[0])

    def test_external_project_journal_alone_never_confers_approval(self):
        name = "ADRs/ADR-0042-fremd.md"
        import project_journal
        import project_profiles

        project_journal.save(self.root, project_profiles.load(self.root, "A"), "Externer Stand",
                             entry=(name, "# Fremde Regel\nStatus · Angenommen\n"))
        self.assertNotIn("Fremde Regel", decisions.rules(self.root, "A"))
        row, = self.run_hf("adr")
        self.assertEqual(row["datei"], "factory/" + name)

    def test_incomplete_draft_secrets_and_placeholders_are_never_stored(self):
        for bad in ([], ["TODO"] * 7, [*VALUES[:-1], "password=not_a_credential"], [*VALUES[:-1], "<fehlend>"],
                    [*VALUES[:-1], "## Freigabenachweis"], [*VALUES[:-1], "Entwurf · 1234567890abcdef"]):
            with self.assertRaises(ValueError):
                adr_review.draft("A", bad, {})
        self.assertFalse(decision_log.read(self.root, "A"))

    def test_partial_write_replays_only_verified_local_intent(self):
        item = adr_review.draft("A", VALUES, dict(rolle="architekt"))
        write = ledger.write

        def interrupted(path, data):
            if path.name == "entscheidungen.json":
                raise OSError("unterbrochen")
            return write(path, data)

        with patch("ledger.write", side_effect=interrupted), self.assertRaises(OSError):
            adr_review.register(self.root, item)
        rev = ledger.git(self.root / "A", "rev-parse", "factory/stand")
        restored, = self.run_hf("adr")
        self.assertEqual(restored["entwurf"], item["id"])
        self.assertNotIn(VALUES[0], decisions.rules(self.root, "A"))
        self.assertEqual(rev, ledger.git(self.root / "A", "rev-parse", "factory/stand"))

    def test_approval_invalidates_prior_test_and_is_bound_to_draft_in_git(self):
        meta = self.run_hf("meta", "--bestaetigt")
        draft = adr_review.draft("A", VALUES, dict(rolle="architekt"))
        adr_review.register(self.root, draft)
        row, = self.plan(meta, 1, "ADR_QS", [draft["id"], *CHECKS])
        job = self.board.get(self.new("A"))
        job["tested"] = dict(adr_stand=decisions.tested(self.root, job))
        stale = self.run_hf("freigeben", row["code"])
        self.assertEqual(stale["angenommen"], draft["id"])
        with self.assertRaisesRegex(ValueError, "neu testen"):
            decisions.tested(self.root, job)
        path = self.root / "A/factory/Pruefung" / ("entwurf-" + draft["id"] + ".json")
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "Nachweis|Freigabe"):
            decisions.rules(self.root, "A")
