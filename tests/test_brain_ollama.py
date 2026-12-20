"""The Ollama brain against a fake Ollama server (no Ollama install needed)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import ollama
import pytest

from jarvis import config
from jarvis.brain import friendly_error, make_brain
from jarvis.brain_ollama import OllamaBrain


def reply(content="", tool_calls=None):
    message = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {"model": "qwen2.5:7b", "created_at": "2026-12-20T00:00:00Z", "message": message, "done": True}


@pytest.fixture
def fake_ollama():
    requests: list[dict] = []
    replies = [
        reply(tool_calls=[{"function": {"name": "get_datetime", "arguments": {}}}]),
        reply("It is Sunday, sir."),
        reply("You asked about the time."),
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
    yield ollama.Client(host=f"http://127.0.0.1:{server.server_port}"), requests
    server.shutdown()


def test_tool_call_then_answer(fake_ollama):
    client, requests = fake_ollama
    brain = OllamaBrain(client=client)
    used = []
    assert brain.ask("What time is it?", on_tool=used.append) == "It is Sunday, sir."
    assert used == ["get_datetime"]
    tool_msg = requests[1]["messages"][-1]
    assert tool_msg["role"] == "tool" and tool_msg["tool_name"] == "get_datetime" and "," in tool_msg["content"]
    names = {t["function"]["name"] for t in requests[0]["tools"]}
    assert {"get_weather", "open_app", "save_report"} <= names and "web_search" not in names

    assert brain.ask("What did I ask?") == "You asked about the time."
    roles = [m["role"] for m in requests[2]["messages"]]
    assert roles == ["system", "user", "assistant", "tool", "assistant", "user"]


def test_unknown_tool_and_bad_arguments_are_reported_to_the_model():
    brain = OllamaBrain(client=object())
    assert "no tool called" in brain._run_tool("hack", {})
    assert brain._run_tool("get_weather", {"bogus": 1}).startswith("Error")


def test_make_brain_and_errors(monkeypatch):
    monkeypatch.setattr(config, "BRAIN", "ollama")
    assert isinstance(make_brain(), OllamaBrain)
    assert "ollama pull" in friendly_error(ollama.ResponseError("model not found", 404))
    assert "Ollama app" in friendly_error(ConnectionError("refused"))
