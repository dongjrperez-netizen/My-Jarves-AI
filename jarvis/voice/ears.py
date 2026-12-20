"""Listen to the microphone and turn speech into text with faster-whisper (runs offline)."""

from __future__ import annotations

import queue
from dataclasses import dataclass

import numpy as np

from jarvis import config

SAMPLE_RATE = 16_000  # what Whisper expects
BLOCK_SECONDS = 0.03


@dataclass
class ListenSettings:
    silence_seconds: float = 1.0      # stop after this much quiet once you've started talking
    no_speech_timeout: float = 8.0    # give up if you never start talking
    max_seconds: float = 30.0         # hard limit for one turn
    calibrate_seconds: float = 0.4    # measure room noise first
    min_threshold: float = 0.012      # RMS level that always counts as quiet


def rms(block: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(block), dtype=np.float64)))


def cut_speech(blocks: list[np.ndarray], settings: ListenSettings) -> np.ndarray | None:
    """Pick out one utterance from a list of audio blocks.

    The first blocks set the noise floor. Speech starts at the first loud block and ends after
    `silence_seconds` of quiet. Returns None if nobody spoke. Used on live audio and in tests.
    """
    calib = max(1, int(settings.calibrate_seconds / BLOCK_SECONDS))
    noise = np.median([rms(b) for b in blocks[:calib]]) if blocks else 0.0
    threshold = max(settings.min_threshold, noise * 3.0)
    silence_blocks = int(settings.silence_seconds / BLOCK_SECONDS)

    start = None
    quiet = 0
    for i, block in enumerate(blocks[calib:], start=calib):
        loud = rms(block) > threshold
        if start is None:
            if loud:
                start = max(calib, i - 10)  # keep a little audio from just before the first word
            continue
        quiet = 0 if loud else quiet + 1
        if quiet >= silence_blocks:
            return np.concatenate(blocks[start : i + 1])
    if start is None:
        return None
    return np.concatenate(blocks[start:])


class Ears:
    def __init__(self, settings: ListenSettings | None = None) -> None:
        self.settings = settings or ListenSettings()
        self._model = None

    def load(self) -> None:
        """Load the Whisper model. The first run downloads it (base: about 150 MB)."""
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")

    def record(self, no_speech_timeout: float | None = None) -> np.ndarray | None:
        """Record until you stop talking. Returns 16 kHz mono float32 audio, or None if you said nothing.

        `no_speech_timeout` overrides how long to wait for you to start talking."""
        import sounddevice as sd

        s = self.settings
        blocks: queue.Queue[np.ndarray] = queue.Queue()

        def callback(indata, frames, time_info, status):  # runs on the audio thread
            blocks.put(indata[:, 0].copy())

        collected: list[np.ndarray] = []
        calib = int(s.calibrate_seconds / BLOCK_SECONDS)
        silence_blocks = int(s.silence_seconds / BLOCK_SECONDS)
        max_blocks = int(s.max_seconds / BLOCK_SECONDS)
        wait = s.no_speech_timeout if no_speech_timeout is None else no_speech_timeout
        timeout_blocks = int(wait / BLOCK_SECONDS)
        threshold = s.min_threshold
        started = False
        quiet = 0

        with sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            blocksize=int(SAMPLE_RATE * BLOCK_SECONDS), callback=callback,
        ):
            while len(collected) < max_blocks:
                block = blocks.get()
                collected.append(block)
                n = len(collected)
                if n == calib:
                    threshold = max(s.min_threshold, float(np.median([rms(b) for b in collected])) * 3.0)
                if n <= calib:
                    continue
                loud = rms(block) > threshold
                if not started:
                    started = loud
                    if not started and n > calib + timeout_blocks:
                        return None
                    continue
                quiet = 0 if loud else quiet + 1
                if quiet >= silence_blocks:
                    break
        return cut_speech(collected, s)

    def transcribe(self, audio: np.ndarray) -> str:
        self.load()
        language = config.WHISPER_LANGUAGE or None
        segments, _info = self._model.transcribe(audio, language=language, beam_size=1, vad_filter=True)
        return " ".join(seg.text.strip() for seg in segments).strip()

    def listen(self) -> str:
        """Record one utterance and return the text (empty if nothing was heard)."""
        audio = self.record()
        if audio is None:
            return ""
        return self.transcribe(audio)
