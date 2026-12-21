"""Wait for "Hey Jarvis" (openWakeWord) or a clap. Both run offline and are light on CPU."""

from __future__ import annotations

from typing import Callable

import numpy as np

from jarvis import config

SAMPLE_RATE = 16_000
CHUNK = 1280  # 80 ms, the frame size openWakeWord expects


def apply_gain(chunk: np.ndarray, gain: float) -> np.ndarray:
    """Make 16-bit audio louder (or quieter) without wrapping around."""
    if gain == 1.0:
        return chunk
    return np.clip(chunk.astype(np.float32) * gain, -32768, 32767).astype(np.int16)


def wake_hint(wake) -> str:
    """What to tell the user to do to wake Jarvis, e.g. 'Say "Hey Jarvis" or clap twice'."""
    clap = {1: "clap once", 2: "clap twice"}.get(wake.clap.claps_needed) if wake.clap else None
    if wake._model is None and clap:
        return clap.capitalize()
    return 'Say "Hey Jarvis"' + (f" or {clap}" if clap else "")


def make_clap_detector():
    """The clap detector set in .env with JARVIS_CLAP (double, single or off)."""
    from jarvis.voice.clap import ClapDetector

    mode = config.CLAP_MODE
    if mode in ("off", "no", "false", "0", "none"):
        return None
    return ClapDetector(SAMPLE_RATE, claps=1 if mode == "single" else 2, min_level=config.CLAP_LEVEL)


class WakeWord:
    def __init__(self) -> None:
        self._model = None
        self._loaded = False
        self.clap = make_clap_detector()

    def load(self) -> None:
        """Load the "hey jarvis" model. The first run downloads it (a few MB) from GitHub.
        If it can't load but clapping is on, Jarvis still wakes on claps."""
        if self._loaded:
            return
        try:
            from openwakeword import utils
            from openwakeword.model import Model

            utils.download_models(["hey_jarvis_v0.1"])
            self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        except Exception:
            if self.clap is None:
                raise
            self._model = None
        self._loaded = True

    def score(self, chunk: np.ndarray) -> float:
        """Score one 80 ms chunk of 16-bit audio (0 = not heard, 1 = sure)."""
        if self._model is None:
            return 0.0
        prediction = self._model.predict(chunk)
        return float(max(prediction.values()))

    def check(self, chunk: np.ndarray) -> float:
        """Score a chunk for the wake word and claps. 1.0 means the clap pattern was heard."""
        if self.clap is not None and self.clap.feed(chunk):
            return 1.0
        return self.score(chunk)

    def _reset(self) -> None:
        if self._model is not None:
            self._model.reset()
        if self.clap is not None:
            self.clap.reset()

    def wait(self, should_stop: Callable[[], bool] | None = None) -> float | None:
        """Block until someone says "Hey Jarvis" or claps. Returns the confidence score, or None if
        `should_stop` returned True first (checked every 80 ms)."""
        import sounddevice as sd

        self.load()
        self._reset()
        threshold = config.WAKE_THRESHOLD
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=CHUNK) as stream:
            while True:
                if should_stop is not None and should_stop():
                    return None
                chunk, _overflowed = stream.read(CHUNK)
                score = self.check(apply_gain(chunk[:, 0], config.MIC_GAIN))
                if score >= threshold:
                    self._reset()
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
