"""Live readings, backpressure and state handoff from the independent watch worker."""
import json
import socket
import threading
from types import SimpleNamespace

import pytest

from hermes_cli.body import live


def test_sustained_pressure_survives_unknown_samples_and_needs_measured_recovery():
    tracker = live.Tracker(100)
    def read(half, cpu):
        return tracker.observe(half / 2, 200000 + half * 500, cpu, 40)
    for tick in [*range(8), *range(15, 25)]:
        assert not read(tick, 99)["crossings"]
    hot = read(25, 99)
    assert hot["active"] == ["cpu"] and hot["crossings"] == ["cpu"]
    assert read(26, 99)["crossings"] == []
    for tick in range(27, 39):
        assert read(tick, 20)["active"] == ["cpu"]
    assert read(39, None)["active"] == ["cpu"]
    for tick in range(40, 60):
        assert read(tick, 30)["active"] == ["cpu"]
    cool = read(60, 30)
    assert cool["active"] == [] and cool["crossings"] == ["cpu"]
    assert cool["peak_cpu_pct"] == 99 and cool["gaps"] == 1
    assert len(cool["events"]) == 2
    state = {}
    assert len(live.notices(state, cool)) == 2
    assert not live.notices(state, cool)


@pytest.mark.platforms("posix")
def test_private_live_channel_delivers_numeric_readings_and_refuses_a_second_writer(tmp_path):
    with live.channel(tmp_path) as publish:
        path = tmp_path / "watch.sock"
        with pytest.raises(BlockingIOError), live.channel(tmp_path):
            pytest.fail("a second publisher took over")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(4)
            client.connect(str(path))
            row = live.Tracker(100).observe(1, 200000, 75, 70)
            publish(row)
            assert json.loads(client.recv(4096))["cpu_pct"] == 75
    assert not path.exists()


@pytest.mark.platforms("posix")
def test_slow_heartbeat_does_not_stop_the_live_stream(tmp_path, monkeypatch):
    writing, release = threading.Event(), threading.Event()
    write = live.atomic_json_write

    def blocked(*args, **kwargs):
        writing.set()
        assert release.wait(12)
        write(*args, **kwargs)

    monkeypatch.setattr(live, "atomic_json_write", blocked)
    monkeypatch.setattr(live.vitals, "cpu_percent", lambda _: 32)
    monkeypatch.setattr(live.vitals, "memory", lambda: SimpleNamespace(percent_used=45))
    marker = tmp_path / "enabled"
    marker.touch()
    worker = threading.Thread(target=live._run, args=(tmp_path, 100, marker), daemon=True)
    worker.start()
    try:
        assert writing.wait(5)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(4)
            client.connect(str(tmp_path / "watch.sock"))
            with client.makefile("rb") as stream:
                first, second = (json.loads(stream.readline()) for _ in range(2))
                assert second["window_samples"] > first["window_samples"] >= 2
                assert second["cpu_pct"] == 32 and second["memory_pct"] == 45
    finally:
        marker.unlink()
        release.set()
        worker.join(5)
    assert not worker.is_alive()
    assert json.loads((tmp_path / "watch.json").read_bytes())["boot"] == 100


@pytest.mark.platforms("posix")
def test_recording_catches_up_to_the_newest_heartbeat_with_both_crossings(tmp_path, monkeypatch):
    writing, release = threading.Event(), threading.Event()
    write = live.atomic_json_write
    writes = []

    def stalled_first_write(path, row, **kwargs):
        writes.append(row["at_ms"])
        if len(writes) == 1:
            writing.set()
            assert release.wait(10)
            raise OSError("storage temporarily unavailable")
        write(path, row, **kwargs)

    monkeypatch.setattr(live, "atomic_json_write", stalled_first_write)
    tracker = live.Tracker(100)
    with live._Recorder(tmp_path) as recorder:
        try:
            for i in range(60):
                row = tracker.observe(i / 2, 200000 + i * 500, 98 if i <= 10 else 20, 45)
                if row["crossings"] or i > 40:
                    recorder.submit(row)
                if i == 10:
                    assert writing.wait(5)
        finally:
            release.set()
    assert writes == [205000, 229500]
    saved = json.loads((tmp_path / "watch.json").read_bytes())
    assert saved["at_ms"] == writes[-1] and saved["active"] == []
    journal = (tmp_path / "journal.md").read_text()
    assert journal.count("Live alert cpu") == journal.count("Live recovery cpu") == 1


def test_stale_or_previous_boot_live_data_cannot_pass_as_current(tmp_path):
    tracker = live.Tracker(10)
    row = tracker.observe(1, 100000, 61, 44)
    (tmp_path / "watch.json").write_text(json.dumps(row))
    assert live.read(tmp_path, 10, 135)["status"] == "fresh"
    assert live.read(tmp_path, 10, 190)["status"] == "stale"
    assert live.read(tmp_path, 15, 135)["status"] == "stale"
    assert live.read(tmp_path, 10, 91)["status"] == "stale"
    (tmp_path / "watch.json").write_text('{"')
    assert live.read(tmp_path, 10, 120)["status"] == "unavailable"


@pytest.mark.platforms("posix")
def test_push_crossing_with_installed_inbox_policy_and_share_sampler_cooldown(tmp_path, monkeypatch):
    from hermes_cli.body import alerts, store
    from hermes_platform.host.netbsd import appliance

    folder = tmp_path / "body"
    folder.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    store.save(folder, {"last": {"boot": 100, "at": 150}})
    tracker = live.Tracker(100)
    for i in range(11):
        row = tracker.observe(i / 2, 200000 + 500 * i, 99, 96)
    called = []
    monkeypatch.setattr(alerts, "enqueue", lambda changes: called.append(changes) or "job-1")
    monkeypatch.setattr(appliance, "inbox_enabled", lambda: False)
    live.handoff(folder, row)
    assert not called
    monkeypatch.setattr(appliance, "inbox_enabled", lambda: True)
    with store.exclusive(folder):
        live.handoff(folder, row)
    assert not called
    live.handoff(folder, row)
    assert len(called) == 1 and len(called[0]) == 2
    state = store.load(folder)
    assert state["last"]["at"] == 150 and state["delivery"]["job"] == "job-1"
    assert not live.notices(state, row)
    assert not alerts.notify(state, 240, ["Follow-up"])
    assert state["pending"] == ["Follow-up"]
