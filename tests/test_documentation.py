"""Verify the shipped documentation offline, including failures caused by stale inputs."""

import json
import re
import shlex
import sys
import unittest
import zipfile
import zlib
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from _paths import ROOT

import setup_factory
import skill_library
import interface

sys.path.insert(0, str(ROOT / "tools"))
import archify

import docs

DOCS = ROOT / "docs"
IMPRINT = "https://godmodeai2025.github.io/MarkZimmermann/"


class LandingPage(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = []
        self.links = []
        self.assets = []
        self.videos = []
        self.downloads = []
        self.roles = set()
        self.routes = []
        self.select = None
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            self.ids.append(data["id"])
        if tag == "a":
            self.links.append(data["href"])
            if "download" in data:
                self.downloads.append(data["href"])
        if tag == "video":
            self.videos.append(data)
            self.assets.append(data["poster"])
        if "src" in data or tag == "link":
            self.assets.append(data.get("src") or data["href"])
        if tag == "select":
            self.select = data["id"]
        if tag == "option" and self.select == "role":
            self.roles.add(data["value"])
        if "data-route" in data:
            self.routes.append((tag, data["data-route"], data["aria-controls"], data["aria-pressed"]))

    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None


def generated(key):
    data = (DOCS / "daten.js").read_text()
    return json.JSONDecoder().raw_decode(data.split("\n  " + key + ": ", 1)[1])[0]


class Published(unittest.TestCase):
    def test_project_walkthrough_shows_only_recognized_cli_examples(self):
        page = LandingPage(DOCS / "index.html")
        for item in ("auftrag", "rundgang", "ablauf-titel"):
            self.assertIn(item, page.ids)
        self.assertIn("ablauf.js", page.assets)
        self.assertIn("ablauf.css", page.assets)
        self.assertIn(archify.REPOSITORY + "/blob/main/docs/ARBEITSABLAUF.md", page.links)
        commands = re.findall(r'command: "([^"]+)"', (DOCS / "ablauf.js").read_text())
        self.assertEqual(len(commands), 7)
        cli = interface.parser()
        for command in commands:
            parts = shlex.split(command)
            self.assertEqual(parts[0], "./hf")
            cli.parse_args(parts[1:])
        guide = (DOCS / "ARBEITSABLAUF.md").read_text().replace(chr(92) + "\n", " ")
        for field in re.findall(r"^\./hf (.*)$", guide, re.M):
            cli.parse_args(shlex.split(field))

    def test_feature_film_plays_on_request_and_downloads_the_same_mp4(self):
        page = LandingPage(DOCS / "index.html")
        self.assertIn("film.js", page.assets)
        self.assertTrue({"film", "kino", "player", "kapitel"}.issubset(page.ids))
        video, = page.videos
        self.assertEqual(video["preload"], "none")
        self.assertTrue({"controls", "playsinline"}.issubset(video))
        self.assertNotIn("autoplay", video)
        self.assertIn(video["src"], page.downloads)
        self.assertEqual(page.links.count(video["src"]), 2)
        self.assertTrue((DOCS / video["poster"]).read_bytes().startswith(b"\xff\xd8"))
        with (DOCS / video["src"]).open("rb") as stream:
            header = stream.read(1024 * 1024)
        self.assertEqual(header[4:8], b"ftyp")
        start = header.index(b"mdat")
        self.assertLess(header.index(b"moov"), start)
        for track in (b"avc1", b"mp4a"):
            self.assertTrue(track in header[:start], track)

    def test_examples_are_local_and_each_link_and_field_resolves(self):
        for file in (DOCS / "index.html", DOCS / "architektur/index.html"):
            page = LandingPage(file)
            self.assertEqual(len(page.ids), len(set(page.ids)))
            if file == DOCS / "index.html":
                self.assertEqual(page.links.count(IMPRINT), 1)
                self.assertEqual(page.links.count(archify.REPOSITORY + "/blob/main/LICENSE"), 1)
                self.assertIn("[MIT-Lizenz](LICENSE)", (ROOT / "README.md").read_text())
            for asset in page.assets:
                self.assertTrue((file.parent / asset).is_file(), asset)
            for href in page.links:
                if href.startswith("#"):
                    self.assertIn(href[1:], page.ids)
                elif href == IMPRINT:
                    self.assertEqual(file, DOCS / "index.html")
                elif href.startswith("https://"):
                    self.assertTrue(href.startswith(archify.REPOSITORY))
                    parts = re.split("/(?:blob|tree)/main/", urlsplit(href).path)
                    if len(parts) == 2:
                        self.assertTrue((ROOT / unquote(parts[1])).exists(), href)
                else:
                    path = file.parent / urlsplit(href).path
                    self.assertTrue(path.is_file(), href)
                    if "#" in href:
                        self.assertIn(urlsplit(href).fragment, LandingPage(path).ids)
            for script in (file.parent / asset for asset in page.assets if asset.endswith(".js")):
                for ref in re.findall(r'(?:byId|getElementById)\("([^"]+)"\)', script.read_text()):
                    self.assertIn(ref, page.ids)
                for word in (
                    "innerHTML",
                    "localStorage",
                    "sessionStorage",
                    "fetch(",
                    "XMLHttpRequest",
                    "WebSocket",
                    "eval(",
                ):
                    self.assertNotIn(word, script.read_text())

    def test_demo_covers_the_default_roles_and_native_skills(self):
        config = archify.read(ROOT / "00-Skills/rollen.json")
        self.assertEqual(LandingPage(DOCS / "index.html").roles, set(config["rollen"]))
        for key in ("rollen", "immer", "dateitypen"):
            self.assertEqual(generated(key), config[key])
        for role, info in generated("rollen").items():
            status = "LEITUNG" if role in skill_library.LEADERS else "GETESTET" if role == "reviewer" else "AKTIV"
            self.assertIn(role + ': "', (DOCS / "beispiel.js").read_text())
            for ext in (".swift", ".py"):
                leader = status == "LEITUNG"
                expected = generated("immer") + info["skills"]
                if not leader:
                    expected.extend(k for k, types in generated("dateitypen").items() if ext in types)
                result = skill_library.select([] if leader else ["x" + ext], status, role)
                self.assertEqual(result["skills"], expected)
                self.assertEqual(result["kind"], info["cli"])
                self.assertEqual(result["denkstufe"], info["denkstufe"])

    def test_decision_demo_links_to_the_template_and_the_actual_control_commands(self):
        page = LandingPage(DOCS / "index.html")
        self.assertIn("adr-demo", page.ids)
        self.assertIn("#adr", page.links)
        script = (DOCS / "ablauf.js").read_text()
        self.assertIn("github-prior-art", script)
        for field in ("active", "returned", "pending"):
            self.assertIn(field + ": [", script)
        for path in ("01-ADRs/ADR-0000-vorlage.md", "docs/ENTSCHEIDUNGEN.md"):
            self.assertIn(archify.REPOSITORY + "/blob/main/" + path, page.links)
        parser = interface.parser()
        commands = re.findall(r"^\./hf (.+)$", (DOCS / "ENTSCHEIDUNGEN.md").read_text(), re.M)
        self.assertGreaterEqual(len(commands), 10)
        for command in commands:
            parser.parse_args(shlex.split(command))

    def test_access_examples_and_effort_are_visible_and_locally_documented(self):
        page = LandingPage(DOCS / "index.html")
        routes = ["api-example", "local-example", "personal-example"]
        self.assertEqual(page.routes, [("button", key, key, str(i == 0).lower()) for i, key in enumerate(routes)])
        for key in routes + ["zugang", "effort", "example-effort", "project-meter", "role-meter", "consume", "restore"]:
            self.assertIn(key, page.ids)
        self.assertIn(archify.REPOSITORY + "/blob/main/docs/ZUGAENGE.md", page.links)
        guide = (DOCS / "ZUGAENGE.md").read_text()
        for item in ("./hf zugang", "./hf persoenlich", "./hf modelle --denkstufe", "HF_STUDIO_ANTHROPIC_API_KEY"):
            self.assertIn(item, guide)

    def test_timing_and_consumption_defaults_follow_the_configuration(self):
        actual = archify.read(ROOT / "betrieb.json")
        rules = generated("regeln")
        labels = re.findall(r'data-rule="(\w+)">(\d+)<', (DOCS / "index.html").read_text())
        self.assertEqual({name: int(value) for name, value in labels}, rules)
        self.assertEqual({k: actual[k] for k in rules}, rules)

    def test_local_markdown_links_and_installation_list(self):
        for base in (ROOT, DOCS, ROOT / "01-ADRs", ROOT / "src"):
            for path in base.glob("*.md"):
                for ref in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                    if not ref.startswith(("https://", "#")):
                        target = (path.parent / unquote(ref.split("#")[0])).resolve()
                        self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (path, ref))
        modules = {p.stem for p in (ROOT / "src").glob("*.py")}
        self.assertEqual(modules, set(setup_factory.MODULES))
        references = re.findall(r"\]\((\w+)\.py\)", (ROOT / "src/README.md").read_text())
        self.assertEqual(modules, set(references))
        self.assertFalse(list(ROOT.glob("*.py")))

    def test_architecture_has_current_sources_and_reproducible_previews(self):
        docs.build()
        spec = archify.specification()
        self.assertEqual(generated("bausteine"), docs.references(spec)["components"])
        for node, source in zip(generated("bausteine"), spec["components"]):
            self.assertEqual(node["sources"][:3], source["sources"])
            self.assertEqual(len(source["sources"]), 3)
            for ref in node["sources"][3:]:
                line = (ROOT / ref["path"]).read_text().splitlines()[ref["line"] - 1]
                self.assertTrue(line.lstrip().startswith("def "), ref)
        self.assertEqual(generated("repo"), spec["meta"]["repository"])
        for path in (DOCS / "assets").glob("*.svg"):
            ElementTree.parse(path)
        root = ElementTree.parse(archify.MAP / "factory.svg")
        nodes = {e.attrib["id"] for e in root.findall(".//{*}g[@id]")}
        self.assertEqual(nodes, {item["id"] for item in spec["components"]})

    def test_wrong_range_or_missing_file_is_rejected(self):
        for key, value in (("path", "../missing.py"), ("line", 0), ("end_line", 10_000)):
            spec = archify.specification()
            spec["components"][0]["sources"][0][key] = value
            with self.assertRaises(ValueError):
                archify.evidence(spec, archify.inputs())

    def test_unknown_node_and_duplicate_edge_are_rejected(self):
        spec = archify.specification()
        spec["connections"][0]["from"] = "missing"
        with self.assertRaises(ValueError):
            archify.evidence(spec, archify.inputs())
        spec["connections"][0] = spec["connections"][1]
        with self.assertRaises(ValueError):
            docs.drawing(spec)

    def test_changed_rules_and_program_require_review(self):
        for file in (
            "src/watch.py", "00-Skills/rollen.json", "betrieb.json", "01-ADRs/ADR-0002-qualitaet.md",
            ".gitignore", "src/arbeitsbereich.gitignore",
        ):
            changed = archify.inputs()
            changed[file] = "changed"
            message = "Leitstand" if file == "src/watch.py" else "Geändert"
            with self.assertRaisesRegex(ValueError, message):
                archify.check_archive(archify.ARCHIVE.read_bytes(), archify.specification(), changed)

    def test_edited_explanation_needs_a_new_archify_export(self):
        spec = archify.specification()
        spec["components"][0]["explanation"] += " Änderung"
        with self.assertRaisesRegex(ValueError, "Archify-Ausgabe"):
            archify.check_archive(archify.ARCHIVE.read_bytes(), spec, archify.inputs())

    def test_stale_preview_fails_check_without_being_overwritten(self):
        with (
            patch.object(docs, "preview", return_value=b"old illustration"),
            self.assertRaisesRegex(ValueError, "factory.svg veraltet"),
        ):
            docs.build()

    def test_browser_can_open_the_exact_downloaded_viewer(self):
        data = generated("viewer")
        raw = archify.ARCHIVE.read_bytes()
        self.assertEqual(archify.digest(raw), data["sha256"])
        html = zlib.decompress(raw[data["start"] : data["end"]], -15)
        with zipfile.ZipFile(archify.ARCHIVE) as archive:
            self.assertEqual(html, archive.read("factory.html"))
        self.assertIn(b'<html lang="de"', html)
        self.assertIn(b"function readerLink(state)", html)
        self.assertIn(b"data-reading-link-template", html)

    def test_required_history_is_not_silently_skipped_in_ci(self):
        with TemporaryDirectory() as tmp, patch.object(archify, "ROOT", Path(tmp)):
            archify.verify_git("0" * 40, {}, required=False)
            with self.assertRaisesRegex(ValueError, "Quellcommit"):
                archify.verify_git("0" * 40, {}, required=True)
