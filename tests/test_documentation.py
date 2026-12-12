"""Offline examples and shipped roles must describe the same installation."""

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

import _paths  # noqa: F401

import setup_factory

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class LandingPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.assets = []
        self.roles = set()
        self.select = None

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            self.ids.append(data["id"])
        if tag == "a":
            self.links.append(data["href"])
        if "src" in data or tag == "link":
            self.assets.append(data.get("src") or data["href"])
        if tag == "select":
            self.select = data["id"]
        if tag == "option" and self.select == "role":
            self.roles.add(data["value"])

    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None


class Published(unittest.TestCase):
    def setUp(self):
        self.html = LandingPage()
        self.html.feed((DOCS / "index.html").read_text())
        self.script = (DOCS / "beispiel.js").read_text()

    def test_examples_are_local_and_each_link_and_field_resolves(self):
        self.assertEqual(len(self.html.ids), len(set(self.html.ids)))
        self.assertEqual(set(self.html.assets), {"style.css", "beispiel.js"})
        for file in self.html.assets:
            self.assertTrue((DOCS / file).is_file())
        for href in self.html.links:
            if href.startswith("#"):
                self.assertIn(href[1:], self.html.ids)
            else:
                self.assertTrue(href.startswith("https://github.com/GodModeAI2025/SW_Factory"))
        for ref in re.findall(r'byId\("([^"]+)"\)', self.script):
            self.assertIn(ref, self.html.ids)
        for word in ("innerHTML", "localStorage", "sessionStorage", "fetch(", "XMLHttpRequest", "WebSocket", "eval("):
            self.assertNotIn(word, self.script)

    def test_demo_covers_the_default_roles_and_native_skills(self):
        cfg = json.loads((ROOT / "00-Skills/rollen.json").read_text())
        self.assertEqual(self.html.roles, set(cfg["rollen"]))
        for role, info in cfg["rollen"].items():
            self.assertIn(role + ": [", self.script)
            for skill in info["skills"] + cfg["immer"]:
                self.assertIn('"' + skill + '"', self.script)

    def test_local_markdown_links_and_installation_list(self):
        for path in [*ROOT.glob("*.md"), *DOCS.glob("*.md")]:
            for ref in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if not ref.startswith(("https://", "#")):
                    self.assertTrue((path.parent / unquote(ref.split("#")[0])).is_file(), ref)
        self.assertEqual({p.stem for p in (ROOT / "src").glob("*.py")}, set(setup_factory.MODULES))
