"""Detect hand claps in the microphone stream, so a (double) clap can wake Jarvis.

A clap is a sudden, loud, very short sound. The detector watches 10 ms slices of audio:
- a slice much louder than the room noise and than the slice before it starts a possible clap;
- if the sound is still loud 120-250 ms later, it was speech, music or a bang that lingers, not a clap;
- with `claps=2`, two claps between 0.12 s and 1.0 s apart count as a double clap.
"""

from __future__ import annotations

import numpy as np

SLICE = 160  # 10 ms at 16 kHz


class ClapDetector:
    def __init__(self, sample_rate: int = 16_000, claps: int = 2, min_level: float = 0.15) -> None:
        self.rate = sample_rate
        self.claps_needed = claps
        self.min_level = min_level  # peak level (0-1) a clap must reach; lower = more sensitive
        self.reset()

    def reset(self) -> None:
        self._t = 0  # samples seen
        self._noise = 0.01
        self._prev_rms = 0.0
        self._pending: tuple[float, float, float] | None = None  # (time, rms, peak) of a possible clap
        self.heard_peaks: list[float] = []  # peak level of every clap heard, for the mic test
        self._pending_sustained = False
        self._refractory_until = 0.0
        self._claps: list[float] = []

    def feed(self, chunk: np.ndarray) -> bool:
        """Feed audio (int16 or float in -1..1). Returns True when the clap pattern is heard."""
        audio = chunk.astype(np.float32)
        if chunk.dtype == np.int16:
            audio /= 32768.0
        heard = False
        for start in range(0, len(audio) - SLICE + 1, SLICE):
            if self._step(audio[start : start + SLICE]):
                heard = True
        return heard

    def _step(self, piece: np.ndarray) -> bool:
        now = self._t / self.rate
        self._t += len(piece)
        rms = float(np.sqrt(np.mean(piece * piece)))
        peak = float(np.max(np.abs(piece)))
        triggered = False

        if self._pending is not None:
            onset, onset_rms, onset_peak = self._pending
            age = now - onset
            if 0.12 <= age <= 0.25 and rms > onset_rms * 0.3:
                self._pending_sustained = True
            if age > 0.25:
                if not self._pending_sustained:
                    self.heard_peaks.append(onset_peak)
                    triggered = self._add_clap(onset)
                self._pending = None
                self._pending_sustained = False

        loud = peak >= self.min_level and rms > self._noise * 6
        sharp = rms > self._prev_rms * 3
        if loud and sharp and self._pending is None and now >= self._refractory_until:
            self._pending = (now, rms, peak)
            self._refractory_until = now + 0.12
        if not loud:
            self._noise = max(0.002, 0.97 * self._noise + 0.03 * rms)
        self._prev_rms = rms
        return triggered

    def _add_clap(self, when: float) -> bool:
        self._claps = [t for t in self._claps if when - t <= 1.0]
        if self._claps and when - self._claps[-1] < 0.12:
            return False
        self._claps.append(when)
        if len(self._claps) >= self.claps_needed:
            self._claps.clear()
            return True
        return False
