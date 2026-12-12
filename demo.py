"""Interaktive lokale Probe. Alle Daten entstehen in einem neuen temporären Ordner."""

import sys
import tempfile
from pathlib import Path


def demo(f, choice, interactive, quiet):
    def say(text):
        if not quiet:
            print(text, flush=True)

    def commit(root, message):
        f.git(root, "add", "--all", "--", ".")
        f.git(root, "commit", "-q", "-m", message)

    folder = Path(tempfile.mkdtemp(prefix="herdr-demo-")).resolve()
    src = folder / "Adressbuch"
    src.mkdir()
    say("\n  HERDR FACTORY    /    Lokale Werkstatt\n  Git und Python laufen echt. Die KI-Rollen sind simuliert.\n")
    f.git(src, "init", "--template=", "-q", "-b", "main")
    old = "def anzeige(vorname, nachname):\n    return vorname\n"
    (src / "kontakt.py").write_text(old, encoding="utf-8")
    (src / "README.md").write_text("# Adressbuch\n", encoding="utf-8")
    commit(src, "Ausgangsstand")
    base = f.head(src)
    board = f.Board(folder / "Mac-A")
    main = board.add(
        src, "Kontaktnamen anzeigen", "Beide Namen in der gewählten Reihenfolge", ["kontakt.py", "test_kontakt.py"]
    )
    doc = board.add(src, "Anleitung ergänzen", "Startbefehl festhalten", ["README.md"])
    board.start(main)
    say(
        "  1   Zwei Aufträge im Adressbuch\n      " + main["id"] + "  Namensanzeige\n      " + doc["id"] + "  Anleitung"
    )
    board.question(main, "Wie sollen wir den Kontakt anzeigen?", ["Ada Lovelace", "Lovelace, Ada"])
    key = main["pending"]["key"]
    board.start(doc)
    other = Path(doc["clone"])
    (other / "README.md").write_text("# Adressbuch\n\nPrüfe mit `python3 -m unittest`.\n", encoding="utf-8")
    commit(other, "Anleitung ergänzt")
    f.require(
        board.get(main["id"])["status"] == "WARTET" and f.head(other) != base, "Zweiter Auftrag wurde nicht bearbeitet."
    )
    doc["status"] = "BEREIT"
    board.save(doc, "Zwischenstand für spätere Prüfung gesichert")
    say(
        "\n  2   Rückfrage "
        + key
        + "\n      Die Namensanzeige wartet. Der zweite Auftrag hat die Anleitung bereits geändert."
    )
    say("      Wie soll der Kontakt erscheinen?\n      [1] Ada Lovelace      [2] Lovelace, Ada")
    if interactive:
        while True:
            choice = input("      Deine Entscheidung [1]  ").strip() or "1"
            if choice in ("1", "2"):
                break
            say("      Bitte 1 oder 2 wählen.")
    expected = main["pending"]["options"][int(choice) - 1]
    board.answer(main, key, expected)
    board.start(main)
    clone = Path(main["clone"])
    say("\n  3   „" + expected + "“ steht im Auftrag. Der erste Test muss scheitern.")
    test = (
        "import unittest\nfrom kontakt import anzeige\n\n"
        "class Anzeige(unittest.TestCase):\n    def test_name(self):\n"
        f"        self.assertEqual(anzeige('Ada', 'Lovelace'), {expected!r})\n"
    )
    (clone / "test_kontakt.py").write_text(test, encoding="utf-8")
    commit(clone, "Anzeige absichern")
    checks = [sys.executable, "-B", "-m", "unittest", "-v"]
    try:
        board.test(main, checks)
    except f.TestFailed as err:
        f.require("AssertionError" in str(err) and expected in str(err), "Unerwarteter Testfehler.")
    else:
        raise RuntimeError("Der Test hat den Ausgangsfehler nicht erkannt.")
    expression = "vorname + ' ' + nachname" if choice == "1" else "nachname + ', ' + vorname"
    (clone / "kontakt.py").write_text(
        "def anzeige(vorname, nachname):\n    return " + expression + "\n", encoding="utf-8"
    )
    commit(clone, "Beide Namen anzeigen")
    board.test(main, checks)
    sha = main["tested"]["head"]
    say("      Fehler belegt. Änderung umgesetzt. Test im frischen Klon bestanden.")
    exp = folder / "Uebergabe"
    board.export(main, exp)
    second = f.Board(folder / "Mac-B")
    imported = second.restore(exp, src)
    f.require(
        imported["tested"] is None and f.head(imported["clone"]) == sha and expected in f.brief(imported)["prompt"],
        "Übergabe unvollständig.",
    )
    second.start(imported)
    second.test(imported, checks)
    say(
        "\n  4   Die zweite lokale Kartei hat den Git-Stand und die Antwort übernommen.\n      Der Test lief dort erneut. Der Commit ist "
        + sha[:12]
        + "."
    )
    check = f.git(imported["clone"], "show", sha + ":kontakt.py")
    f.require("return " + expression in check, "Beispielprüfung abgelehnt.")
    second.review(imported, sha, "Demo · feste Regel", "Beispielausdruck geprüft, kein KI-Review", True)
    second.accept(imported, sha)
    patch = folder / "Namensanzeige.patch"
    second.patch(imported, patch)
    f.git(src, "apply", "--check", str(patch))
    f.clean(src)
    f.require(f.head(src) == base, "Quellstand verändert.")
    say(
        "\n  5   Demo-Abnahme simuliert. Git bestätigt die Anwendbarkeit des Patches.\n      Das Ausgangsprojekt ist unverändert. Kein Upload.\n"
    )
    return dict(
        status=imported["status"],
        antwort=choice,
        anzeige=expected,
        rot=True,
        gruen=True,
        transfer=True,
        commit=sha,
        patch=str(patch),
        kartei=str(second.home),
    )
