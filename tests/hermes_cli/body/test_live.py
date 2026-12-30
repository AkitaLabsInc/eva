"""Live readings, backpressure and state handoff from the independent watch worker."""
import json
import socket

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
