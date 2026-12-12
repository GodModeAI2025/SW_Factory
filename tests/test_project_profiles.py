import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from factory import checkout, git, head
from project_profiles import configure, load, register, verify_identity


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.name = "Meine App"
        self.repo = self.root / self.name
        self.repo.mkdir()
        git(self.repo, "init", "--template=", "-q", "-b", "main")
        git(self.repo, "commit", "-qm", "Start", "--allow-empty")
        self.profile = self.root / ".herdr-factory" / "projekte" / (self.name + ".json")
        self.author = ("Alex Beispiel", "alex@example.invalid")

    def test_require_explicit_local_registration_without_origin(self):
        before = (self.repo / ".git/config").read_bytes()
        with self.assertRaises(ValueError):
            register(self.root, self.name, *self.author)
        profile = register(self.root, self.name, *self.author, local=True)
        self.assertIsNone(profile["origin"])
        self.assertIsNone(profile["github"])
        self.assertEqual(profile, load(self.root, self.name))
        with self.assertRaises(ValueError):
            register(self.root, self.name, "Anderer", "other@example.invalid", local=True)
        self.assertEqual((self.repo / ".git/config").read_bytes(), before)
        self.assertEqual(load(self.root, self.name), profile)

    def test_create_requires_local_and_preserves_existing_project(self):
        before = head(self.repo)
        with self.assertRaises(ValueError):
            register(self.root, self.name, *self.author, local=True, create=True)
        self.assertEqual(head(self.repo), before)
        with self.assertRaises(ValueError):
            register(self.root, "Neu", *self.author, create=True)
        self.assertFalse((self.root / "Neu").exists())
        register(self.root, "Neu", *self.author, create=True, local=True)
        self.assertEqual(
            git(self.root / "Neu", "show", "-s", "--format=%an %ae %cn %ce"),
            "Alex Beispiel alex@example.invalid Alex Beispiel alex@example.invalid",
        )

    def test_ssh_origin_is_bound_separately_from_login_and_author(self):
        url = "git@github.com:Org/App.git"
        git(self.repo, "remote", "add", "origin", url)
        profile = register(self.root, self.name, *self.author, "OtherLogin")
        self.assertEqual(
            profile,
            dict(
                name=self.name,
                author=self.author[0],
                email=self.author[1],
                github="Org/App",
                login="OtherLogin",
                origin=url,
            ),
        )
        self.assertEqual(load(self.root, self.name), profile)
        git(self.repo, "remote", "set-url", "origin", "https://github.com/New/App.git")
        with self.assertRaises(ValueError):
            load(self.root, self.name)

    def test_https_and_ssh_urls_and_ambiguous_hosts(self):
        for i, (url, target) in enumerate(
            (
                ("https://github.com/Org/App", "Org/App"),
                ("ssh://git@github.com/Org/App.git", "Org/App"),
                ("git@github.com-alias:Org/App.git", None),
                ("https://github.com.example.invalid/Org/App.git", None),
                ("https://gitlab.example.invalid/Team/Gruppe/App.git", None),
            )
        ):
            repo = self.root / str(i)
            checkout(self.repo, repo, head(self.repo), "HF-AB123456")
            git(repo, "remote", "add", "origin", url)
            if not target:
                with self.assertRaises(ValueError):
                    register(self.root, repo.name, *self.author, "OtherLogin")
            self.assertEqual(register(self.root, repo.name, *self.author)["github"], target)

    def test_reject_credential_urls_without_leaking_them(self):
        for url in (
            "https://secret@github.com/Org/App",
            "ssh://git:secret@github.com/Org/App.git",
            "https://github.com/Org/App?secret",
            "secret@github.com:Org/App.git",
        ):
            git(self.repo, "config", "--local", "remote.origin.url", url)
            with self.assertRaises(ValueError) as caught:
                register(self.root, self.name, *self.author)
            self.assertNotIn("secret", str(caught.exception))
            self.assertFalse(self.profile.exists())

    def test_reject_ambiguous_origins(self):
        for url in ("git@github.com:Org/A.git", "git@github.com:Org/B.git"):
            git(self.repo, "config", "--local", "--add", "remote.origin.url", url)
        with self.assertRaises(ValueError):
            register(self.root, self.name, *self.author)

    def test_check_directories_and_identity_before_writes(self):
        (self.root / "Link").symlink_to(self.repo)
        for name in ("Link", "../Neu", ".herdr-factory", "00-Skills", "Ordner/Projekt"):
            with self.assertRaises(ValueError):
                register(self.root, name, *self.author, local=True, create=True)
        for who, mail in (("", "test@example.invalid"), ("A\nB", "x@example.invalid"), ("A", "ohne")):
            with self.assertRaises(ValueError):
                register(self.root, self.name, who, mail, local=True)
        self.assertFalse(self.profile.exists())

    def test_profile_is_checked_again_after_modification(self):
        register(self.root, self.name, *self.author, local=True)
        self.profile.write_text(self.profile.read_text().replace("alex@example.invalid", "ungültig"))
        with self.assertRaises(ValueError):
            load(self.root, self.name)

    def test_only_clone_gets_the_selected_identity(self):
        before = (self.repo / ".git/config").read_bytes()
        profile = register(self.root, self.name, *self.author, local=True)
        clone = self.root / "Klon"
        checkout(self.repo, clone, head(self.repo), "HF-ABCDEF12")
        configure(clone, profile)
        verify_identity(clone, profile)
        self.assertEqual(git(clone, "config", "--local", "user.name"), self.author[0])
        self.assertEqual(git(clone, "config", "--local", "user.email"), self.author[1])
        git(clone, "config", "--local", "user.email", "changed@example.invalid")
        with self.assertRaises(ValueError):
            verify_identity(clone, profile)
        self.assertEqual((self.repo / ".git/config").read_bytes(), before)

    def test_local_path_origin_is_not_a_github_target(self):
        path = str(self.root / "Gemeinsames Repo")
        git(self.repo, "remote", "add", "origin", path)
        profile = register(self.root, self.name, *self.author)
        self.assertIsNone(profile["github"])
        self.assertTrue(profile["origin"])
        self.assertEqual(profile, load(self.root, self.name))

    def test_git_author_override_does_not_pass_identity_check(self):
        profile = register(self.root, self.name, *self.author, local=True)
        clone = self.root / "Arbeitsklon"
        checkout(self.repo, clone, head(self.repo), "HF-CDEF1234")
        configure(clone, profile)
        git(clone, "config", "--local", "author.name", "Anderer Autor")
        with self.assertRaises(ValueError):
            verify_identity(clone, profile)

    def test_source_is_not_a_target_for_clone_configuration(self):
        profile = register(self.root, self.name, *self.author, local=True)
        before = (self.repo / ".git/config").read_bytes()
        with self.assertRaises(ValueError):
            configure(self.repo, profile)
        self.assertEqual((self.repo / ".git/config").read_bytes(), before)
