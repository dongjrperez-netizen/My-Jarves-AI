"""Settings for Jarvis, read from the .env file next to the project."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")

DATA_DIR = PROJECT_DIR / "data"
REPORTS_DIR = PROJECT_DIR / "reports"
MEMORY_FILE = DATA_DIR / "memory.json"

MODEL = os.getenv("JARVIS_MODEL", "claude-opus-5-5")
# "low" keeps everyday chat fast; reports use REPORT_EFFORT.
CHAT_EFFORT = os.getenv("JARVIS_CHAT_EFFORT", "low")
REPORT_EFFORT = os.getenv("JARVIS_REPORT_EFFORT", "medium")
USER_NAME = os.getenv("JARVIS_USER_NAME", "").strip()
HOME_CITY = os.getenv("JARVIS_HOME_CITY", "").strip()
WEB_SEARCH = os.getenv("JARVIS_WEB_SEARCH", "on").lower() not in {"off", "false", "0", "no"}

DATA_DIR.mkdir(exist_ok=True)
REPORTS_DIR.mkdir(exist_ok=True)
