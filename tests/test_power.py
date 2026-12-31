import subprocess

from partialdata import power
from partialdata.power import parse


def test_parse_reads_timestamp_and_watts():
    text = '"PowerTelemetryData" = {"SystemLoad"=25846}\n "UpdateTime" = 1798709844'
    assert parse(text) == (1798709844, 25.846)


def test_parse_returns_none_without_a_sensor():
    assert parse("no battery here") is None


def test_failed_reading_is_skipped_not_fatal(monkeypatch):
    def hang(*_, **__):
        raise subprocess.TimeoutExpired("ioreg", 10)
    monkeypatch.setattr(power.subprocess, "run", hang)
    assert power.read() is None


def test_logger_writes_each_sensor_update_once(monkeypatch, tmp_path):
    samples = iter([(1, 20.0), (1, 20.0), None, (2, 30.0)])
    clock = iter(range(100))
    monkeypatch.setattr(power, "read", lambda: next(samples))
    monkeypatch.setattr(power.time, "sleep", lambda _: None)
    monkeypatch.setattr(power.time, "time", lambda: next(clock))
    out = tmp_path / "power.csv"
    power.log(out, "idle", seconds=5)
    assert out.read_text().splitlines() == ["sensor_time,watts,label", "1,20.000,idle", "2,30.000,idle"]
