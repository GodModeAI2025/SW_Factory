"""Echte Darstellungsvarianten mit synthetischen Inhalten. Keine Modellaufrufe."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401

import herdr_link
import meter
import proposals
import protocol_lines as protocol

CHANNEL = "1234567890abcdef"
OUT = f"HF_OUT {CHANNEL} HANDOFF Grün geprüft, Einheitstest offen. Bitte zuerst die Vertragsdaten in Buchung.py kontrollieren. HF_ENDE"
PLAN = f'HF_PLAN {CHANNEL} 3 NEU ["Buchung","Titel","Satz mit zwei Wörtern",["a.py"],[]] HF_ENDE'
WIDE = f"""  ┃                                   HF_OUT {CHANNEL} HANDOFF
  ┃  Beispiel                        Grün geprüft, Einheitstest offen...
  ┃
     HF_OUT {CHANNEL} HANDOFF Grün geprüft, Einheitstest offen. Bitte zuerst      Context
     die Vertragsdaten in Buchung.py kontrollieren. HF_ENDE                                12 tokens
     ▣  Build · Modell"""
NARROW = f"""  ┃
     HF_OUT {CHANNEL} HANDOFF Grün geprüft, Einheitstest
     offen. Bitte zuerst die Vertragsdaten in Buchung.py
     kontrollieren. HF_ENDE
     ▣  Build · Modell"""


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.file = self.folder / "protokoll.txt"
        self.session = dict(runner=str(self.folder), channel=CHANNEL, pane="w2:p3")

    def send(self, *events, status=200):
        part = meter.Part(None, protocol.Capture(self.folder, CHANNEL))
        stream = "".join("data: " + json.dumps(e, ensure_ascii=False) + "\n\n" for e in events).encode()
        for i in range(0, len(stream), 19):
            part.feed(stream[i : i + 19])
        part.end(status, {})

    def test_anthropic_only_one_line_no_transcript(self):
        self.send(
            dict(type="content_block_delta", delta=dict(type="text_delta", text="Privater Satz\n" + OUT[:12])),
            dict(type="content_block_delta", delta=dict(type="text_delta", text=OUT[12:])),
            dict(type="message_stop"),
        )
        self.assertEqual(self.file.read_text().strip(), OUT)
        self.assertEqual(list(self.folder.iterdir()), [self.file])

    def test_responses_delta_and_complete_message(self):
        self.send(dict(type="response.output_text.delta", delta=OUT), dict(type="response.completed"))
        self.assertEqual(self.file.read_text().strip(), OUT)
        self.send(
            dict(
                type="response.completed",
                response=dict(
                    output=[dict(role="assistant", type="message", content=[dict(type="output_text", text=PLAN)])]
                ),
            )
        )
        self.assertEqual(self.file.read_text().strip(), PLAN)

    def test_local_event_and_whole_completion(self):
        self.send(dict(choices=[dict(delta=dict(content=OUT), finish_reason="stop")]))
        self.assertEqual(self.file.read_text().strip(), OUT)
        self.send(dict(choices=[dict(message=dict(role="assistant", content=PLAN), finish_reason="stop")]))
        self.assertEqual(self.file.read_text().strip(), PLAN)

    def test_ignore_unconfirmed_or_ambiguous_frames(self):
        partial = dict(type="response.output_text.delta", delta=OUT)
        self.send(partial)
        self.send(partial, dict(type="response.failed"))
        self.send(partial, dict(type="response.completed"), status=502)
        self.send(
            dict(type="content_block_delta", delta=dict(type="input_json_delta", text=OUT)), dict(type="message_stop")
        )
        self.send(dict(choices=[dict(message=dict(role="tool", content=OUT), finish_reason="stop")]))
        for candidate in (
            OUT + "\n" + OUT,
            OUT + "\n" + PLAN,
            OUT[:-2],
            OUT.replace(CHANNEL, "abcd"),
            "a" * 17000 + "\n" + OUT,
        ):
            self.send(dict(type="response.output_text.delta", delta=candidate), dict(type="response.completed"))
        self.assertFalse(self.file.exists())

    def report(self, screen):
        with (
            patch.object(herdr_link, "inspect", return_value=dict(agent_status="idle", interactive_ready=True)),
            patch.object(herdr_link, "_call", return_value=screen),
        ):
            return herdr_link.report(self.session)

    def test_complete_wrapped_answer_and_side_column(self):
        self.file.write_text(OUT)
        for screen in (WIDE, NARROW, "• " + OUT, OUT.replace("Buchung", "Buchu\n   ng")):
            answer = self.report(screen)
            self.assertEqual(answer, ("HANDOFF", OUT.split(" HANDOFF ")[1].removesuffix(" HF_ENDE")))

    def test_neither_model_nor_terminal_fragment_is_enough(self):
        self.assertIsNone(self.report(WIDE))
        self.file.write_text(OUT)
        for screen in (
            "",
            "┃   " + OUT,
            NARROW.replace("offen.", "erledigt."),
            NARROW.replace("HF_ENDE", ""),
            NARROW.replace(CHANNEL, "0000"),
            WIDE.replace("Vertragsdaten", "Fremddaten"),
            OUT.replace("Grün", "Rot"),
        ):
            self.assertIsNone(self.report(screen))
        with self.assertRaises(RuntimeError):
            self.report(NARROW + "\n" + WIDE)

    def test_proposal_preserves_json_boundaries_and_counter(self):
        self.file.write_text(PLAN)
        screen = PLAN.replace("zwei Wörtern", "zwei      12 tokens\n      Wörtern")
        with (
            patch.object(herdr_link, "inspect", return_value=dict(agent_status="idle", interactive_ready=True)),
            patch.object(herdr_link, "_call", return_value=screen),
        ):
            self.assertEqual(proposals.read(self.session), (3, PLAN.split(" 3 ")[1].removesuffix(" HF_ENDE")))
            self.assertIsNone(proposals.read(dict(self.session, processed=3)))
