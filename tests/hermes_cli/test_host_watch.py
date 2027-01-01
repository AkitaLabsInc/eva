"""Behaviour tests for ``hermes_cli.host_watch``: diff rules, state, logs and the one-shot turn note."""

from __future__ import annotations

import types

import pytest

from hermes_cli import host_watch
from hermes_platform.host import observability, vitals

_GIB = 2**30


def _reading(**overrides) -> vitals.HostVitals:
    base = dict(
        hostname="lab-box",
        uptime_seconds=1000.0,
        load_average=(0.5, 0.5, 0.5),
        cpu_count=8,
        cpu_percent=10.0,
        memory=vitals.MemoryReading(
            total_bytes=16 * _GIB,
            available_bytes=8 * _GIB,
            percent_used=50.0,
            swap_total_bytes=8 * _GIB,
            swap_percent_used=10.0,
        ),
        disks=(
            vitals.DiskReading(path="/home", total_bytes=100 * _GIB, free_bytes=50 * _GIB, percent_used=50.0),
        ),
        battery=vitals.BatteryReading(available=True, percent=80, plugged=False),
        temperature_c=40.0,
        network=vitals.NetworkReading(),
        processes=100,
        is_root=False,
        warnings=(),
    )
    base.update(overrides)
    return vitals.HostVitals(**base)


def _sample(**overrides) -> dict:
    base = {
        "boot_time": 1_700_000_000.0,
        "cpu_percent": 10.0,
        "load_average": [0.5, 0.5, 0.5],
        "load_per_core": 0.06,
        "memory_percent": 50.0,
        "swap_percent": 10.0,
        "temperature_c": 40.0,
        "battery_percent": 80,
        "battery_plugged": False,
        "disks": {"/home": {"percent_used": 50.0, "free_bytes": 50 * _GIB}},
        "interfaces": {"eth0": True},
        "processes": 100,
        "warnings": [],
    }
    base.update(overrides)
    return base


def _freeze_time(monkeypatch, clock: list[float]) -> None:
    monkeypatch.setattr(host_watch, "time", types.SimpleNamespace(time=lambda: clock[0]))


def _pin_host(monkeypatch, reading: vitals.HostVitals, *, boot=1_700_000_000.0, interfaces=None):
    monkeypatch.setattr(host_watch.vitals, "read_host_vitals", lambda paths: reading)
    monkeypatch.setattr(host_watch.telemetry, "boot_time", lambda: boot)
    monkeypatch.setattr(
        host_watch.telemetry,
        "network_interfaces",
        lambda: {"interfaces": interfaces if interfaces is not None else {"eth0": {"isup": True}}, "totals": None},
    )


def _host_evidence(**overrides) -> observability.HostEvidence:
    base = dict(
        sources=(observability.EvidenceSource(name="journalctl", status="ok"),),
        kernel_lines=("kernel: eth0 link up",),
        system_error_lines=("-- No entries --", "service foo failed"),
        auth_lines=(),
        failed_services=(),
        firewall=observability.FirewallStatus(state="active", tool="ufw"),
        updates=observability.UpdateState(detail="up to date"),
    )
    base.update(overrides)
    return observability.HostEvidence(**base)


# --- diff rules -----------------------------------------------------------------------


def test_diff_samples_reports_every_change_kind():
    previous = _sample(
        warnings=["Disk / is 95% full."],
        battery_percent=80,
        battery_plugged=False,
    )
    current = _sample(
        warnings=["Memory pressure: 95% used."],
        boot_time=1_700_000_060.0,
        memory_percent=70.0,
        swap_percent=30.0,
        temperature_c=60.0,
        disks={"/home": {"percent_used": 60.0, "free_bytes": 40 * _GIB}},
        battery_percent=50,
        battery_plugged=True,
        interfaces={"eth0": False},
    )

    events = host_watch.diff_samples(previous, current, at=1_700_000_100)

    kinds = [event["kind"] for event in events]
    texts = [event["text"] for event in events]
    assert set(kinds) == {"warning", "reboot", "memory", "temperature", "disk", "battery", "network"}
    assert all(event["at"] == 1_700_000_100 for event in events)
    assert "Warning opened: Memory pressure: 95% used." in texts
    assert "Warning cleared: Disk / is 95% full." in texts
    assert "Host rebooted (boot time 2023-11-14T22:14:20+00:00)." in texts
    assert "Memory use 50% -> 70% (+20 pp)." in texts
    assert "Swap use 10% -> 30% (+20 pp)." in texts
    assert "Temperature 40 C -> 60 C (+20 C)." in texts
    assert "Disk /home: 50% -> 60% (+10 pp)." in texts
    assert "Battery 80% -> 50% (-30 pp)." in texts
    assert "Battery: plugged in." in texts
    assert "Interface eth0 went down." in texts


def test_diff_samples_ignores_small_or_missing_changes():
    previous = _sample()
    current = _sample(
        memory_percent=55.0,
        swap_percent=15.0,
        temperature_c=45.0,
        disks={"/home": {"percent_used": 54.0, "free_bytes": 46 * _GIB}},
        battery_percent=75,
        boot_time=1_700_000_003.0,
        interfaces={"eth0": True},
    )

    assert host_watch.diff_samples(previous, current, at=1) == []


def test_diff_samples_handles_missing_sections():
    assert host_watch.diff_samples({}, _sample(), at=1) == []
    assert host_watch.diff_samples(_sample(disks=None, interfaces=None), _sample(), at=1) == []


def test_diff_samples_reports_interface_came_up():
    events = host_watch.diff_samples(
        _sample(interfaces={"eth0": False}), _sample(interfaces={"eth0": True}), at=5
    )
    assert [event["text"] for event in events] == ["Interface eth0 came up."]


def test_diff_samples_reports_battery_unplugged():
    events = host_watch.diff_samples(
        _sample(battery_plugged=True), _sample(battery_plugged=False), at=5
    )
    assert [event["text"] for event in events] == ["Battery: running on battery power."]


# --- log collection and diffs ---------------------------------------------------------


def test_collect_logs_filters_empty_sentinel_and_summarizes(monkeypatch):
    monkeypatch.setattr(
        observability, "collect_host_evidence", lambda since_hours=1.0: _host_evidence()
    )

    logs = host_watch.collect_logs(since_hours=2.0, limit=5)

    assert logs["window_hours"] == 2.0
    assert logs["sources"] == [{"name": "journalctl", "status": "ok", "detail": ""}]
    assert logs["counts"] == {"kernel": 1, "errors": 1, "auth": 0, "failed_services": 0}
    assert logs["kernel_lines"] == ["kernel: eth0 link up"]
    assert logs["error_lines"] == ["service foo failed"]
    assert logs["auth_lines"] == []
    assert logs["failed_services"] == []
    assert logs["firewall"] == {"state": "active", "tool": "ufw", "detail": ""}
    assert logs["updates"]["detail"] == "up to date" and logs["updates"]["reboot_required"] is False


def test_collect_logs_bounds_lines_to_limit(monkeypatch):
    lines = tuple(f"error {index}" for index in range(10))
    monkeypatch.setattr(
        observability,
        "collect_host_evidence",
        lambda since_hours=1.0: _host_evidence(system_error_lines=lines),
    )

    logs = host_watch.collect_logs(limit=3)

    assert logs["counts"]["errors"] == 10
    assert logs["error_lines"] == ["error 7", "error 8", "error 9"]


def test_diff_logs_reports_service_failures_recoveries_and_growth():
    previous = {"failed_services": ["old.service"], "error_count": 2, "kernel_count": 1, "window_hours": 1.0}
    current = {"failed_services": ["nginx.service"], "error_count": 5, "kernel_count": 1, "window_hours": 1.0}

    events = host_watch.diff_logs(previous, current, at=10)

    assert [event["text"] for event in events] == [
        "Service failed: nginx.service.",
        "Service recovered: old.service.",
        "System error log: 2 -> 5 line(s) in the last 1.0h (+3).",
    ]
    assert all(event["at"] == 10 for event in events)


def test_diff_logs_baseline_reports_nothing():
    current = {"failed_services": ["nginx.service"], "error_count": 5, "kernel_count": 1, "window_hours": 1.0}
    assert host_watch.diff_logs(None, current, at=10) == []
    assert host_watch.diff_logs(current, current, at=10) == []


# --- recording state ------------------------------------------------------------------


def test_record_sample_baseline_then_changes_and_persists(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _pin_host(monkeypatch, _reading())

    baseline = host_watch.record_sample(now=1000, disk_paths=())

    assert baseline["baseline"] is True and baseline["events"] == []
    assert baseline["sample"]["memory_percent"] == 50.0
    assert baseline["sample"]["disks"] == {"/home": {"percent_used": 50.0, "free_bytes": 50 * _GIB}}
    assert baseline["sample"]["interfaces"] == {"eth0": True}
    assert host_watch.load_state()["at"] == 1000

    _pin_host(
        monkeypatch,
        _reading(
            memory=vitals.MemoryReading(percent_used=80.0, swap_total_bytes=8 * _GIB, swap_percent_used=10.0),
            warnings=("Memory pressure: 80% used.",),
        ),
    )
    second = host_watch.record_sample(now=1060, disk_paths=())

    assert second["baseline"] is False
    texts = [event["text"] for event in second["events"]]
    assert "Memory use 50% -> 80% (+30 pp)." in texts
    assert "Warning opened: Memory pressure: 80% used." in texts
    state = host_watch.load_state()
    assert state["at"] == 1060 and state["active_warnings"] == ["Memory pressure: 80% used."]
    assert (tmp_path / "host" / "watch.json").stat().st_mode & 0o777 == 0o600


def test_record_sample_skips_within_min_interval(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(now=1000, disk_paths=())

    skipped = host_watch.record_sample(now=1010, min_interval=55, disk_paths=())

    assert skipped["skipped"] is True and skipped["events"] == [] and skipped["at"] == 1000
    assert host_watch.load_state()["at"] == 1000

    due = host_watch.record_sample(now=1060, min_interval=55, disk_paths=())
    assert due["skipped"] is False and due["at"] == 1060


def test_record_sample_refreshes_logs_and_diffs_failures(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _pin_host(monkeypatch, _reading())
    evidence = {"current": _host_evidence(failed_services=())}
    monkeypatch.setattr(
        observability, "collect_host_evidence", lambda since_hours=1.0: evidence["current"]
    )

    first = host_watch.record_sample(now=1000, include_logs=True, disk_paths=())

    assert first["logs"]["failed_services"] == []
    assert host_watch.load_state()["logs"]["failed_services"] == []

    evidence["current"] = _host_evidence(failed_services=("nginx.service",))
    second = host_watch.record_sample(now=1060, include_logs=True, disk_paths=())

    assert "Service failed: nginx.service." in [event["text"] for event in second["events"]]
    assert host_watch.load_state()["logs"]["failed_services"] == ["nginx.service"]


def test_record_sample_survives_log_collection_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    _pin_host(monkeypatch, _reading())

    def _boom(since_hours=1.0):
        raise RuntimeError("journal unavailable")

    monkeypatch.setattr(observability, "collect_host_evidence", _boom)

    result = host_watch.record_sample(now=1000, include_logs=True, disk_paths=())

    assert result["logs"] is None and result["baseline"] is True


# --- watch report ---------------------------------------------------------------------


def test_watch_report_unavailable_without_a_sample(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    assert host_watch.watch_report() == {
        "status": "unavailable", "at": None, "age_seconds": None,
        "active_warnings": [], "events": [], "logs": None,
    }


def test_watch_report_marks_fresh_and_stale(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())

    clock[0] = 1060.0
    fresh = host_watch.watch_report()
    assert fresh["status"] == "fresh" and fresh["age_seconds"] == 60 and fresh["at"] == 1000

    clock[0] = 1000.0 + host_watch.STALE_SECONDS + 1
    stale = host_watch.watch_report()
    assert stale["status"] == "stale"


def test_watch_report_returns_recorded_events_and_warnings(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    _pin_host(monkeypatch, _reading(warnings=("Disk / is 95% full.",)))
    host_watch.record_sample(disk_paths=())

    report = host_watch.watch_report()

    assert report["active_warnings"] == ["Disk / is 95% full."]
    assert [event["text"] for event in report["events"]] == ["Warning opened: Disk / is 95% full."]


# --- the one-shot turn note -----------------------------------------------------------


def test_turn_note_is_one_shot_per_session(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    _pin_host(monkeypatch, _reading(warnings=("Disk / is 95% full.",)))
    host_watch.record_sample(disk_paths=())

    note = host_watch.turn_note("session-a")

    assert note.startswith("[Host notice — 1 host change(s); run `eva host` or `eva host --json`")
    assert "- Warning opened: Disk / is 95% full." in note
    assert host_watch.turn_note("session-a") == ""
    assert "Warning opened: Disk / is 95% full." in host_watch.turn_note("session-b")
    assert host_watch.load_state()["notified"] == {"session-a": 1000, "session-b": 1000}


def test_turn_note_without_session_or_state_is_empty(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    assert host_watch.turn_note("session-a") == ""
    _freeze_time(monkeypatch, [1000.0])
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    assert host_watch.turn_note("") == ""


def test_turn_note_for_new_session_only_sees_the_last_day(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    clock[0] = 2000.0
    _pin_host(monkeypatch, _reading(warnings=("Old warning.",)))
    host_watch.record_sample(disk_paths=())
    clock[0] = 2000.0 + host_watch.RECENT_WINDOW_SECONDS + 100
    _pin_host(monkeypatch, _reading(warnings=("Old warning.", "Fresh warning.")))
    host_watch.record_sample(disk_paths=())

    note = host_watch.turn_note("new-session")

    assert "Fresh warning." in note and "Old warning." not in note


def test_turn_note_truncates_and_mentions_earlier_changes(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    for index in range(4):
        clock[0] = 1000.0 + (index + 1) * 10
        percent = 80.0 if index % 2 == 0 else 50.0
        _pin_host(
            monkeypatch,
            _reading(
                memory=vitals.MemoryReading(
                    percent_used=percent, swap_total_bytes=8 * _GIB, swap_percent_used=10.0
                )
            ),
        )
        host_watch.record_sample(disk_paths=())

    note = host_watch.turn_note("session-a", limit=2)

    assert "4 host change(s)" in note
    assert "Memory use 50% -> 80% (+30 pp)." in note
    assert "Memory use 80% -> 50% (-30 pp)." in note
    assert "(+2 earlier change(s) — see `eva host --json`)" in note


def test_turn_note_caps_tracked_sessions(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())
    host_watch.record_sample(disk_paths=())
    _pin_host(monkeypatch, _reading(warnings=("Disk / is 95% full.",)))
    host_watch.record_sample(disk_paths=())

    for index in range(host_watch.MAX_NOTIFIED_SESSIONS + 5):
        assert host_watch.turn_note(f"session-{index}")

    notified = host_watch.load_state()["notified"]
    assert len(notified) == host_watch.MAX_NOTIFIED_SESSIONS
    assert "session-0" not in notified


# --- gateway chore --------------------------------------------------------------------


def test_gateway_chore_is_due_gated(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    clock = [1000.0]
    _freeze_time(monkeypatch, clock)
    _pin_host(monkeypatch, _reading())

    host_watch.gateway_chore()
    assert host_watch.load_state()["at"] == 1000

    clock[0] = 1030.0
    _pin_host(monkeypatch, _reading(warnings=("Disk / is 95% full.",)))
    host_watch.gateway_chore()
    assert host_watch.load_state()["at"] == 1000

    clock[0] = 1000.0 + host_watch.DEFAULT_MIN_INTERVAL
    host_watch.gateway_chore()
    assert host_watch.load_state()["at"] == int(clock[0])


def test_default_disk_paths_are_unique(monkeypatch):
    monkeypatch.setattr(host_watch.os.path, "expanduser", lambda _path: "/home/tester")
    monkeypatch.setattr(host_watch.os, "getcwd", lambda: "/work")
    assert host_watch.default_disk_paths() == ("/home/tester", "/work")
