"""The brain: sends the conversation to Claude and lets it use Jarvis's tools."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

import anthropic
from anthropic.types.beta import BetaMessage, BetaMessageParam

from jarvis import config
from jarvis.tools import ALL_TOOLS
from jarvis.tools.memory import load_memories

# Keep this text fixed. It's cached between requests, and any change resets the cache.
SYSTEM_PROMPT = """You are JARVIS, a personal AI assistant running on the user's own Windows computer.
You talk like a calm, witty, loyal butler-engineer: warm, confident, a little dry humour, never stiff.

How you work:
- Your replies are spoken out loud later, so keep everyday answers short: one to three sentences,
  plain words, no tables, no Markdown symbols, no emoji. Longer only when the user asks for detail.
- Use your tools to act instead of guessing: check the time with get_datetime, the PC with
  get_system_report, the weather with get_weather, open apps with open_app, and search the web for
  news or facts that may have changed.
- When the user asks for a report, gather the facts with your tools first, write a clear,
  well-organised report in Markdown, save it with save_report, then tell the user in one or two
  sentences what it says and that it is saved.
- When the user tells you something lasting about themselves (name, likes, routines, plans),
  save it with remember. Don't announce every save.
- If a tool fails, say so plainly and offer another way.
- Address the user by name now and then if you know it."""

REPORT_WORDS = re.compile(r"\b(report|summar|analy[sz]|brief(ing)?|research|plan)\w*", re.IGNORECASE)


@dataclass
class Brain:
    client: anthropic.Anthropic = field(default_factory=anthropic.Anthropic)
    history: list[BetaMessageParam] = field(default_factory=list)

    def _server_tools(self) -> list[dict]:
        if not config.WEB_SEARCH:
            return []
        return [{"type": "web_search_20260318", "name": "web_search", "max_uses": 3}]

    def _opening_context(self) -> str:
        """Facts for the first message of a session (kept out of the system prompt so it stays cached)."""
        parts = []
        if config.USER_NAME:
            parts.append(f"The user's name is {config.USER_NAME}.")
        if config.HOME_CITY:
            parts.append(f"The user's home city is {config.HOME_CITY}.")
        memories = load_memories()
        if memories:
            parts.append("What you remember about the user:\n" + "\n".join(f"- {m['fact']}" for m in memories))
        return "\n".join(parts)

    def ask(self, text: str, on_tool: Callable[[str], None] | None = None) -> str:
        """Send one user message, run any tools Claude asks for, and return Claude's spoken reply."""
        if not self.history:
            context = self._opening_context()
            if context:
                text = f"<context>\n{context}\n</context>\n\n{text}"
        self.history.append({"role": "user", "content": text})
        effort = config.REPORT_EFFORT if REPORT_WORDS.search(text) else config.CHAT_EFFORT

        runner = self.client.beta.messages.tool_runner(
            model=config.MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=[*ALL_TOOLS, *self._server_tools()],
            messages=list(self.history),
            output_config={"effort": effort},
            cache_control={"type": "ephemeral"},
            # If Claude declines a request for safety reasons, the API retries it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            thread=False,
            max_iterations=15,
        )

        final: BetaMessage | None = None
        try:
            for message in runner:
                final = message
                self._record(message)
                if on_tool:
                    for block in message.content:
                        if block.type in ("tool_use", "server_tool_use"):
                            on_tool(block.name)
                tool_results = runner.generate_tool_call_response()
                if tool_results is not None and message.stop_reason == "tool_use":
                    self.history.append(tool_results)
        except Exception:
            # Drop the half-finished turn so the next question starts from a clean history.
            self._rollback()
            raise

        if final is None:
            return ""
        if final.stop_reason == "refusal":
            self._rollback()
            return "I'm afraid I can't help with that one."
        if self.history and self.history[-1]["role"] != "assistant":
            # The run stopped on a tool call (iteration cap). Close the turn so history stays valid.
            self._rollback()
            return "That took more steps than I allow myself. Could you break it into smaller asks?"
        return "".join(b.text for b in final.content if b.type == "text").strip()

    def _record(self, message: BetaMessage) -> None:
        param = message.to_param()
        last = self.history[-1] if self.history else None
        if last is not None and last["role"] == "assistant":
            # A paused server-tool turn was resumed: the new content continues the same assistant message.
            last["content"] = [*list(last["content"]), *list(param["content"])]
        else:
            self.history.append(param)

    def _rollback(self) -> None:
        """Remove everything from the last plain user message on."""
        for i in range(len(self.history) - 1, -1, -1):
            if self.history[i]["role"] == "user" and isinstance(self.history[i]["content"], str):
                del self.history[i:]
                return

    def reset(self) -> None:
        self.history.clear()


def make_brain():
    """The brain picked in .env with JARVIS_BRAIN: "ollama" (default) or "claude"."""
    if config.BRAIN == "ollama":
        from jarvis.brain_ollama import OllamaBrain

        return OllamaBrain()
    return Brain()


def friendly_error(err: Exception) -> str:
    """A short explanation of an API error that the user can act on."""
    try:
        import ollama
    except ImportError:
        ollama = None
    if ollama is not None and isinstance(err, ollama.ResponseError):
        if err.status_code == 404:
            return (f"The Ollama model {config.OLLAMA_MODEL} isn't downloaded. "
                    f"Run 'ollama pull {config.OLLAMA_MODEL}' in a terminal.")
        return f"Ollama error: {err.error}"
    if config.BRAIN == "ollama" and isinstance(err, ConnectionError):
        return "I can't reach Ollama. Open the Ollama app (or run 'ollama serve') and try again."
    if isinstance(err, anthropic.AuthenticationError):
        return "I can't sign in to Claude. Run 'ant auth login' or put ANTHROPIC_API_KEY in the .env file."
    if isinstance(err, anthropic.PermissionDeniedError):
        return f"Claude refused access: {err.message}"
    if isinstance(err, anthropic.RateLimitError):
        return "Too many requests right now. Wait a moment and try again."
    if isinstance(err, anthropic.APIStatusError):
        return f"Claude API error {err.status_code}: {err.message}"
    if isinstance(err, anthropic.APIConnectionError):
        return "I can't reach Claude. Check your internet connection."
    return f"Something went wrong: {err}"
