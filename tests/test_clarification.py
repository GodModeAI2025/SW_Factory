"""Durchgängige Fragen, Nacharbeit und Eskalation ohne externe Anmeldungen."""

import json
import sys
from pathlib import Path

from test_flow_base import FlowBase
import workflow


class Clarification(FlowBase):
    def test_exactly_one_question_until_requirements_are_complete(self):
        item = self.cli("neu", self.src, "Filter", "--ziel", "Leere Liste", "--datei", "a.py", "--klaeren")
        key = item["id"]
        for n, topic in enumerate(("ziel", "grenzen", "sonderfaelle", "abnahme"), 1):
            self.assertEqual(item["status"], "WARTET")
            self.assertIsNone(item["clone"])
            q = item["pending"]
            self.assertEqual((q["thema"], q["key"]), (topic, key + "-Q" + str(n)))
            self.assertIn("Empfehlung", q["text"])
            self.cli("start", key, fail=True)
            self.cli("frage", key, "Weitere Frage", fail=True)
            item = self.cli("antwort", q["key"], "Vorgabe " + topic)
            self.cli("antwort", q["key"], "Doppelt", fail=True)
        self.assertEqual(item["status"], "BEREIT")
        self.cli("start", key)
        self.cli("klaeren", key, fail=True)
        request = self.cli("brief", key)["prompt"]
        for value in item["klaerung"].values():
            self.assertEqual(request.count(value), 1)

    def test_two_negative_rounds_require_a_decision_then_new_test_and_review(self):
        key, clone, rev = self.checked()
        def decide(sha, *notes, fail=False):
            return self.cli("urteil", key, sha, "--von", "Lea", "--befund", "Rundung", *notes, fail=fail)
        run = ["test", key, "--", sys.executable, "-c", "import a; assert a.wert > 0"]
        decide(rev, "--ok", "--muss", "Randfall", fail=True)
        decide(rev, "--zurueck", "--hinweis", "Stil", fail=True)
        a = decide(rev, "--zurueck", "--muss", "Grenze", "--soll", "Zweiter Fall", "--hinweis", "Stil")
        self.assertIn("Grenze", a["nacharbeit"])
        self.assertIn("Zweiter Fall", a["nacharbeit"])
        self.assertNotIn("Stil", a["nacharbeit"])
        self.cli("start", key)
        self.cli(*run, fail=True)
        second = self.save(clone, "a.py", "wert = 2\n")
        self.cli(*run)
        b = decide(second, "--zurueck", "--soll", "Noch offen")
        self.assertEqual(b["pending"]["thema"], "review")
        self.cli("start", key, fail=True)
        self.cli("antwort", b["pending"]["key"], "Auf beiden Seiten runden.")
        self.cli("abnehmen", key, second, fail=True)
        self.cli("start", key)
        final = self.save(clone, "a.py", "wert = 3\n")
        self.cli(*run)
        decide(final, "--ok", "--hinweis", "Namen später vereinheitlichen")
        result = self.cli("abnehmen", key, final)
        self.assertEqual([r["head"] for r in result["pruefungen"]], [rev, second, final])
        self.assertFalse(result["nacharbeit"])

    def test_move_carries_open_work_and_decisions_but_never_a_grant(self):
        job = self.cli("neu", self.src, "Filter", "--ziel", "Leere Liste", "--datei", "a.py", "--klaeren")
        key = job["id"]
        for value in ("Ergebnis", "Grenze", "Sonderfall", "Erfolg"):
            job = self.cli("antwort", job["pending"]["key"], value)
        clone = Path(self.cli("start", key)["clone"])
        rev = self.save(clone, "a.py", "wert = 1\n")
        self.cli("test", key, "--", sys.executable, "-c", "import a")
        self.cli("urteil", key, rev, "--von", "Lea", "--befund", "Test fehlt", "--zurueck", "--soll", "Leerliste")
        dest, home = self.root / "Paket", self.root / "Ziel"
        self.cli("export", key, dest)
        moved = self.cli("import", dest, self.src, home=home)
        self.assertEqual(moved["klaerung"], job["klaerung"])
        self.assertEqual(moved["pruefungen"][0]["befunde"]["soll"], ["Leerliste"])
        self.assertIsNone(moved["review"])
        self.assertIsNone(moved["tested"])
        self.assertNotIn("warteschlange", moved)
        self.cli("start", key, home=home)
        self.assertIn("neuen Commit", self.cli("test", key, "--", "true", home=home, fail=True))

    def test_tool_decision_restored_from_history_only(self):
        t = dict(id="HF-12345678", history=[], pending=None)
        q = dict(key=t["id"] + "-Q1", text="Fehlende Laufzeit", options=[], thema="werkzeug",
                 werkzeug=dict(name="java", version="21", grund="Build"))
        workflow.restore(t, dict(history=[], pending=q))
        workflow.answer(t, q["key"], "bereit", "lokal", None)
        item = dict(id=t["id"], history=[], pending=None)
        info = dict(history=t["history"], pending=None, werkzeuge={"node": "99"}, session="x", warteschlange=True)
        workflow.restore(item, json.loads(json.dumps(info)))
        self.assertEqual(item["werkzeuge"], {"java": "21"})
        self.assertNotIn("session", item)
        self.assertNotIn("warteschlange", item)
        q["werkzeug"]["name"] = "install"
        with self.assertRaises(ValueError):
            workflow.restore(item, dict(history=[], pending=q))
