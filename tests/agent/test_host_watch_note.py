"""Host changes recorded by the host watcher reach the next turn behind the cached system prompt."""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from agent.turn_context import _merge_gateway_notes, consume_host_watch_note
from hermes_cli import host_watch
from hermes_platform.host import vitals

_GIB = 2**30


def _agent(session_id: str = "s1") -> SimpleNamespace:
    return SimpleNamespace(session_id=session_id)


def _reading(warnings=()) -> vitals.HostVitals:
    return vitals.HostVitals(
        hostname="lab-box",
        uptime_seconds=1000.0,
        load_average=(0.5, 0.5, 0.5),
        cpu_count=8,
        cpu_percent=10.0,
        memory=vitals.MemoryReading(total_bytes=16 * _GIB, available_bytes=8 * _GIB, percent_used=50.0),
        disks=(vitals.DiskReading(path="/home", total_bytes=100 * _GIB, free_bytes=50 * _GIB, percent_used=50.0),),
        battery=vitals.BatteryReading(),
        temperature_c=40.0,
        network=vitals.NetworkReading(),
        processes=100,
        is_root=False,
        warnings=tuple(warnings),
    )


def _record_host_change(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(host_watch.vitals, "read_host_vitals", lambda paths: _reading())
    monkeypatch.setattr(host_watch.telemetry, "boot_time", lambda: 1_700_000_000.0)
    monkeypatch.setattr(
        host_watch.telemetry, "network_interfaces", lambda: {"interfaces": {}, "totals": None}
    )
    stamp = int(time.time())
    host_watch.record_sample(now=stamp, disk_paths=())
    monkeypatch.setattr(
        host_watch.vitals, "read_host_vitals", lambda paths: _reading(("Disk / is 95% full.",))
    )
    host_watch.record_sample(now=stamp + 1, disk_paths=())


def test_consume_host_watch_note_requires_a_session_id(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(host_watch, "turn_note", lambda key: calls.append(key) or "note")

    assert consume_host_watch_note(_agent("")) == ""
    assert calls == []


def test_consume_host_watch_note_passes_the_session_key(monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(host_watch, "turn_note", lambda key: seen.append(key) or "note")

    assert consume_host_watch_note(_agent("session-9")) == "note"
    assert seen == ["session-9"]


@pytest.mark.parametrize("error", [OSError("unreadable"), ValueError("bad json")])
def test_consume_host_watch_note_degrades_on_unreadable_state(monkeypatch, error):
    def _boom(_key):
        raise error

    monkeypatch.setattr(host_watch, "turn_note", _boom)

    assert consume_host_watch_note(_agent()) == ""


def test_host_watch_note_rides_the_next_user_message_once(monkeypatch, tmp_path):
    _record_host_change(monkeypatch, tmp_path)
    agent = _agent("session-1")

    merged = _merge_gateway_notes(agent, [{"role": "user", "content": "hi"}], 0, "", "")

    assert "Host notice — 1 host change(s)" in merged
    assert "- Warning opened: Disk / is 95% full." in merged
    assert _merge_gateway_notes(agent, [{"role": "user", "content": "hi"}], 0, "", "") == ""
