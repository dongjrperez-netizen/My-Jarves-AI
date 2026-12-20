"""Wait for "Hey Jarvis" using openWakeWord (runs offline, light on CPU)."""

from __future__ import annotations

from typing import Callable

import numpy as np

from jarvis import config

SAMPLE_RATE = 16_000
CHUNK = 1280  # 80 ms, the frame size openWakeWord expects


class WakeWord:
    def __init__(self) -> None:
        self._model = None

    def load(self) -> None:
        """Load the "hey jarvis" model. The first run downloads it (a few MB) from GitHub."""
        if self._model is not None:
            return
        from openwakeword import utils
        from openwakeword.model import Model

        utils.download_models(["hey_jarvis_v0.1"])
        self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")

    def score(self, chunk: np.ndarray) -> float:
        """Score one 80 ms chunk of 16-bit audio (0 = not heard, 1 = sure)."""
        prediction = self._model.predict(chunk)
        return float(max(prediction.values()))

    def wait(self, should_stop: Callable[[], bool] | None = None) -> float | None:
        """Block until someone says "Hey Jarvis". Returns the confidence score, or None if
        `should_stop` returned True first (checked every 80 ms)."""
        import sounddevice as sd

        self.load()
        self._model.reset()
        threshold = config.WAKE_THRESHOLD
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK) as stream:
            while True:
                if should_stop is not None and should_stop():
                    return None
                chunk, _overflowed = stream.read(CHUNK)
                score = self.score(chunk[:, 0])
                if score >= threshold:
                    self._model.reset()
                    return score


def chime(kind: str = "wake") -> None:
    """Play a short tone: rising when Jarvis starts listening, falling when it stops."""
    import sounddevice as sd

    rate = 24_000
    notes = (660, 990) if kind == "wake" else (880, 550)
    tones = []
    for freq in notes:
        t = np.arange(int(rate * 0.09)) / rate
        tone = 0.18 * np.sin(2 * np.pi * freq * t) * np.hanning(t.size)
        tones.append(tone.astype("float32"))
    sd.play(np.concatenate(tones), rate)
    sd.wait()
