import numpy as np

from jarvis.voice.clap import ClapDetector

RATE = 16_000
rng = np.random.default_rng(1)


def silence(seconds, level=0.003):
    return rng.normal(0, level, int(RATE * seconds)).astype(np.float32)


def clap(peak=0.7):
    """A hand clap: a burst of noise that dies away in about 30 ms."""
    n = int(RATE * 0.06)
    env = np.exp(-np.arange(n) / (RATE * 0.008))
    return (rng.normal(0, 1, n) * env * peak / 2.5).clip(-1, 1).astype(np.float32)


def speech(seconds=0.8, level=0.4):
    """Talking or music: loud for a long time, with a sudden start."""
    t = np.arange(int(RATE * seconds)) / RATE
    return (level * np.sin(2 * np.pi * 180 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 4 * t))).astype(np.float32)


def run(*parts, claps=2):
    detector = ClapDetector(RATE, claps=claps)
    audio = np.concatenate([silence(0.5), *parts, silence(0.6)])
    hits = 0
    for i in range(0, len(audio), 1280):  # 80 ms chunks, like the microphone stream
        hits += detector.feed((audio[i : i + 1280] * 32767).astype(np.int16))
    return hits


def test_double_clap_wakes():
    assert run(clap(), silence(0.35), clap()) == 1


def test_one_clap_is_not_enough_by_default():
    assert run(clap()) == 0


def test_single_clap_mode():
    assert run(clap(), claps=1) == 1


def test_claps_too_far_apart_do_not_count():
    assert run(clap(), silence(1.6), clap()) == 0


def test_talking_and_music_do_not_wake():
    assert run(speech(), silence(0.3), speech()) == 0


def test_quiet_taps_are_ignored():
    assert run(clap(peak=0.08), silence(0.35), clap(peak=0.08)) == 0


def test_wake_word_wakes_on_double_clap_without_the_voice_model(monkeypatch):
    from jarvis import config
    from jarvis.voice import wakeword

    monkeypatch.setattr(config, "CLAP_MODE", "double")
    wake = wakeword.WakeWord()  # model not loaded: claps only
    audio = np.concatenate([silence(0.5), clap(), silence(0.35), clap(), silence(0.6)])
    scores = [wake.check((audio[i : i + 1280] * 32767).astype(np.int16)) for i in range(0, len(audio), 1280)]
    assert max(scores) == 1.0


def test_clap_off(monkeypatch):
    from jarvis import config
    from jarvis.voice import wakeword

    monkeypatch.setattr(config, "CLAP_MODE", "off")
    assert wakeword.WakeWord().clap is None
