"""Speak replies out loud: natural Microsoft voices through edge-tts, with an offline backup."""

from __future__ import annotations

import os
import re
import tempfile
import threading

from jarvis import config


def to_speech_text(text: str) -> str:
    """Strip Markdown and other symbols that sound wrong when read aloud."""
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)        # code blocks
    text = re.sub(r"`([^`]*)`", r"\1", text)                       # inline code
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)         # links and images
    text = re.sub(r"https?://\S+", "the link", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)       # bullets
    text = re.sub(r"(\*\*|__|\*|_|~~)(.+?)\1", r"\2", text)          # bold / italic
    text = re.sub(r"[|>#*_~]", " ", text)
    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", text)  # emoji
    return re.sub(r"\s+", " ", text).strip()


class Mouth:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._offline_engine = None
        self.using_backup = False

    def stop(self) -> None:
        """Stop talking (used when you press Ctrl+C)."""
        self._stop.set()
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

    def say(self, text: str) -> None:
        text = to_speech_text(text)
        if not text:
            return
        self._stop.clear()
        if not self.using_backup:
            try:
                self._say_edge(text)
                return
            except KeyboardInterrupt:
                self.stop()
                raise
            except Exception:
                # No internet or the service changed: switch to the offline voice for this session.
                self.using_backup = True
        self._say_offline(text)

    def _say_edge(self, text: str) -> None:
        import edge_tts
        import sounddevice as sd
        import soundfile as sf

        fd, path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        try:
            edge_tts.Communicate(text, config.VOICE, rate=config.VOICE_RATE).save_sync(path)
            audio, rate = sf.read(path, dtype="float32")
        finally:
            os.remove(path)
        if self._stop.is_set():
            return
        sd.play(audio, rate)
        sd.wait()

    def _say_offline(self, text: str) -> None:
        import pyttsx3

        if self._offline_engine is None:
            self._offline_engine = pyttsx3.init()
            self._offline_engine.setProperty("rate", 180)
        self._offline_engine.say(text)
        self._offline_engine.runAndWait()
