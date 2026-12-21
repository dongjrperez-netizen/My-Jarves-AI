"""The background worker behind the HUD: wake word, listening, thinking and speaking.

It runs on its own thread and talks to the window only through two queues:
`inbox` (what you typed, or a request to listen) and `events` (what to show)."""

from __future__ import annotations

import queue
import threading
from typing import Any

from jarvis import config
from jarvis.brain import Brain, friendly_error, make_brain
from jarvis.voice.wakeword import wake_hint

LISTEN = "__listen__"  # put this in the inbox to start listening without the wake word

QUIT_WORDS = {"goodbye jarvis", "bye jarvis", "goodbye", "shut down", "/exit", "/quit", "exit", "quit"}
SLEEP_WORDS = {"go to sleep", "that's all", "thats all", "thank you jarvis", "thanks jarvis", "never mind", "nevermind"}

TOOL_LABELS = {
    "get_datetime": "Checking the clock",
    "get_system_report": "Scanning your PC",
    "get_weather": "Checking the weather",
    "open_app": "Opening an app",
    "open_website": "Opening the browser",
    "open_folder": "Opening a folder",
    "save_report": "Saving the report",
    "list_reports": "Looking at your reports",
    "remember": "Saving to memory",
    "forget": "Updating memory",
    "recall": "Checking memory",
    "web_search": "Searching the web",
}


class Assistant(threading.Thread):
    """Events sent to the window, as (kind, value) pairs:
    ("state", "loading" | "idle" | "listening" | "thinking" | "speaking"), ("user", text),
    ("jarvis", text), ("activity", text), ("info", text), ("error", text), ("quit", None)."""

    def __init__(self, brain: Brain | None = None, ears=None, mouth=None, wake=None, chime=None,
                 load_voice: bool = True) -> None:
        super().__init__(daemon=True, name="jarvis-assistant")
        self.brain = brain or make_brain()
        self.ears, self.mouth, self.wake, self.chime = ears, mouth, wake, chime
        self.load_voice = load_voice
        self.inbox: queue.Queue[str] = queue.Queue()
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.muted = False
        self._running = threading.Event()
        self._running.set()

    # ----- called from the window thread -----
    def submit(self, text: str) -> None:
        self.inbox.put(text)

    def listen_now(self) -> None:
        self.inbox.put(LISTEN)

    def stop_speaking(self) -> None:
        if self.mouth is not None:
            self.mouth.stop()

    def shutdown(self) -> None:
        self._running.clear()
        self.stop_speaking()
        self.inbox.put("")  # wake the thread if it is waiting for input

    # ----- the worker thread -----
    def emit(self, kind: str, value: Any = None) -> None:
        self.events.put((kind, value))

    def _load(self) -> None:
        if not (self.load_voice and config.VOICE_MODE):
            self.emit("info", "Voice is off. Type to talk to Jarvis.")
            return
        self.emit("state", "loading")
        try:
            from jarvis.voice.ears import Ears
            from jarvis.voice.mouth import Mouth

            self.emit("activity", "Loading speech recognition")
            ears = Ears()
            ears.load()
            import sounddevice as sd

            sd.check_input_settings(samplerate=16_000, channels=1)
            self.ears, self.mouth = ears, Mouth()
        except Exception as err:
            self.emit("info", f"Voice is off ({err}). You can still type.")
            return
        if config.WAKE_WORD:
            try:
                from jarvis.voice.wakeword import WakeWord, chime

                self.emit("activity", "Loading the wake word")
                wake = WakeWord()
                wake.load()
                self.wake, self.chime = wake, chime
            except Exception as err:
                self.emit("info", f"Wake word is off ({err}). Press the mic button to talk.")

    def run(self) -> None:
        self._load()
        greeting = "At your service" + (f", {config.USER_NAME}." if config.USER_NAME else ".")
        self.emit("jarvis", greeting)
        self.say(greeting)
        show_idle = True
        while self._running.is_set():
            if show_idle:
                self.emit("state", "idle")
                self.emit("activity", wake_hint(self.wake) if self.wake else "Type a message or press the mic")
                show_idle = False
            item = self._next_item()
            if item is None or not self._running.is_set():
                continue
            show_idle = True
            if item == LISTEN:
                if self.ears is None:
                    self.emit("info", "The microphone isn't available.")
                    continue
                self._play_chime("wake")
                self._voice_conversation()
                self._play_chime("sleep")
            elif item.strip():
                if self.handle(item.strip()) == "quit":
                    return

    def _next_item(self) -> str | None:
        try:
            return self.inbox.get_nowait()
        except queue.Empty:
            pass
        if self.wake is not None:
            try:
                score = self.wake.wait(should_stop=lambda: not self.inbox.empty() or not self._running.is_set())
            except Exception as err:
                self.emit("error", f"Wake word stopped: {err}")
                self.wake = None
                return None
            return LISTEN if score is not None else None
        try:
            return self.inbox.get(timeout=0.5)
        except queue.Empty:
            return None

    def _voice_conversation(self) -> None:
        text = self.hear()
        while text and self._running.is_set():
            result = self.handle(text)
            if result in ("quit", "sleep") or config.FOLLOW_UP_SECONDS <= 0:
                return
            text = self.hear(wait=config.FOLLOW_UP_SECONDS)

    def hear(self, wait: float | None = None) -> str:
        self.emit("state", "listening")
        self.emit("activity", "Listening")
        try:
            audio = self.ears.record(no_speech_timeout=wait)
            if audio is None:
                return ""
            self.emit("state", "thinking")
            self.emit("activity", "Understanding")
            text = self.ears.transcribe(audio)
        except Exception as err:
            self.emit("error", f"Microphone problem: {err}")
            return ""
        if text:
            self.emit("user", text)
        return text

    def handle(self, text: str) -> str:
        """Act on one message. Returns "quit", "sleep" or "ok"."""
        command = text.lower().strip(" .!?,")
        if command in QUIT_WORDS:
            self.emit("jarvis", "Goodbye.")
            self.say("Goodbye.")
            self.emit("quit")
            self._running.clear()
            return "quit"
        if command in SLEEP_WORDS:
            self.emit("jarvis", "Very well.")
            self.say("Very well.")
            return "sleep"
        if command == "/new":
            self.brain.reset()
            self.emit("info", "Started a fresh conversation.")
            return "ok"
        if command in ("/mute", "/unmute"):
            self.muted = command == "/mute"
            self.emit("info", "Voice muted." if self.muted else "Voice on.")
            return "ok"

        self.emit("state", "thinking")
        self.emit("activity", "Thinking")
        try:
            reply = self.brain.ask(text, on_tool=lambda name: self.emit("activity", TOOL_LABELS.get(name, name)))
        except Exception as err:
            self.emit("error", friendly_error(err))
            return "ok"
        self.emit("jarvis", reply)
        self.say(reply)
        return "ok"

    def say(self, text: str) -> None:
        if self.mouth is None or self.muted or not text:
            return
        self.emit("state", "speaking")
        self.emit("activity", "Speaking")
        try:
            self.mouth.say(text)
        except Exception as err:
            self.emit("error", f"Voice problem: {err}")

    def _play_chime(self, kind: str) -> None:
        if self.chime is not None:
            try:
                self.chime(kind)
            except Exception:
                pass
