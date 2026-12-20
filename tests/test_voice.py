import numpy as np

from jarvis.voice.ears import BLOCK_SECONDS, SAMPLE_RATE, ListenSettings, cut_speech
from jarvis.voice.mouth import to_speech_text

N = int(SAMPLE_RATE * BLOCK_SECONDS)
rng = np.random.default_rng(0)


def quiet(n):
    return [rng.normal(0, 0.002, N).astype("float32") for _ in range(n)]


def loud(n):
    t = np.arange(N) / SAMPLE_RATE
    return [(0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32") for _ in range(n)]


def test_cut_speech_finds_the_utterance():
    settings = ListenSettings(silence_seconds=0.3)
    blocks = quiet(20) + loud(30) + quiet(15) + loud(5)
    audio = cut_speech(blocks, settings)
    assert audio is not None
    # Speech plus a little lead-in and the trailing silence, but not the second burst.
    seconds = len(audio) / SAMPLE_RATE
    assert 0.9 < seconds < 1.6


def test_cut_speech_returns_none_for_silence():
    assert cut_speech(quiet(100), ListenSettings()) is None


def test_speech_text_drops_markdown():
    text = "## Report\n- **CPU** is fine ✅\n- See [docs](https://x.y) and `psutil`"
    assert to_speech_text(text) == "Report CPU is fine See docs and psutil"
