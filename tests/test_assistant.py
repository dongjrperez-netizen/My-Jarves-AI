"""The HUD's background worker, driven without a window, microphone or API."""

import queue
import time

from jarvis import config
from jarvis.assistant import Assistant


class FakeBrain:
    def __init__(self):
        self.asked = []

    def ask(self, text, on_tool=None):
        self.asked.append(text)
        if on_tool:
            on_tool("get_weather")
        return f"Answer to {text}"

    def reset(self):
        pass


class FakeEars:
    def __init__(self, utterances):
        self.utterances = list(utterances)

    def record(self, no_speech_timeout=None):
        return self.utterances.pop(0) if self.utterances else None

    def transcribe(self, audio):
        return audio


def events_until(assistant, kind, timeout=3.0):
    seen = []
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            event = assistant.events.get(timeout=0.05)
        except queue.Empty:
            continue
        seen.append(event)
        if event[0] == kind and (kind != "jarvis" or event[1].startswith("Answer")):
            return seen
    raise AssertionError(f"no {kind!r} event; saw {seen}")


def test_typed_message_gets_an_answer():
    a = Assistant(brain=FakeBrain(), load_voice=False)
    a.start()
    a.submit("What's the weather?")
    seen = events_until(a, "jarvis")
    assert ("jarvis", "Answer to What's the weather?") in seen
    assert ("activity", "Checking the weather") in seen
    assert ("state", "thinking") in seen
    a.shutdown()


def test_mic_button_listens_and_takes_a_follow_up(monkeypatch):
    monkeypatch.setattr(config, "FOLLOW_UP_SECONDS", 6.0)
    brain = FakeBrain()
    a = Assistant(brain=brain, ears=FakeEars(["Open notepad", "And calculator"]), load_voice=False)
    a.start()
    a.listen_now()
    seen = events_until(a, "jarvis")
    seen += events_until(a, "jarvis")
    assert ("user", "Open notepad") in seen and ("user", "And calculator") in seen
    assert brain.asked == ["Open notepad", "And calculator"]
    a.shutdown()


def test_goodbye_closes_the_window():
    a = Assistant(brain=FakeBrain(), load_voice=False)
    a.start()
    a.submit("Goodbye Jarvis")
    events_until(a, "quit")
    a.join(timeout=2)
    assert not a.is_alive()


def test_idle_is_not_repeated_while_waiting():
    a = Assistant(brain=FakeBrain(), load_voice=False)
    a.start()
    time.sleep(1.3)  # two or more empty waits
    a.shutdown()
    states = [e for e in list(a.events.queue) if e == ("state", "idle")]
    assert len(states) == 1
