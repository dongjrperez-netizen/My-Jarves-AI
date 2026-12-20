"""Long-term memory: facts about the user kept in data/memory.json."""

from __future__ import annotations

import json
from datetime import datetime

from anthropic import beta_tool

from jarvis import config


def load_memories() -> list[dict]:
    if not config.MEMORY_FILE.exists():
        return []
    try:
        return json.loads(config.MEMORY_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save(memories: list[dict]) -> None:
    config.MEMORY_FILE.write_text(json.dumps(memories, indent=2, ensure_ascii=False), encoding="utf-8")


@beta_tool
def remember(fact: str) -> str:
    """Save a lasting fact about the user (name, preferences, plans, people, routines) so you
    remember it in future sessions. Call it whenever the user tells you something worth keeping.

    Args:
        fact: The fact in one short sentence, e.g. "Dong likes black coffee".
    """
    memories = load_memories()
    if any(m["fact"].lower() == fact.strip().lower() for m in memories):
        return "Already remembered."
    memories.append({"fact": fact.strip(), "saved": datetime.now().strftime("%Y-%m-%d")})
    _save(memories)
    return "Remembered."


@beta_tool
def forget(fact: str) -> str:
    """Delete a saved fact when the user asks you to forget it or it is no longer true.

    Args:
        fact: The saved fact, or words from it.
    """
    memories = load_memories()
    needle = fact.strip().lower()
    kept = [m for m in memories if needle not in m["fact"].lower()]
    if len(kept) == len(memories):
        return "No saved fact matched."
    _save(kept)
    return f"Forgot {len(memories) - len(kept)} fact(s)."


@beta_tool
def recall() -> str:
    """List everything you have saved about the user."""
    memories = load_memories()
    if not memories:
        return "Nothing saved yet."
    return "\n".join(f"- {m['fact']} (saved {m['saved']})" for m in memories)
