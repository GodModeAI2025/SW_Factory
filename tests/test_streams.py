"""Kleine Modellantworten für die echten CLIs. Kein Netzwerk außerhalb des Testrechners."""

import io
import json
from email.message import Message


def response(dest):
    if dest["path"].endswith("/messages"):
        msg = dict(
            id="msg_demo",
            type="message",
            role="assistant",
            content=[],
            model=dest["model"],
            usage={"input_tokens": 10, "output_tokens": 1},
            stop_reason=None,
            stop_sequence=None,
        )
        events = [
            dict(type="message_start", message=msg),
            dict(type="content_block_start", index=0, content_block=dict(type="text", text="")),
            dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text="HFOK")),
            dict(type="content_block_stop", index=0),
            dict(
                type="message_delta",
                delta=dict(stop_reason="end_turn", stop_sequence=None),
                usage=dict(output_tokens=2),
            ),
            dict(type="message_stop"),
        ]
    elif dest["path"].endswith("/responses"):
        start = dict(
            id="resp_demo",
            object="response",
            status="in_progress",
            model=dest["model"],
            output=[],
            created_at=1700000000,
        )
        item = dict(type="message", id="msg_demo", role="assistant", status="in_progress", content=[])
        part = dict(type="output_text", text="HFOK", annotations=[])
        idx = dict(output_index=0, content_index=0, item_id=item["id"])
        done = dict(item, status="completed", content=[part])
        end = dict(
            start, status="completed", output=[done], usage=dict(input_tokens=10, output_tokens=2, total_tokens=12)
        )
        events = [
            dict(type="response.created", response=start),
            dict(type="response.output_item.added", output_index=0, item=item),
            dict(type="response.content_part.added", part=dict(part, text=""), **idx),
            dict(type="response.output_text.delta", delta="HFOK", **idx),
            dict(type="response.output_text.done", text="HFOK", **idx),
            dict(type="response.content_part.done", part=part, **idx),
            dict(type="response.output_item.done", output_index=0, item=done),
            dict(type="response.completed", response=end),
        ]
        for n, event in enumerate(events):
            event["sequence_number"] = n
    else:
        chunk = dict(id="chatcmpl-demo", object="chat.completion.chunk", model=dest["model"], created=1700000000)
        events = [
            dict(chunk, choices=[dict(index=0, delta=dict(role="assistant", content="HFOK"), finish_reason=None)]),
            dict(
                chunk,
                choices=[dict(index=0, delta={}, finish_reason="stop")],
                usage=dict(prompt_tokens=10, completion_tokens=2, total_tokens=12),
            ),
        ]
    data = "".join(
        (("event: " + event["type"] + "\n") if "type" in event else "") + "data: " + json.dumps(event) + "\n\n"
        for event in events
    )
    if "type" not in events[0]:
        data += "data: [DONE]\n\n"
    buf = io.BytesIO(data.encode())
    buf.status = 200
    buf.headers = Message()
    buf.headers["Content-Type"] = "text/event-stream"
    return buf
