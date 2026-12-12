"""Factory registration, capacity and session handovers in disposable, separate repositories."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import factory as f
import setup_factory
import skill_library as library


class Managed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Hauptordner"
        self.root.mkdir()
        (self.root / "privat.txt").write_text("privat")
        setup_factory.install(self.root)
        self.board = f.Board(self.root / ".herdr-factory/zustand", self.root)
        save = library.DEFAULT
        self.addCleanup(setattr, library, "DEFAULT", save)
        library.DEFAULT = self.root / "00-Skills"

    def run_hf(self, *args):
        return f.run(f.parser().parse_args(["--hauptordner", str(self.root), *args]))

    def register(self, name="App A"):
        return self.run_hf("projekt", name, "--lokal", "--neu", "--autor", name, "--email", "a@example.invalid")

    def new(self, name="App A", path="test.py", *args):
        return self.run_hf("neu", name, "Ergänzung", "--ziel", "Test grün", "--datei", path, *args)["id"]

    def tracked(self):
        return f.git(self.root, "ls-files").splitlines()


class Versioning(Managed):
    def test_isolated_git_and_control_definitions(self):
        self.assertEqual(f.root(self.root), self.root)
        self.assertFalse(f.git(self.root, "remote"))
        self.register()
        self.register("B")
        self.assertEqual(f.git(self.root / "App A", "config", "--local", "user.name"), "App A")
        self.assertEqual(f.git(self.root / "B", "config", "--local", "user.name"), "B")
        self.assertEqual(f.git(self.root, "log", "-1", "--format=%ae"), "factory@example.invalid")
        for path in (
            "AGENTS.md",
            "betrieb.json",
            "00-Skills/rollen.json",
            "Leitung/App A/AGENTS.md",
            "Leitung/B/AGENTS.md",
            ".herdr-factory/app/factory.py",
        ):
            self.assertIn(path, self.tracked())
        self.assertFalse(
            any(x.startswith(("App A/", "B/", ".herdr-factory/projekte/", "privat")) for x in self.tracked())
        )
        self.assertNotIn("160000 ", f.git(self.root, "ls-files", "-s"))
        self.assertEqual(f.git(self.root, "status", "--porcelain"), "")

    def test_user_index_and_private_payload_do_not_leak_into_snapshots(self):
        self.register()
        f.git(self.root, "add", "-f", "privat.txt")
        key = self.new()
        t = self.board.get(key)
        t["issue"] = {"body": "ORIGINAL_GEHEIM", "url": "https://github.com/Test/A/issues/1"}
        q = self.board.question(t, "Welche Farbe?", ["Grün", "Blau"])["pending"]
        self.run_hf("antwort", q["key"], "Blau")
        blob = f.git(self.root, "show", "HEAD:Auftraege/" + key + ".json")
        self.assertIn("Blau", blob)
        for marker in ("ORIGINAL_GEHEIM", "a@example.invalid", str(self.root)):
            self.assertNotIn(marker, blob)
        self.assertEqual(f.git(self.root, "diff", "--cached", "--name-only"), "privat.txt")

    def test_git_marker_and_tracked_files_are_mandatory(self):
        (self.root / ".hf-root").write_text("wrong")
        with self.assertRaises((ValueError, RuntimeError)):
            self.run_hf("liste")

    def test_managed_paths_cannot_follow_a_symlink(self):
        self.register()
        out = self.root / "privat"
        out.mkdir()
        dest = self.root / "Auftraege"
        if dest.exists():
            dest.rmdir()
        dest.symlink_to(out)
        with self.assertRaises((ValueError, RuntimeError)):
            self.new()
        self.assertFalse(list(out.iterdir()))

    def test_model_change_is_committed_and_control_roles_are_not_workers(self):
        before = f.head(self.root)
        self.run_hf("modelle", "--opus", "provider/opus", "--sonnet", "provider/sonnet")
        self.assertNotEqual(before, f.head(self.root))
        self.assertEqual(f.git(self.root, "status", "--porcelain"), "")
        for role in ["meta", "orchestrator"]:
            plan = library.select([], "LEITUNG", role)
            self.assertEqual(plan["resolved"], "provider/opus")
            self.assertCountEqual(plan["skills"], ["hf-basis", "hf-" + role])
            with self.assertRaises(ValueError):
                library.select([], "AKTIV", role)
        with self.assertRaises(ValueError):
            library.select([], "LEITUNG", "entwickler")


class Resources(Managed):
    def test_capacity_checked_for_start_and_test(self):
        self.register()
        key = self.new()
        with patch("capacity.measure", side_effect=ValueError("I/O unbekannt")):
            with self.assertRaisesRegex(ValueError, "I/O"):
                self.run_hf("start", key)
        self.assertIsNone(self.board.get(key)["clone"])
        with patch("capacity.measure", return_value=good()):
            p = Path(self.run_hf("start", key)["clone"])
        (p / "test.py").write_text("a=1")
        f.git(p, "add", "test.py")
        f.git(p, "commit", "-qm", "test")
        with patch("capacity.measure", return_value=good(io_mbps=99999)):
            with self.assertRaisesRegex(ValueError, "I/O"):
                self.run_hf("test", key, "--", sys.executable, "-V")
        self.assertEqual(self.board.get(key)["status"], "AKTIV")

    def test_resource_collision_across_projects_and_actual_drift(self):
        self.register()
        self.register("B")
        x = self.new("App A", "t.py", "--ressource", "Simulator")
        y = self.new("B", "other.py", "--ressource", "simulator")
        z = self.new("App A", "neu.txt")
        with patch("capacity.measure", return_value=good()):
            clone = Path(self.run_hf("start", x)["clone"])
            with self.assertRaisesRegex(ValueError, x):
                self.run_hf("start", y)
            (clone / "neu.txt").write_text("unplanned")
            with self.assertRaisesRegex(ValueError, x):
                self.run_hf("start", z)
            self.run_hf("pause", x)
            self.run_hf("start", y)

    def test_https_and_ssh_of_same_repo_block_even_with_different_users(self):
        for folder, url in [("A", "git@github.com:Example/Test.git"), ("B", "https://github.com/example/test")]:
            p = self.root / folder
            p.mkdir()
            f.git(p, "init", "-b", "main", "--template=")
            f.git(p, "commit", "--allow-empty", "-qm", "first")
            f.git(p, "remote", "add", "origin", url)
            self.run_hf("projekt", folder, "--autor", folder, "--email", folder + "@example.invalid")
        x = self.new("A", "é/F.py")
        y = self.new("B", "e\u0301/f.PY")
        with patch("capacity.measure", return_value=good()):
            self.run_hf("start", x)
            with self.assertRaisesRegex(ValueError, x):
                self.run_hf("start", y)

    def test_capacity_parsers_do_not_use_cumulative_first_line(self):
        import capacity

        sample = "disk0 disk1\nKB/t tps MB/s KB/t tps MB/s\n9 800 720 10 5 0.1\n2 30 1.5 2 50 0.75\n"
        self.assertEqual(capacity.io_mac(sample), (2.25, 80))
        self.assertEqual(capacity.io_linux("some avg10=6.21 avg60=2.3 total=7\nfull avg10=1.1"), 6.21)
        for broken in (sample.splitlines()[2], "", sample.replace("1.5", "nan"), sample.replace("30 1.5", "30")):
            with self.assertRaises(ValueError):
                capacity.io_mac(broken)
        with self.assertRaises(ValueError):
            capacity.io_linux("full avg10=5.0")

    def test_unavailable_or_high_values_fail_closed(self):
        import capacity

        for data in [
            good(memory_mib=1),
            good(free_mib=3),
            good(load=8),
            good(io_tps=1000000),
            good(io_mbps=-1),
            good(load=float("nan")),
            {},
            dict(load=0.1, memory_mib=30000, free_mib=30000, io_psi=70),
        ]:
            with self.subTest(sample=data), patch("capacity.measure", return_value=data), self.assertRaises(ValueError):
                capacity.check(self.root)


def good(**overrides):
    return dict(load=0.2, memory_mib=24000, free_mib=60000, io_mbps=2.4, io_tps=200) | overrides


class Decisions(Managed):
    def test_decisions_are_versioned_and_template_not_sent(self):
        self.register()
        self.assertIn("01-ADRs/ADR-0000-vorlage.md", self.tracked())
        self.assertEqual(self.run_hf("projekte")[0]["author"], "App A")
        key = self.new()
        text = self.run_hf("brief", key)["prompt"]
        self.assertIn("ticket/HF-", text)
        self.assertIn("300 Zeilen", text)
        self.assertNotIn("ADR-0000", text)

    def test_over_300_lines_rejected_on_changed_text_only(self):
        self.register()
        key = self.new()
        with patch("capacity.measure", return_value=good()):
            p = Path(self.run_hf("start", key)["clone"])
            for n in (301, 300):
                (p / "test.py").write_text("a=1\n" * (n - 1) + "a=1")
                f.git(p, "add", "test.py")
                f.git(p, "commit", "-qm", "test")
                if n > 300:
                    with self.assertRaisesRegex(ValueError, "300"):
                        self.run_hf("test", key, "--", sys.executable, "-V")
                else:
                    self.assertEqual(self.run_hf("test", key, "--", sys.executable, "-V")["status"], "GETESTET")

    def test_profile_change_does_not_redirect_pending_jobs(self):
        self.register()
        self.run_hf("projekt", "App A", "--wechsel", "--lokal", "--autor", "Z", "--email", "z@example.invalid")
        self.new()
        with self.assertRaises(ValueError):
            self.run_hf("projekt", "App A", "--wechsel", "--lokal", "--autor", "X", "--email", "x@example.invalid")
        self.assertEqual(self.run_hf("projekte")[0]["author"], "Z")
