"""Mic test: measure your room, your "Hey Jarvis" and your claps, then pick the best settings.

Run it with mic-test.bat (or `python -m jarvis --mic-test`)."""

from __future__ import annotations

import re
import statistics
import time
from pathlib import Path

import numpy as np
from rich.console import Console

from jarvis import config
from jarvis.voice.clap import ClapDetector
from jarvis.voice.wakeword import CHUNK, SAMPLE_RATE, apply_gain

console = Console()


# ----- analysis (no microphone needed, so it can be tested) -----
def suggest_gain(speech: np.ndarray) -> float:
    """How much to boost the mic so normal speech peaks around 30% of full scale."""
    peak = float(np.percentile(np.abs(speech.astype(np.float32)), 99.5)) / 32768
    if peak <= 0 or peak >= 0.2:
        return 1.0
    return round(min(6.0, max(1.0, 0.3 / peak)), 1)


def score_peaks(scores: list[float], floor: float = 0.05) -> list[float]:
    """The highest score of each separate moment the model reacted (one per "Hey Jarvis")."""
    peaks, current = [], 0.0
    for s in scores:
        if s > floor:
            current = max(current, s)
        elif current:
            peaks.append(current)
            current = 0.0
    if current:
        peaks.append(current)
    return sorted(peaks, reverse=True)


def suggest_threshold(peaks: list[float]) -> float | None:
    """A threshold that catches all three tries with room to spare. None = never recognised."""
    if not peaks or peaks[0] < 0.1:
        return None
    third = peaks[min(2, len(peaks) - 1)]
    return round(min(0.5, max(0.15, third * 0.7)), 2)


def clap_peaks(audio: np.ndarray) -> list[float]:
    detector = ClapDetector(SAMPLE_RATE, claps=1, min_level=0.01)
    for i in range(0, len(audio), CHUNK):
        detector.feed(audio[i : i + CHUNK])
    return detector.heard_peaks


def suggest_clap_level(peaks: list[float]) -> float | None:
    """Half of a typical clap's loudness, so softer claps still count. None = no claps heard."""
    if len(peaks) < 2:
        return None
    return round(min(0.4, max(0.03, statistics.median(peaks) * 0.5)), 2)


def update_env(path: Path, values: dict[str, str]) -> None:
    """Set KEY=value lines in .env, replacing existing ones and adding missing ones."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    for key, value in values.items():
        line = f"{key}={value}"
        pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
        if pattern.search(text):
            text = pattern.sub(line, text)
        else:
            text = text.rstrip("\n") + ("\n" if text else "") + line + "\n"
    path.write_text(text, encoding="utf-8")


# ----- the interactive test -----
def _record(seconds: float, title: str, instruction: str) -> np.ndarray:
    import sounddevice as sd

    console.print(f"\n[bold cyan]{title}[/]  {instruction}")
    for n in (3, 2, 1):
        console.print(f"  starting in {n}…", end="\r")
        time.sleep(1)
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="int16")
    start = time.monotonic()
    while (left := seconds - (time.monotonic() - start)) > 0:
        console.print(f"  [green]● recording[/] {left:4.1f}s ", end="\r")
        time.sleep(0.1)
    sd.wait()
    console.print("  [green]✓ done[/]               ")
    return audio[:, 0]


def run_mic_test() -> None:
    import sounddevice as sd

    from jarvis.voice.wakeword import WakeWord

    console.print("[bold cyan]JARVIS mic test[/]")
    console.print(f"[dim]Microphone: {sd.query_devices(kind='input')['name']}[/]")
    console.print("[dim]Close Jarvis first, sit where you normally sit, and follow the steps.[/]")
    wake = WakeWord()
    with console.status("loading the wake word…"):
        wake.load()

    quiet = _record(3, "Step 1 of 3:", "Stay quiet.")
    speech = _record(9, "Step 2 of 3:", 'Say "Hey Jarvis" 3 times, at normal volume, with a pause between.')
    claps = _record(9, "Step 3 of 3:", "Clap twice (clap-clap), wait, and do it 3 times.")

    noise = float(np.sqrt(np.mean((quiet.astype(np.float32) / 32768) ** 2)))
    gain = suggest_gain(speech)
    boosted = apply_gain(speech, gain)
    if wake._model is not None:
        wake._model.reset()
        scores = [wake.score(boosted[i : i + CHUNK]) for i in range(0, len(boosted) - CHUNK + 1, CHUNK)]
    else:
        scores = []
    peaks = score_peaks(scores)
    threshold = suggest_threshold(peaks)
    cpeaks = clap_peaks(apply_gain(claps, gain))
    clap_level = suggest_clap_level(cpeaks)

    console.print("\n[bold]Results[/]")
    console.print(f"  Room noise: {noise:.4f} " + ("[yellow](noisy)[/]" if noise > 0.02 else "[green](fine)[/]"))
    console.print(f"  Mic boost:  {gain}x " + ("[yellow](your mic is quiet)[/]" if gain > 1 else "[green](loud enough)[/]"))
    if threshold is None:
        console.print('  "Hey Jarvis": [red]not recognised[/]. Say it clearly ("hey JAR-vis"), a bit closer to the laptop.')
    else:
        console.print(f'  "Hey Jarvis": heard {len(peaks)} time(s), best scores {", ".join(f"{p:.2f}" for p in peaks[:3])}')
    if clap_level is None:
        console.print("  Claps: [red]not heard[/]. Your mic may filter claps out; see the README tip about Voice Clarity.")
    else:
        console.print(f"  Claps: heard {len(cpeaks)}, loudness {', '.join(f'{p:.2f}' for p in cpeaks[:6])}")

    values = {"JARVIS_MIC_GAIN": str(gain)}
    if threshold is not None:
        values["JARVIS_WAKE_THRESHOLD"] = str(threshold)
    if clap_level is not None:
        values["JARVIS_CLAP_LEVEL"] = str(clap_level)
    console.print("\n[bold]Suggested settings[/]")
    for key, value in values.items():
        console.print(f"  {key}={value}")
    answer = console.input("\nSave these to .env? [Y/n] ").strip().lower()
    if answer in ("", "y", "yes"):
        update_env(config.PROJECT_DIR / ".env", values)
        console.print("[green]Saved.[/] Close and reopen Jarvis to use them.")
    else:
        console.print("Nothing saved.")
