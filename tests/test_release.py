"""Nur erwartete Quelltexte aus einem unveränderten Git-Stand paketieren."""

import hashlib
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_flow_base import FlowBase
from _paths import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import docs
import release


class Package(FlowBase):
    def setUp(self):
        super().setUp()
        for context in (patch.object(release, "ROOT", self.src), patch.object(docs, "build"),
                        patch("setup_factory.package_paths", return_value=["a.py"])):
            context.start()
            self.addCleanup(context.stop)

    def test_one_version_per_commit_with_hash_and_history(self):
        rev = self.save(self.src, "a.py", "wert = 2\n")
        a = release.create(self.root / "Paket", self.before)
        self.assertIn(rev[:12], a.name)
        file = a / release.FILE
        self.assertIn(hashlib.sha256(file.read_bytes()).hexdigest(), (a / "SHA256SUMS").read_text())
        self.assertIn(rev, (a / "Aenderungen.txt").read_text())
        with zipfile.ZipFile(file) as package:
            self.assertEqual(package.namelist(), ["Herdr-Factory/a.py"])
            self.assertEqual(package.read(package.namelist()[0]), b"wert = 2\n")
        b = release.create(self.root / "Zweites Paket")
        self.assertEqual(file.read_bytes(), (b / release.FILE).read_bytes())
        with self.assertRaises(ValueError):
            release.create(a.parent)

    def test_never_package_unlisted_or_changed_files(self):
        target = self.root / "Ausgabe"
        with self.assertRaises(ValueError):
            release.create(self.src / "unterordner")
        (self.src / "a.py").write_text("lokal")
        with self.assertRaises(ValueError):
            release.create(target)
        self.save(self.src, "a.py", "wert = 3\n")
        self.save(self.src, "auftragsdaten.txt", "Nur im Projekt")
        with self.assertRaises(ValueError):
            release.create(target)
        self.assertFalse(target.exists())

    def test_fingerprints_and_range_are_checked(self):
        with self.assertRaisesRegex(ValueError, "Git-Objekt"):
            release.archive(self.src, {"a.py": (0o100644, "f" * 40)},
                            release.datetime(2025, 1, 1), self.root / "bad.zip")
        with self.assertRaises(ValueError):
            release.changes(self.src, self.before, "--all")
