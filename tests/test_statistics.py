"""Metrics are from a single identified session or remain unknown."""

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401


class Measurements(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.s = {"name": "hf-t", "kind": "opencode", "cwd": str(self.folder), "started": "2026-12-10T00:00:00+00:00"}

    def test_select_only_numerical_fields_for_matching_opencode_session(self):
        import usage

        db = self.folder / "empty.db"
        con = sqlite3.connect(db)
        self.addCleanup(con.close)
        con.execute(
            "CREATE TABLE session(id text,directory text,tokens_input int,tokens_output int,"
            "tokens_cache_read int,tokens_cache_write int,tokens_reasoning int,cost real, title text)"
        )
        for id, value in [("ses_first", 2), ("ses_next", 1000)]:
            con.execute("INSERT INTO session VALUES(?,?,?,3,4,5,6,0.12,'NEVER LOG')", (id, self.s["cwd"], value))
        con.commit()
        info = dict(agent_session=dict(agent="opencode", kind="id", value="ses_first"))
        with patch("usage.db_path", return_value=db):
            self.assertEqual(usage.read(self.s, {}), {})
            data = usage.read(self.s, info)
            self.assertEqual(data["input_tokens"], 2)
            self.assertEqual(data["output_tokens"], 3)
            self.assertNotIn("NEVER LOG", str(data))
            self.assertEqual(usage.read(dict(self.s, cwd="/other"), info), {})
            self.assertEqual(
                usage.read(self.s, dict(agent_session=dict(agent="opencode", kind="path", value="/bad"))), {}
            )

    def test_codex_request_is_bound_to_matching_id_and_never_uses_aggregate_as_thread(self):
        import usage

        script = self.folder / "codex"
        script.write_text(
            "#!"
            + sys.executable
            + "\n"
            + """
import sys,json
assert sys.argv[1:]==["app-server","--listen","stdio://"]
for line in sys.stdin:
    obj=json.loads(line)
    if obj["method"]=="initialize": result={}
    elif obj["method"]=="initialized": continue
    elif obj["method"]=="account/rateLimits/read":
        result={"rateLimits":{"primary":{"usedPercent":90}}}
    elif obj["method"]=="account/usage/read":
        assert obj["params"]=={"threadId":"id-123"}
        result={"threadUsage":{"threadId":"id-123","groups":[{"inputTokens":3,"outputTokens":2},{"inputTokens":6,"outputTokens":4}]},"summary":{"lifetimeTokens":9999}}
    else: raise Exception()
    print(json.dumps({"id":obj["id"],"result":result}),flush=True)
"""
        )
        script.chmod(0o700)
        info = dict(agent_session=dict(agent="codex", kind="id", value="id-123"))
        s = dict(self.s, kind="codex")
        with patch.dict(os.environ, PATH=str(self.folder)):
            self.assertFalse(usage.read(s, info))
            data = usage.read(s, info, query=True)
            self.assertEqual(data["output_tokens"], 6)
            self.assertEqual(data["input_tokens"], 9)
            self.assertNotIn(9999, data.values())
            self.assertEqual(usage.codex_quota(self.folder)["verbraucht"], 90)
        with patch("usage.rpc", return_value=dict(threadUsage=dict(threadId="other", groups=[{"inputTokens": 22}]))):
            self.assertFalse(usage.read(s, info, query=True))
