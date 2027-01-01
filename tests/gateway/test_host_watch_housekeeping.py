"""The gateway housekeeping thread records a host-watch sample each minute (due-gated) so host
changes reach the next turn as a one-shot note and ``eva host`` shows recent changes."""

from __future__ import annotations

from types import SimpleNamespace

import gateway.run as gateway_run
from hermes_cli import host_watch
from hermes_platform.host import vitals

_GIB = 2**30


class _Ticks:
    """Stop event that lets the housekeeping loop run exactly ``n`` ticks with no sleeping."""

    def __init__(self, n: int):
        self.n, self.left = 0, n

    def is_set(self):
        return self.n >= self.left

    def wait(self, timeout=None):
        self.n += 1
        return True


def _reading() -> vitals.HostVitals:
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
    )


def test_housekeeping_records_a_host_watch_sample(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(host_watch.vitals, "read_host_vitals", lambda paths: _reading())
    monkeypatch.setattr(host_watch.telemetry, "boot_time", lambda: 1_700_000_000.0)
    monkeypatch.setattr(
        host_watch.telemetry, "network_interfaces", lambda: {"interfaces": {}, "totals": None}
    )

    gateway_run._start_gateway_housekeeping(
        _Ticks(1), interval=0, runner=SimpleNamespace(config=SimpleNamespace(multiplex_profiles=False))
    )

    state = host_watch.load_state()
    assert state["at"] > 0
    assert state["sample"]["memory_percent"] == 50.0
    assert state["sample"]["boot_time"] == 1_700_000_000.0
    assert state["events"] == []
    assert host_watch.watch_path().is_relative_to(tmp_path)
