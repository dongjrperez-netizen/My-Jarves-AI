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

# Which brain to use: "claude" (Claude API, needs credit) or "ollama" (free, runs on this PC).
BRAIN = os.getenv("JARVIS_BRAIN", "ollama").strip().lower()
OLLAMA_MODEL = os.getenv("JARVIS_OLLAMA_MODEL", "qwen2.5:7b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

MODEL = os.getenv("JARVIS_MODEL", "claude-opus-5-5")
# "low" keeps everyday chat fast; reports use REPORT_EFFORT.
CHAT_EFFORT = os.getenv("JARVIS_CHAT_EFFORT", "low")
REPORT_EFFORT = os.getenv("JARVIS_REPORT_EFFORT", "medium")
USER_NAME = os.getenv("JARVIS_USER_NAME", "").strip()
HOME_CITY = os.getenv("JARVIS_HOME_CITY", "").strip()
# Stage 2: voice
VOICE_MODE = os.getenv("JARVIS_VOICE", "on").lower() not in {"off", "false", "0", "no"}
VOICE = os.getenv("JARVIS_TTS_VOICE", "en-GB-RyanNeural")  # British male, the classic Jarvis sound
VOICE_RATE = os.getenv("JARVIS_TTS_RATE", "+5%")
WHISPER_MODEL = os.getenv("JARVIS_WHISPER_MODEL", "base")  # tiny, base, small, medium
WHISPER_LANGUAGE = os.getenv("JARVIS_WHISPER_LANGUAGE", "").strip()  # e.g. "en"; empty = detect
# Stage 3: wake word
WAKE_WORD = os.getenv("JARVIS_WAKE_WORD", "on").lower() not in {"off", "false", "0", "no"}
WAKE_THRESHOLD = float(os.getenv("JARVIS_WAKE_THRESHOLD", "0.4"))  # higher = fewer false wakes
# Clap to wake: "double" (default), "single" or "off". Level: how loud a clap must be (0-1), lower = more sensitive.
CLAP_MODE = os.getenv("JARVIS_CLAP", "double").strip().lower()
CLAP_LEVEL = float(os.getenv("JARVIS_CLAP_LEVEL", "0.15"))
# Boost a quiet microphone before listening for the wake word and claps (1.0 = as is). Set by mic-test.bat.
MIC_GAIN = float(os.getenv("JARVIS_MIC_GAIN", "1.0"))
FOLLOW_UP_SECONDS = float(os.getenv("JARVIS_FOLLOW_UP_SECONDS", "6"))  # 0 = always need the wake word
WEB_SEARCH = os.getenv("JARVIS_WEB_SEARCH", "on").lower() not in {"off", "false", "0", "no"}

DATA_DIR.mkdir(exist_ok=True)
REPORTS_DIR.mkdir(exist_ok=True)
