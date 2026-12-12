"""Durchgängiger Auftrag der Landingpage. Git ist echt, Herdr und Modellantworten sind simuliert."""

import json
import os
from pathlib import Path
from shutil import which
from unittest.mock import patch

from test_leitstand import DeskBase

import ledger
import process_guard


class Example(DeskBase):
    def test_from_clarification_through_second_commit_to_local_patch(self):
        def run(*args):
            return self.run_hf(*args)

        def finish(kind, message):
            s = self.board.get(key)["session"]
            self.outputs[s["name"]] = f"HF_OUT {s['channel']} {kind} {message} HF_ENDE"
            run("leitstand", "--einmal")
            self.assertIsNone(self.board.get(key)["session"])

        def verify():
            command = ["test", key, "--", "python3", "-B", "-m", "unittest", "-v", "test_export"]
            if os.environ.get("HF_GUARD_TEST") == "1":
                with patch("shutil.which", new=which):
                    return run(*command)["tested"]["head"]
            with patch.object(process_guard, "test_run", return_value=type("Result", (), dict(returncode=0, stdout=b""))()):
                return run(*command)["tested"]["head"]

        project = self.root / "A"
        source = ledger.git(project, "rev-parse", "HEAD")
        run("team", "--projekt", "A", "--name", "zahlencheck", "--rolle", "reviewer",
            "--skill", "hf-python", "--pflicht", "--bestaetigt")
        item = run("neu", "A", "Beträge", "--ziel", "0,00 erhalten",
                   "--datei", "export.py", "--datei", "test_export.py", "--klaeren")
        key = item["id"]
        for answer in ("Leer lassen", "Nur Export und Test", "Nullbetrag", "Beide Werte testen"):
            item = run("antwort", item["pending"]["key"], answer)
        run("zeitlimit", key, "--minuten", "45", "--bestaetigt")
        run("einreihen", key, "--bestaetigt")
        run("warteschlange", "--bestaetigt")
        clone = Path(self.board.get(key)["clone"])
        self.assertEqual(len(self.panes), 0)
        run("sitzung", key, "--rolle", "entwickler", "--bestaetigt")
        finish("WERKZEUG", "python 3.12 Vorab Laufzeit für den Export klären.")
        q = self.board.get(key)["pending"]
        run("antwort", q["key"], "Alternative Mit der vorhandenen Python-Version testen.")
        run("start", key)
        run("sitzung", key, "--rolle", "entwickler", "--bestaetigt")
        run("fortsetzen", key, "--text", "Auch 0,00 beachten.", "--bestaetigt")
        (clone / "export.py").write_text('def amount(n):\n    return "" if n is None else format(n, ".2f").replace(".", ",")\n')
        check = clone / "test_export.py"
        check.write_text('import unittest\nfrom export import amount\n\nclass Amount(unittest.TestCase):\n'
                         '    def test_empty(self):\n        self.assertEqual(amount(None), "")\n')
        finish("FERTIG", "Leeres Feld geprüft.")
        run("festhalten", key, "Fehlender Betrag")
        old = verify()
        self.assertEqual(run("vergleich", key)["commit"], old)
        run("sitzung", key, "--rolle", "zahlencheck", "--bestaetigt")
        finish("FERTIG", "Ein Zahlenfall ist noch offen.")
        run("urteil", key, old, "--von", "Lea", "--befund", "Test ergänzen", "--muss", "Null testen", "--zurueck")
        run("start", key)
        self.assertIn("Null testen", run("brief", key)["prompt"])
        run("sitzung", key, "--rolle", "entwickler", "--bestaetigt")
        check.write_text(check.read_text() + '    def test_zero(self):\n        self.assertEqual(amount(0), "0,00")\n')
        finish("FERTIG", "Null-Test ergänzt.")
        run("festhalten", key, "Nullbetrag prüfen")
        new = verify()
        self.assertNotEqual(new, old)
        approval = ["urteil", key, new, "--von", "Lea", "--befund", "Beide Fälle belegt", "--ok"]
        with self.assertRaisesRegex(ValueError, "zahlencheck"):
            run(*approval)
        run("sitzung", key, "--rolle", "zahlencheck", "--bestaetigt")
        finish("FERTIG", "Beide Fälle geprüft.")
        run(*approval)
        run("abnehmen", key, new)
        result = self.root / "Ergebnis.patch"
        run("patch", key, str(result))
        ledger.git(project, "apply", "--check", str(result))
        self.assertEqual(ledger.git(project, "rev-parse", "HEAD"), source)
        self.assertEqual(ledger.git(project, "status", "--porcelain"), "")
        record = json.loads(ledger.git(project, "show", "factory/stand:factory/Auftraege/" + key + ".json"))
        self.assertEqual([r["ok"] for r in record["pruefungen"]], [False, True])
        self.assertEqual(record["status"], "ABGENOMMEN")
        self.assertNotIn(str(self.root), json.dumps(record))
        self.assertFalse((self.root / "B/factory/Auftraege" / (key + ".json")).exists())
