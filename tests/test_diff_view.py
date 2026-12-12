"""Nur der geprüfte Git-Baum wird in eine passive lokale Ansicht geschrieben."""

from pathlib import Path
from urllib.parse import unquote, urlsplit

from test_flow_base import FlowBase, git


def view(result):
    address = urlsplit(result["vergleich"])
    assert address.scheme == "file"
    return Path(unquote(address.path))


class Comparison(FlowBase):
    def test_comparison_tied_to_clean_commit_without_approval(self):
        key, clone, rev = self.checked()
        result = self.cli("vergleich", key)
        page = view(result)
        body = page.read_text()
        self.assertEqual(result["commit"], rev)
        self.assertEqual(result["basis"], self.before)
        self.assertEqual(result["dateien"], 1)
        self.assertTrue(page.is_relative_to(self.home))
        self.assertEqual(page.stat().st_mode & 0o077, 0)
        self.assertIn("− wert = 0", body)
        self.assertIn("+ wert = 1", body)
        self.assertIn("default-src 'none'", body)
        self.cli("abnehmen", key, rev, fail=True)
        self.assertNotEqual(view(self.cli("vergleich", key)), page)
        (clone / "a.py").write_text("ungesichert")
        self.cli("vergleich", key, fail=True)

    def test_no_active_content_and_no_binary_data_in_html(self):
        item = self.cli("neu", self.src, "<script>title()</script>", "--ziel", "Test",
                        "--datei", "a.py", "--datei", "neu.txt", "--datei", "bild.bin")
        key = item["id"]
        clone = Path(self.cli("start", key)["clone"])
        (clone / "a.py").unlink()
        (clone / "neu.txt").write_text('<img src="externer-inhalt">')
        (clone / "bild.bin").write_bytes(b"binary\0private")
        git(clone, "add", "--", "a.py", "neu.txt", "bild.bin")
        git(clone, "commit", "-qm", "Vergleich")
        result = self.cli("vergleich", key)
        self.assertEqual(result["nur_metadaten"], ["bild.bin"])
        body = view(result).read_text()
        for value in ("<script", "<img", "binary", "private"):
            self.assertNotIn(value, body)
        for value in ("Entfernt", "Neu", "Nur Metadaten", "&lt;img", "ohne LF"):
            self.assertIn(value, body)

    def test_foreign_folder_and_stale_test_cannot_supply_a_new_page(self):
        key, clone, _ = self.checked()
        (self.home / "ansichten").symlink_to(self.root)
        self.cli("vergleich", key, fail=True)
        self.assertFalse(list(self.root.glob("*.html")))
        (self.home / "ansichten").unlink()
        self.save(clone, "a.py", "wert = 2\n")
        self.cli("vergleich", key, fail=True)
