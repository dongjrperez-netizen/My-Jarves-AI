import json

from jarvis import config
from jarvis.tools import clock, memory, reports, system


def test_datetime():
    assert "," in clock.get_datetime.call({})


def test_system_report():
    data = json.loads(system.get_system_report.call({}))
    assert "cpu_percent" in data and "memory" in data


def test_memory_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", tmp_path / "memory.json")
    assert memory.remember.call({"fact": "Likes black coffee"}) == "Remembered."
    assert "black coffee" in memory.recall.call({})
    assert memory.forget.call({"fact": "coffee"}).startswith("Forgot 1")
    assert memory.recall.call({}) == "Nothing saved yet."


def test_save_report(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)
    msg = reports.save_report.call({"title": "PC health", "content": "All good."})
    files = list(tmp_path.glob("*.md"))
    assert len(files) == 1 and "pc-health" in files[0].name and str(files[0]) in msg
