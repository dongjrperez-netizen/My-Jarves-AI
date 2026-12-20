"""Runs the brain against a fake Claude API, so no key or credit is needed."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import anthropic
import pytest

from jarvis.brain import Brain


def _message(content, stop_reason, n):
    return {
        "id": f"msg_{n}", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "content": content, "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


@pytest.fixture
def fake_api():
    requests: list[dict] = []
    replies = [
        _message([{"type": "tool_use", "id": "toolu_1", "name": "get_datetime", "input": {}}], "tool_use", 1),
        _message([{"type": "text", "text": "It is now Sunday, sir."}], "end_turn", 2),
        _message([{"type": "text", "text": "You asked about the time."}], "end_turn", 3),
    ]

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(body)
            payload = json.dumps(replies[len(requests) - 1]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = anthropic.Anthropic(api_key="test", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=0)
    yield client, requests
    server.shutdown()


def test_tool_call_and_follow_up(fake_api):
    client, requests = fake_api
    brain = Brain(client=client)

    assert brain.ask("What time is it?") == "It is now Sunday, sir."
    # Second request carries the tool result back to Claude.
    assert requests[1]["messages"][-1]["content"][0]["type"] == "tool_result"
    assert requests[1]["output_config"] == {"effort": "low"}
    assert requests[1]["fallbacks"] == "default"

    assert brain.ask("What did I ask?") == "You asked about the time."
    roles = [m["role"] for m in requests[2]["messages"]]
    assert roles == ["user", "assistant", "user", "assistant", "user"]
    assert len(brain.history) == 6


def test_report_requests_use_higher_effort(fake_api):
    client, requests = fake_api
    Brain(client=client).ask("Make me a daily report")
    assert requests[0]["output_config"] == {"effort": "medium"}
