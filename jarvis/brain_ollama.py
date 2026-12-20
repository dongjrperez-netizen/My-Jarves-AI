"""A free brain that runs on your own PC with Ollama (https://ollama.com).

It uses the same tools as the Claude brain, minus web search. Answers are less
clever than Claude's and speed depends on your computer."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from jarvis import config
from jarvis.brain import REPORT_WORDS, SYSTEM_PROMPT
from jarvis.tools import ALL_TOOLS
from jarvis.tools.memory import load_memories

OLLAMA_PROMPT = SYSTEM_PROMPT.replace(
    ", and search the web for\n  news or facts that may have changed.",
    ". You cannot search the web; say so if asked\n  about news or live facts.",
) + "\n- Only call a tool when it is needed to answer. Never invent tool results."

MAX_STEPS = 8


def ollama_tool_specs() -> list[dict]:
    """Jarvis's tools in the format Ollama expects."""
    specs = []
    for tool in ALL_TOOLS:
        d = tool.to_dict()
        specs.append({
            "type": "function",
            "function": {"name": d["name"], "description": d["description"], "parameters": d["input_schema"]},
        })
    return specs


@dataclass
class OllamaBrain:
    client: Any = None
    history: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.client is None:
            import ollama

            self.client = ollama.Client(host=config.OLLAMA_HOST)
        self._tools = {t.to_dict()["name"]: t for t in ALL_TOOLS}
        self._specs = ollama_tool_specs()

    def _opening_context(self) -> str:
        parts = []
        if config.USER_NAME:
            parts.append(f"The user's name is {config.USER_NAME}.")
        if config.HOME_CITY:
            parts.append(f"The user's home city is {config.HOME_CITY}.")
        memories = load_memories()
        if memories:
            parts.append("What you remember about the user:\n" + "\n".join(f"- {m['fact']}" for m in memories))
        return "\n".join(parts)

    def _run_tool(self, name: str, arguments: Any) -> str:
        tool = self._tools.get(name)
        if tool is None:
            return f"Error: there is no tool called {name}."
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments or "{}")
            except json.JSONDecodeError:
                return "Error: the tool arguments were not valid JSON."
        try:
            result = tool.call(dict(arguments or {}))
        except Exception as err:  # bad arguments or the tool itself failed
            return f"Error: {err}"
        return result if isinstance(result, str) else json.dumps(result)

    def ask(self, text: str, on_tool: Callable[[str], None] | None = None) -> str:
        if not self.history:
            context = self._opening_context()
            self.history.append({"role": "system", "content": OLLAMA_PROMPT + (f"\n\n{context}" if context else "")})
        start = len(self.history)
        self.history.append({"role": "user", "content": text})
        options = {"num_ctx": 8192}
        if REPORT_WORDS.search(text):
            options["num_predict"] = 2048
        try:
            for _ in range(MAX_STEPS):
                response = self.client.chat(
                    model=config.OLLAMA_MODEL, messages=self.history, tools=self._specs,
                    options=options, keep_alive="30m",
                )
                message = response.message
                calls = message.tool_calls or []
                entry: dict = {"role": "assistant", "content": message.content or ""}
                if calls:
                    entry["tool_calls"] = [
                        {"function": {"name": c.function.name, "arguments": dict(c.function.arguments or {})}}
                        for c in calls
                    ]
                self.history.append(entry)
                if not calls:
                    return (message.content or "").strip()
                for call in calls:
                    if on_tool:
                        on_tool(call.function.name)
                    result = self._run_tool(call.function.name, call.function.arguments)
                    self.history.append({"role": "tool", "tool_name": call.function.name, "content": result})
        except Exception:
            del self.history[start:]
            raise
        del self.history[start:]
        return "That took more steps than I allow myself. Could you break it into smaller asks?"

    def reset(self) -> None:
        self.history.clear()
