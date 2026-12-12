"""Rollenwechsel, Konto- und Übergabegrenzen."""

import os
import sys
import unittest
from pathlib import Path

import _paths  # noqa: F401
from test_flow_base import FlowBase, git

import setup_factory


class MoreFlow(FlowBase):
    @unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Testlauf mit echtem macOS-Prozessschutz")
    def test_adapter_integration_with_synthetic_agent_and_persisted_session(self):
        self.setup_project()
        for kind in ("codex", "opencode"):
            marker = self.root / kind
            marker.write_text("#!/bin/sh\nexit 1\n")
            marker.chmod(0o700)
        fake = self.root / "herdr"
        fake.write_text(
            "#!"
            + sys.executable
            + "\n"
            + """
import json,sys,os
from pathlib import Path
args = sys.argv[1:]
if args==['api','schema','--json']:
    fields={"agent_info":"agent","pane_read":"read","workspace_created":"root_pane","agent_prompted":"agent","agent_started":"agent"}
    variants=[dict(properties=dict(type=dict(const=k)),required=([v,"argv"] if k=="agent_started" else [v])) for k,v in fields.items()]
    defs=dict(PaneReadResult=dict(properties=["text","pane_id"]),ResponseResult=dict(oneOf=variants),PaneInfo=dict(properties=["pane_id","terminal_id"]),
              AgentInfo=dict(properties=["agent","name","pane_id","terminal_id","agent_status","interactive_ready"]))
    print(json.dumps({"protocol":22,"schemas":{"success_response":{"$defs":defs}}}))
    sys.exit(0)
if args[:2]==["workspace","create"]:
    result=dict(type="workspace_created",root_pane=dict(pane_id="w89:p66",terminal_id="term"))
elif args[:2]==["agent","read"]:
    print("Ask Codex to do anything")
    sys.exit(0)
elif args[:2]==["pane","run"]:
    import shlex
    path=Path(shlex.split(args[3])[-1])
    spec=json.loads(path.read_text())
    target=spec["target"]
    assert spec["role"] in ("architekt","entwickler","tester")
    assert target["agent"]==os.environ["TEST_CLI"]
    assert Path(spec["cwd"]).name=="Quell Code"
    if target["agent"]=="codex":
        assert "read-only" in spec["args"]
    else:
        assert "--model" in spec["args"] and "--agent" in spec["args"]
    (path.parent/"bereit.json").write_text(json.dumps({"target":target,"args":spec["args"]}))
    (Path(__file__).parent/"fake-target").write_text(json.dumps(target))
    sys.exit(0)
else:
    info=dict(json.loads((Path(__file__).parent/"fake-target").read_text()),agent_status="idle",interactive_ready=True)
    if args[1]=="get":
        result=dict(type="agent_info",agent=info)
    elif args[1]=="prompt":
        assert "Wert korrigieren" in args[3]
        result=dict(type="agent_prompted",agent=info)
    else:
        sys.exit(3)
print(json.dumps(dict(result=result)))
"""
        )
        fake.chmod(0o700)
        env = dict(
            os.environ,
            PATH=str(self.root) + os.pathsep + os.environ["PATH"],
            HERDR_ENV="1",
            HERDR_PANE_ID="w1:p1",
            TEST_CLI="opencode",
            HF_LOKAL_PORT="11434",
            HF_OPENAI_API_KEY="fixture",
        )
        j, c = self.active()
        self.cli("sitzung", j, "--bestaetigt", env=env, fail=True)
        self.assertIsNone(self.cli("zeige", j)["session"])
        self.cli("modelle", "--opus", "local/opus", "--sonnet", "local/sonnet", "--codex", "my-codex")
        arch = self.cli("sitzung", j, "--rolle", "architekt", "--bestaetigt", env=env)["session"]
        self.assertEqual(arch["resolved"], "local/opus")
        self.assertNotEqual(arch["cwd"], str(c))
        self.assertTrue((Path(arch["path"]) / "skills/hf-architektur/SKILL.md").exists())
        self.cli("abmelden", j, "--beendet", "--notiz", "Format getrennt testen")
        self.assertIn("Format getrennt testen", self.cli("brief", j)["prompt"])
        dev = self.cli("sitzung", j, "--bestaetigt", env=env)["session"]
        self.assertEqual(dev["resolved"], "local/sonnet")
        self.assertEqual(dev["cwd"], str(c))
        self.assertTrue((Path(dev["path"]) / "skills/hf-entwicklung/SKILL.md").exists())
        self.assertEqual(self.cli("zeige", j)["session"]["pane"], "w89:p66")
        self.cli("sitzung", j, "--bestaetigt", env=env, fail=True)
        self.cli("abmelden", j, "--beendet")
        (c / "a.py").write_text("wert = 6")
        git(c, "-c", "user.name=Alex Eins", "-c", "user.email=eins@example.invalid", "commit", "-qam", "Test")
        h = git(c, "rev-parse", "HEAD")
        self.cli("test", j, "--", sys.executable, "-c", "import a; assert a.wert == 6")
        session = self.cli("sitzung", j, "--bestaetigt", env=dict(env, TEST_CLI="codex"))["session"]
        self.assertTrue(session["submitted"])
        self.assertEqual(session["kind"], "codex")
        self.assertTrue((Path(session["cwd"]) / ".agents/skills/hf-tests/SKILL.md").exists())
        self.assertFalse((c / ".agents").exists())
        self.assertEqual(git(Path(session["cwd"]), "status", "--porcelain"), "")
        self.assertNotIn("hf-entwicklung", session["skills"])
        self.cli("abnehmen", j, h, fail=True)

    def test_two_projects_do_not_share_authors_or_targets(self):
        self.setup_project()
        src2 = self.root / "B"
        src2.mkdir()
        git(src2, "init", "-q", "-b", "main")
        self.save(src2, "a.py", "wert = 0")
        git(src2, "remote", "add", "origin", "https://github.com/Team/B.git")
        self.cli("projekt", "B", "--autor", "Bob", "--email", "b@example.invalid", "--github", "BAccount")
        first, c1 = self.active()
        b = self.cli("neu", "B", "Test", "--ziel", "nichts", "--datei", "a.py")
        c2 = Path(self.cli("start", b["id"])["clone"])
        self.assertEqual(git(c1, "config", "--local", "user.email"), "eins@example.invalid")
        self.assertEqual(git(c2, "config", "--local", "user.email"), "b@example.invalid")
        self.assertEqual(b["profile"]["github"], "Team/B")
        self.assertEqual(b["profile"]["login"], "BAccount")
        self.assertEqual(self.cli("zeige", first)["profile"]["login"], "Owner")
        git(src2, "remote", "set-url", "origin", "https://github.com/Beispielkonto/Projekt.git")
        self.cli("test", b["id"], "--", sys.executable, "-V", fail=True)
        self.assertIn("origin", self.cli("brief", b["id"], fail=True))

    def test_rejection_survives_question_and_export(self):
        j, c, h = self.checked()
        self.cli("urteil", j, h, "--von", "Lea", "--befund", "Randfall fehlt", "--zurueck")
        k = self.cli("frage", j, "Welcher?")["pending"]["key"]
        self.cli("antwort", k, "Null")
        path = self.root / "Weiter"
        self.cli("export", j, path)
        new = self.root / "Ziel"
        self.cli("import", path, self.src, home=new)
        self.assertIn("Randfall fehlt", self.cli("brief", j, home=new)["prompt"])

    def test_single_local_mode_cannot_open_an_account(self):
        j, c = self.active()
        k = self.cli("frage", j, "X?")["pending"]["key"]
        self.assertIn(
            "Hauptordner",
            self.cli(
                "senden",
                k,
                "Team/B",
                "3",
                "--erlaube",
                "Bob",
                "--bestaetigt",
                fail=True,
                env=dict(os.environ, PATH=str(self.root)),
            ),
        )

    @unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Testlauf mit echtem macOS-Prozessschutz")
    def test_bound_transfer_retains_target_and_demands_matching_registered_project(self):
        self.setup_project()
        j, c = self.active()
        (c / "a.py").write_text("wert = 7")
        git(c, "-c", "user.name=Alex Eins", "-c", "user.email=eins@example.invalid", "commit", "-qam", "Vor Übergabe")
        self.cli("pause", j)
        exp = self.root / "export"
        self.cli("export", j, exp)
        original = self.root.parent
        self.root = original / "Neu"
        setup_factory.install(self.root)
        clone = self.root / self.src.name
        git(self.root, "clone", "--no-local", "--single-branch", str(self.src), str(clone))
        git(clone, "remote", "set-url", "origin", "git@github.com:Wrong/Remote.git")
        self.cli("projekt", clone.name, "--autor", "Bob", "--email", "b@example.invalid", "--github", "Bob")
        self.cli("import", exp, clone.name, fail=True)
        self.root = original / "Dritter"
        setup_factory.install(self.root)
        clone = self.root / self.src.name
        git(self.root, "clone", "--no-local", "--single-branch", str(self.src), str(clone))
        git(clone, "remote", "set-url", "origin", "git@github.com:Beispielkonto/Projekt.git")
        self.cli("projekt", clone.name, "--autor", "Bob", "--email", "b@example.invalid", "--github", "Bob")
        other = self.cli("import", exp, clone.name)
        self.assertEqual(git(Path(other["clone"]), "config", "--local", "user.name"), "Bob")
        dest = Path(other["clone"])
        self.assertEqual(git(dest, "log", "-1", "--format=%an"), "Alex Eins")
        self.cli("start", j)
        (dest / "a.py").write_text("wert = 8")
        git(dest, "-c", "user.name=Bob", "-c", "user.email=b@example.invalid", "commit", "-qam", "Nach Übergabe")
        self.assertEqual(self.cli("test", j, "--", sys.executable, "-V")["status"], "GETESTET")


if __name__ == "__main__":
    unittest.main()
