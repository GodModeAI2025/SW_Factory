"""Nur numerische Schritte und festgelegte Kategorien aus Modellmeldungen."""

import json
import tempfile
import unittest
from pathlib import Path

from test_leitstand import DeskBase

import activity
import meter
import protocol_lines


def response(root, channel, items, status=200):
    stream = meter.Part(None, protocol_lines.Capture(root, channel))
    for item in items:
        raw = ("data: " + json.dumps(item) + "\n\n").encode()
        for i in range(0, len(raw), 13):
            stream.feed(raw[i:i + 13])
    stream.end(status, {})


class Measurements(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.channel = "0123456789abcdef"
        self.session = dict(runner=str(self.root))

    def test_fragmented_todo_input_and_tool_switch_keep_counts_only(self):
        payload = json.dumps(dict(todos=[dict(status=v, content="secret") for v in ("completed", "in_progress", "pending")]))
        events = [dict(type="content_block_start", index=2, content_block=dict(type="tool_use", name="todowrite"))]
        for part in (payload[:50], payload[50:]):
            events.append(dict(type="content_block_delta", index=2, delta=dict(type="input_json_delta", partial_json=part)))
        events += [dict(type="content_block_stop", index=2), dict(type="message_stop")]
        response(self.root, self.channel, events)
        actual = activity.read(self.session)
        self.assertEqual((actual["schritt"], actual["gesamt"], actual["erledigt"]), (2, 3, 1))
        self.assertNotIn("secret", (self.root / "fortschritt.json").read_text())
        response(self.root, self.channel, [
            dict(type="response.output_item.done", item=dict(type="function_call", name="apply_patch", arguments="secret")),
            dict(type="response.completed")
        ])
        self.assertEqual(activity.read(self.session), actual | dict(quelle="Werkzeugaufruf", taetigkeit="Änderung umsetzen"))

    def test_responses_updates_are_only_observations(self):
        todo = [{"status": "completed", "step": "private"}, {"status": "in_progress"}]
        event = dict(type="function_call", name="update_plan", arguments=json.dumps(dict(plan=todo)))
        response(self.root, self.channel, [dict(type="response.completed", response=dict(output=[event]))])
        self.assertEqual(activity.read(self.session)["schritt"], 2)
        self.assertNotIn("private", (self.root / "fortschritt.json").read_text())
        self.assertFalse((self.root / "protokoll.txt").exists())

    def test_incomplete_bad_channel_invalid_or_failed_responses_do_not_claim_progress(self):
        for part, end, status in (("0123456789abcdef 3/7 TEST", False, 200), ("0000000000000000 1/2 TEST", True, 200),
                                  ("0123456789abcdef 8/7 CODE", True, 200), ("0123456789abcdef 1/2 TEST", True, 429)):
            items = [dict(type="response.output_text.delta", delta=f"HF_SCHRITT {part} HF_ENDE")]
            if end:
                items.append(dict(type="response.completed"))
            response(self.root, self.channel, items, status)
            self.assertEqual(activity.read(self.session), {})
        path = self.root / "fortschritt.json"
        path.write_text('{"quelle":"Werkzeugaufruf","taetigkeit":"Hochladen"}')
        self.assertEqual(activity.read(self.session), {})


class Reporting(DeskBase):
    def test_supervisor_reports_step_and_archive_without_ending_the_session(self):
        key, s = self.worker()
        message = f"HF_SCHRITT {s['channel']} 3/7 TEST HF_ENDE"
        response(Path(s["runner"]), s["channel"], [dict(type="response.output_text.delta", delta=message),
                                                     dict(type="response.completed")])
        for command in (("statistik",), ("leitstand", "--einmal")):
            row = next(item for item in self.run_hf(*command) if item["id"] == key)
            self.assertEqual(row["fortschritt"]["schritt"], 3)
        self.assertTrue(self.board.get(key)["session"])
        self.assertEqual(len(self.prompts), 1)
        self.run_hf("abmelden", key, "--beendet")
        row = next(row for row in self.run_hf("statistik", "--verlauf") if row["id"] == key)
        self.assertEqual(row["fortschritt"]["gesamt"], 7)
        self.assertEqual(row["fortschritt"]["taetigkeit"], "Tests ausführen")
