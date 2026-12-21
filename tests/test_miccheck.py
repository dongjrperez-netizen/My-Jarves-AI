import numpy as np

from jarvis.miccheck import (
    clap_peaks, score_peaks, suggest_clap_level, suggest_gain, suggest_threshold, update_env,
)
from jarvis.voice.wakeword import apply_gain
from tests.test_clap import clap, silence


def test_quiet_mic_gets_a_boost():
    t = np.arange(16000) / 16000
    quiet_speech = (0.05 * np.sin(2 * np.pi * 200 * t) * 32767).astype(np.int16)
    assert suggest_gain(quiet_speech) == 6.0
    loud_speech = (0.5 * np.sin(2 * np.pi * 200 * t) * 32767).astype(np.int16)
    assert suggest_gain(loud_speech) == 1.0


def test_apply_gain_clips_instead_of_wrapping():
    out = apply_gain(np.array([20000, -20000, 100], dtype=np.int16), 3.0)
    assert out.tolist() == [32767, -32768, 300]


def test_threshold_from_three_tries():
    scores = [0, 0.02, 0.6, 0.7, 0.1, 0, 0, 0.3, 0.45, 0, 0, 0.5, 0]
    peaks = score_peaks(scores)
    assert peaks == [0.7, 0.5, 0.45]
    assert suggest_threshold(peaks) == 0.32  # 70% of the weakest try
    assert suggest_threshold([0.05]) is None  # never really recognised


def test_clap_level_from_real_claps():
    audio = np.concatenate([silence(0.5), clap(0.3), silence(0.35), clap(0.3), silence(0.8),
                            clap(0.3), silence(0.35), clap(0.3), silence(0.6)])
    peaks = clap_peaks((audio * 32767).astype(np.int16))
    assert len(peaks) == 4
    level = suggest_clap_level(peaks)
    assert 0.05 <= level <= 0.2


def test_update_env_replaces_and_adds(tmp_path):
    env = tmp_path / ".env"
    env.write_text("ANTHROPIC_API_KEY=\nJARVIS_WAKE_THRESHOLD=0.5\n", encoding="utf-8")
    update_env(env, {"JARVIS_WAKE_THRESHOLD": "0.3", "JARVIS_MIC_GAIN": "2.5"})
    assert env.read_text(encoding="utf-8") == "ANTHROPIC_API_KEY=\nJARVIS_WAKE_THRESHOLD=0.3\nJARVIS_MIC_GAIN=2.5\n"
