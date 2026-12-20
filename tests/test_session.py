"""Hands-free flow with fake ears, wake word and brain (no mic or API needed)."""

import pytest

from jarvis import config, main
from jarvis.voice import wakeword


class FakeBrain:
    def __init__(self):
        self.asked = []

    def ask(self, text, on_tool=None):
        self.asked.append(text)
        return f"Answer to {text}"

    def reset(self):
        self.asked.clear()


class FakeEars:
    def __init__(self, utterances):
        self.utterances = list(utterances)
        self.waits = []

    def record(self, no_speech_timeout=None):
        self.waits.append(no_speech_timeout)
        if not self.utterances:
            raise KeyboardInterrupt  # end the test run like pressing Ctrl+C
        return self.utterances.pop(0)

    def transcribe(self, audio):
        return audio  # the fake "audio" is already text


class FakeWake:
    def __init__(self):
        self.wakes = 0

    def wait(self):
        self.wakes += 1
        return 0.9


@pytest.fixture(autouse=True)
def no_sound(monkeypatch):
    monkeypatch.setattr(wakeword, "chime", lambda kind="wake": None)
    monkeypatch.setattr(config, "FOLLOW_UP_SECONDS", 6.0)


def make(utterances):
    brain = FakeBrain()
    ears = FakeEars(utterances)
    session = main.Session(brain, ears=ears, mouth=None, wake=FakeWake())
    return session, brain, ears


def test_wake_then_follow_up_without_wake_word():
    # "Hey Jarvis" -> question -> follow-up -> silence -> back to waiting -> Ctrl+C
    session, brain, ears = make(["What time is it?", "And the weather?", None])
    assert session.wake_loop() == "keyboard"
    assert brain.asked == ["What time is it?", "And the weather?"]
    assert ears.waits[:3] == [None, 6.0, 6.0]
    assert session.wake.wakes == 2


def test_sleep_words_end_the_follow_up():
    session, brain, ears = make(["Open notepad", "thank you Jarvis", None])
    session.wake_loop()
    assert brain.asked == ["Open notepad"]
    assert ears.waits[2] is None  # the next listen came after a new "Hey Jarvis"


def test_goodbye_quits():
    session, brain, _ = make(["Goodbye Jarvis."])
    assert session.wake_loop() == "quit"
    assert brain.asked == []


def test_typed_commands(monkeypatch):
    session, brain, _ = make([])
    typed = iter(["/mute", "hello", "/wake"])
    monkeypatch.setattr(main.console, "input", lambda prompt="": next(typed))
    assert session.keyboard_loop() == "wake"
    assert session.muted and brain.asked == ["hello"]
