"""Save reports Jarvis writes as Markdown files in the reports folder."""

from __future__ import annotations

import re
from datetime import datetime

from anthropic import beta_tool

from jarvis import config


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return slug[:60] or "report"


@beta_tool
def save_report(title: str, content: str) -> str:
    """Save a report as a Markdown file in the user's reports folder. Use it whenever the user
    asks for a report, summary or notes to keep. Write the full report in `content` first.

    Args:
        title: Short report title, e.g. "Daily report" or "PC health check".
        content: The whole report in Markdown.
    """
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = config.REPORTS_DIR / f"{stamp}_{_slug(title)}.md"
    path.write_text(f"# {title}\n\n_{datetime.now():%A, %B %d, %Y %I:%M %p}_\n\n{content}\n", encoding="utf-8")
    return f"Saved the report to {path}"


@beta_tool
def list_reports() -> str:
    """List the reports saved so far, newest first."""
    files = sorted(config.REPORTS_DIR.glob("*.md"), reverse=True)
    if not files:
        return "No reports saved yet."
    return "\n".join(f.name for f in files[:20])
