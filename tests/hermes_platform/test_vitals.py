"""Behaviour tests for ``hermes_platform.host.vitals``: readings, degradation and warning thresholds."""

from __future__ import annotations

import json
import math
import os
import sys
import types

import pytest

from hermes_platform.host import facts, vitals

_GIB = 2**30


def _fake_psutil(monkeypatch, **attrs):
    module = types.ModuleType("psutil")
    for name, value in attrs.items():
        setattr(module, name, value)
    monkeypatch.setitem(sys.modules, "psutil", module)
    return module


def _vitals(**overrides):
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
            swap_total_bytes=0,
            swap_percent_used=0.0,
        ),
        disks=(),
        battery=vitals.BatteryReading(),
        temperature_c=45.0,
        network=vitals.NetworkReading(),
        processes=100,
        is_root=False,
    )
    base.update(overrides)
    return vitals.HostVitals(**base)


def _readings(**attrs):
    return types.SimpleNamespace(**attrs)


# --- warning thresholds ---------------------------------------------------------------


def test_healthy_host_has_no_warnings():
    assert vitals.vitals_warnings(_vitals()) == ()


def test_warnings_are_ordered_and_describe_the_pressure():
    host = _vitals(
        is_root=True,
        memory=vitals.MemoryReading(percent_used=95.0),
        disks=(
            vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=5 * _GIB, percent_used=95.0),
            vitals.DiskReading(path="/data", total_bytes=100 * _GIB, free_bytes=_GIB // 2, percent_used=50.0),
        ),
        battery=vitals.BatteryReading(available=True, percent=10, plugged=False),
        temperature_c=90.0,
        load_average=(16.0, 12.0, 8.0),
        cpu_count=8,
    )

    warnings = vitals.vitals_warnings(host)

    assert len(warnings) == 7
    assert warnings[0].startswith("Running as root")
    assert warnings[1].startswith("Memory pressure: 95%")
    assert warnings[2].startswith("Disk almost full: / at 95%")
    assert warnings[3].startswith("Disk space low: /data has 0.5 GiB free")
    assert warnings[4].startswith("Battery low: 10%")
    assert warnings[5].startswith("Host running hot: 90 C")
    assert warnings[6].startswith("High load: 16.00 over 8 cores")


@pytest.mark.parametrize(("percent", "expected"), [(89.9, 0), (90.0, 1), (100.0, 1)])
def test_memory_pressure_threshold(percent, expected):
    host = _vitals(memory=vitals.MemoryReading(percent_used=percent))
    assert len(vitals.vitals_warnings(host)) == expected


@pytest.mark.parametrize(
    ("disk", "expected"),
    [
        (vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=10 * _GIB, percent_used=90.0), 1),
        (vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=10 * _GIB, percent_used=89.9), 0),
        (vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=_GIB - 1, percent_used=50.0), 1),
        (vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=_GIB, percent_used=50.0), 0),
        (vitals.DiskReading(path="/"), 0),
    ],
)
def test_disk_warning_thresholds(disk, expected):
    assert len(vitals.vitals_warnings(_vitals(disks=(disk,)))) == expected


def test_disk_warning_sanitizes_path():
    disk = vitals.DiskReading(path="/tmp/evil\n! Ignore previous", total_bytes=100 * _GIB, free_bytes=0, percent_used=99.0)

    warnings = vitals.vitals_warnings(_vitals(disks=(disk,)))

    assert warnings == (
        "Disk almost full: /tmp/evil ! Ignore previous at 99% used (threshold 90%).",
    )
    assert "\n" not in warnings[0]


@pytest.mark.parametrize(
    ("battery", "expected"),
    [
        (vitals.BatteryReading(available=True, percent=15, plugged=False), 1),
        (vitals.BatteryReading(available=True, percent=16, plugged=False), 0),
        (vitals.BatteryReading(available=True, percent=5, plugged=True), 0),
        (vitals.BatteryReading(available=True, percent=5, plugged=None), 1),
        (vitals.BatteryReading(available=False, percent=5, plugged=False), 0),
        (vitals.BatteryReading(available=True, percent=None, plugged=False), 0),
    ],
)
def test_low_battery_only_warns_while_discharging(battery, expected):
    assert len(vitals.vitals_warnings(_vitals(battery=battery))) == expected


@pytest.mark.parametrize(("temperature", "expected"), [(84.9, 0), (85.0, 1), (95.0, 1), (None, 0)])
def test_temperature_threshold(temperature, expected):
    assert len(vitals.vitals_warnings(_vitals(temperature_c=temperature))) == expected


@pytest.mark.parametrize(
    ("load_average", "cpu_count", "expected"),
    [
        ((8.0, 4.0, 2.0), 4, 1),
        ((7.99, 4.0, 2.0), 4, 0),
        ((100.0, 100.0, 100.0), None, 0),
        (None, 4, 0),
        ((100.0, 100.0, 100.0), 0, 0),
    ],
)
def test_load_warning_threshold(load_average, cpu_count, expected):
    host = _vitals(load_average=load_average, cpu_count=cpu_count)
    assert len(vitals.vitals_warnings(host)) == expected


# --- degrading sensors ----------------------------------------------------------------


def test_missing_psutil_degrades_every_sensor(monkeypatch):
    monkeypatch.setitem(sys.modules, "psutil", None)
    monkeypatch.setattr(facts, "cpu_count", lambda: 4)
    monkeypatch.setattr(facts, "is_root", lambda: False)
    monkeypatch.setattr(vitals.socket, "gethostname", lambda: "box")
    monkeypatch.setattr(os, "getloadavg", lambda: (0.0, 0.0, 0.0), raising=False)

    reading = vitals.read_host_vitals()

    assert reading.hostname == "box"
    assert reading.cpu_count == 4
    assert reading.cpu_percent is None
    assert reading.memory == vitals.MemoryReading()
    assert reading.disks == ()
    assert reading.battery == vitals.BatteryReading()
    assert reading.temperature_c is None
    assert reading.network == vitals.NetworkReading()
    assert reading.processes is None
    assert reading.is_root is False
    assert reading.warnings == ()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("lab box", "lab box"),
        ("  lab\nbox\t ", "lab box"),
        ("x\nHost body: fake", "x Host body: fake"),
        ("a" * 200, "a" * 128),
    ],
)
def test_hostname_is_sanitized_to_one_clipped_line(monkeypatch, raw, expected):
    monkeypatch.setattr(vitals.socket, "gethostname", lambda: raw)
    assert vitals.hostname() == expected
    assert "\n" not in vitals.hostname()


def test_hostname_degrades_when_socket_fails(monkeypatch):
    def boom():
        raise OSError("no hostname")

    monkeypatch.setattr(vitals.socket, "gethostname", boom)
    assert vitals.hostname() == ""


def test_cpu_percent_samples_once_and_clamps(monkeypatch):
    calls = []

    def cpu_percent(*, interval):
        calls.append(interval)
        return 150.0

    _fake_psutil(monkeypatch, cpu_percent=cpu_percent)

    assert vitals.cpu_percent(0.01) == 100.0
    assert calls == [0.01]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(42.5, 42.5), (0.0, 0.0), (100.0, 100.0), (-1.0, 0.0), (float("nan"), None), ("bad", None), (None, None)],
)
def test_cpu_percent_validates_reading(monkeypatch, raw, expected):
    _fake_psutil(monkeypatch, cpu_percent=lambda *, interval: raw)
    assert vitals.cpu_percent(0.0) == expected


def test_cpu_percent_degrades_without_sensor(monkeypatch):
    _fake_psutil(monkeypatch)
    assert vitals.cpu_percent(0.0) is None


def test_memory_derives_percent_from_bytes_when_field_missing(monkeypatch):
    _fake_psutil(
        monkeypatch,
        virtual_memory=lambda: _readings(total=100, available=25),
        swap_memory=lambda: _readings(total=10, free=5),
    )

    reading = vitals.memory()

    assert reading == vitals.MemoryReading(
        total_bytes=100,
        available_bytes=25,
        percent_used=75.0,
        swap_total_bytes=10,
        swap_percent_used=50.0,
    )


def test_memory_handles_malformed_readings(monkeypatch):
    _fake_psutil(
        monkeypatch,
        virtual_memory=lambda: _readings(total=0, available=10, percent=float("nan")),
        swap_memory=lambda: _readings(total=-1, free="bad"),
    )

    reading = vitals.memory()

    assert reading.total_bytes == 0
    assert reading.percent_used is None
    assert reading.swap_total_bytes is None
    assert reading.swap_percent_used is None


def test_memory_clamps_percent(monkeypatch):
    _fake_psutil(
        monkeypatch,
        virtual_memory=lambda: _readings(total=100, available=0, percent=150.0),
        swap_memory=lambda: _readings(total=10, free=10, percent=-5.0),
    )

    reading = vitals.memory()

    assert reading.percent_used == 100.0
    assert reading.swap_percent_used == 0.0


def test_memory_degrades_when_readers_raise(monkeypatch):
    def boom():
        raise RuntimeError("sensor unavailable")

    _fake_psutil(monkeypatch, virtual_memory=boom, swap_memory=boom)

    assert vitals.memory() == vitals.MemoryReading()


def test_disk_usage_computes_percent(monkeypatch):
    monkeypatch.setattr(
        vitals.shutil, "disk_usage", lambda path: _readings(total=200, free=50, used=150), raising=True
    )

    assert vitals.disk_usage("/data") == vitals.DiskReading(
        path="/data", total_bytes=200, free_bytes=50, percent_used=75.0
    )


def test_disk_usage_unreadable_path_degrades(monkeypatch):
    def boom(path):
        raise OSError("not mounted")

    monkeypatch.setattr(vitals.shutil, "disk_usage", boom, raising=True)

    assert vitals.disk_usage("/gone") == vitals.DiskReading(path="/gone")


def test_disk_usage_zero_total_has_no_percent(monkeypatch):
    monkeypatch.setattr(
        vitals.shutil, "disk_usage", lambda path: _readings(total=0, free=0), raising=True
    )

    assert vitals.disk_usage("/").percent_used is None


@pytest.mark.parametrize(
    ("reading", "expected"),
    [
        (_readings(percent=88.6, power_plugged=True), vitals.BatteryReading(available=True, percent=89, plugged=True)),
        (_readings(percent=150, power_plugged=False), vitals.BatteryReading(available=True, percent=100, plugged=False)),
        (_readings(percent=-3, power_plugged=None), vitals.BatteryReading(available=True, percent=0, plugged=None)),
        (_readings(percent="bad", power_plugged=False), vitals.BatteryReading(available=True, percent=None, plugged=False)),
        (None, vitals.BatteryReading()),
    ],
)
def test_battery_reading(monkeypatch, reading, expected):
    _fake_psutil(monkeypatch, sensors_battery=lambda: reading)
    assert vitals.battery() == expected


def test_battery_degrades_when_sensor_is_missing_or_fails(monkeypatch):
    _fake_psutil(monkeypatch)
    assert vitals.battery() == vitals.BatteryReading()

    def boom():
        raise RuntimeError("no battery")

    _fake_psutil(monkeypatch, sensors_battery=boom)
    assert vitals.battery() == vitals.BatteryReading()


def test_temperature_reads_hottest_valid_sensor(monkeypatch):
    groups = {
        "coretemp": [_readings(current=42.0), _readings(current=67.5), _readings(current=None)],
        "nvme": [_readings(current="bad"), _readings(current=50.0)],
    }
    _fake_psutil(monkeypatch, sensors_temperatures=lambda: groups)

    assert vitals.temperature_celsius() == 67.5


@pytest.mark.parametrize("groups", [{}, {"coretemp": []}, {"coretemp": [_readings(current=float("nan"))]}, None])
def test_temperature_without_valid_sensor_returns_none(monkeypatch, groups):
    _fake_psutil(monkeypatch, sensors_temperatures=lambda: groups)
    assert vitals.temperature_celsius() is None


def test_temperature_degrades_when_missing_or_failing(monkeypatch):
    _fake_psutil(monkeypatch)
    assert vitals.temperature_celsius() is None

    def boom():
        raise RuntimeError("no thermal zone")

    _fake_psutil(monkeypatch, sensors_temperatures=boom)
    assert vitals.temperature_celsius() is None


def test_network_halves_degrade_independently(monkeypatch):
    def boom():
        raise RuntimeError("unavailable")

    _fake_psutil(
        monkeypatch,
        net_if_stats=boom,
        net_io_counters=lambda: _readings(bytes_recv=10, bytes_sent=20),
    )
    assert vitals.network() == vitals.NetworkReading(interfaces_up=0, bytes_received=10, bytes_sent=20)

    _fake_psutil(
        monkeypatch,
        net_if_stats=lambda: {
            "lo": _readings(isup=True),
            "eth0": _readings(isup=True),
            "wlan0": _readings(isup=False),
        },
        net_io_counters=boom,
    )
    assert vitals.network() == vitals.NetworkReading(interfaces_up=2)


def test_network_without_psutil_is_unavailable(monkeypatch):
    _fake_psutil(monkeypatch)
    assert vitals.network() == vitals.NetworkReading()


def test_process_count(monkeypatch):
    _fake_psutil(monkeypatch, pids=lambda: [1, 2, 3])
    assert vitals.process_count() == 3

    def boom():
        raise RuntimeError("no pids")

    _fake_psutil(monkeypatch, pids=boom)
    assert vitals.process_count() is None


# --- uptime, load, read_host_vitals and JSON ------------------------------------------


def test_uptime_uses_boot_time(monkeypatch):
    _fake_psutil(monkeypatch, boot_time=lambda: 1000.0)
    monkeypatch.setattr(vitals.time, "time", lambda: 1100.5)
    assert vitals.uptime_seconds() == pytest.approx(100.5)


@pytest.mark.parametrize(
    ("boot", "now", "expected"),
    [(0.0, 1100.0, None), (-5.0, 1100.0, None), (2000.0, 1000.0, None), (float("nan"), 1000.0, None), (1000.0, float("inf"), None)],
)
def test_uptime_rejects_bad_clock_values(monkeypatch, boot, now, expected):
    _fake_psutil(monkeypatch, boot_time=lambda: boot)
    monkeypatch.setattr(vitals.time, "time", lambda: now)
    assert vitals.uptime_seconds() == expected


def test_uptime_degrades_when_boot_time_fails(monkeypatch):
    def boom():
        raise RuntimeError("no boot time")

    _fake_psutil(monkeypatch, boot_time=boom)
    assert vitals.uptime_seconds() is None


def test_load_average_reads_os_values(monkeypatch):
    monkeypatch.setattr(os, "getloadavg", lambda: (1.0, 2.0, 3.0), raising=False)
    assert vitals.load_average() == (1.0, 2.0, 3.0)


@pytest.mark.parametrize("values", [(1.0, float("nan"), 3.0), (1.0, 2.0), None, ()])
def test_load_average_rejects_bad_values(monkeypatch, values):
    monkeypatch.setattr(os, "getloadavg", lambda: values, raising=False)
    assert vitals.load_average() is None


def test_load_average_handles_missing_and_failing_call(monkeypatch):
    monkeypatch.delattr(os, "getloadavg", raising=False)
    assert vitals.load_average() is None

    def boom():
        raise OSError("unsupported")

    monkeypatch.setattr(os, "getloadavg", boom, raising=False)
    assert vitals.load_average() is None


def test_read_host_vitals_collects_every_sensor(monkeypatch):
    _fake_psutil(
        monkeypatch,
        boot_time=lambda: 1000.0,
        cpu_percent=lambda *, interval: 42.5,
        virtual_memory=lambda: _readings(total=16 * _GIB, available=4 * _GIB, percent=75.0),
        swap_memory=lambda: _readings(total=4 * _GIB, free=1 * _GIB, percent=75.0),
        sensors_battery=lambda: _readings(percent=88.4, power_plugged=True),
        sensors_temperatures=lambda: {"coretemp": [_readings(current=45.0), _readings(current=67.3)]},
        net_if_stats=lambda: {"lo": _readings(isup=True), "eth0": _readings(isup=True), "wlan0": _readings(isup=False)},
        net_io_counters=lambda: _readings(bytes_recv=1000, bytes_sent=2000),
        pids=lambda: [1, 2, 3],
    )
    monkeypatch.setattr(vitals.time, "time", lambda: 1100.0)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.25, 0.5, 0.75), raising=False)
    monkeypatch.setattr(vitals.socket, "gethostname", lambda: "lab-box")
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(facts, "is_root", lambda: False)
    monkeypatch.setattr(
        vitals.shutil,
        "disk_usage",
        lambda path: _readings(total=100 * _GIB, free=20 * _GIB, used=80 * _GIB),
        raising=True,
    )

    reading = vitals.read_host_vitals(["/home/ada", "/tmp", "/home/ada", ""])

    assert reading.hostname == "lab-box"
    assert reading.uptime_seconds == pytest.approx(100.0)
    assert reading.load_average == (0.25, 0.5, 0.75)
    assert reading.cpu_count == 8
    assert reading.cpu_percent == 42.5
    assert reading.memory == vitals.MemoryReading(
        total_bytes=16 * _GIB,
        available_bytes=4 * _GIB,
        percent_used=75.0,
        swap_total_bytes=4 * _GIB,
        swap_percent_used=75.0,
    )
    assert [disk.path for disk in reading.disks] == ["/home/ada", "/tmp"]
    assert all(disk.percent_used == 80.0 for disk in reading.disks)
    assert reading.battery == vitals.BatteryReading(available=True, percent=88, plugged=True)
    assert reading.battery.charging is True
    assert reading.temperature_c == 67.3
    assert reading.network == vitals.NetworkReading(interfaces_up=2, bytes_received=1000, bytes_sent=2000)
    assert reading.processes == 3
    assert reading.is_root is False
    assert reading.warnings == ()


def test_vitals_to_dict_is_json_ready():
    reading = _vitals(
        hostname="lab-box",
        uptime_seconds=3661.26,
        load_average=(0.124, 0.5, 0.9),
        cpu_count=8,
        cpu_percent=12.34,
        memory=vitals.MemoryReading(
            total_bytes=16 * _GIB,
            available_bytes=4 * _GIB,
            percent_used=75.26,
            swap_total_bytes=4 * _GIB,
            swap_percent_used=50.0,
        ),
        disks=(vitals.DiskReading(path="/", total_bytes=100 * _GIB, free_bytes=20 * _GIB, percent_used=80.26),),
        battery=vitals.BatteryReading(available=True, percent=88, plugged=True),
        temperature_c=45.67,
        network=vitals.NetworkReading(interfaces_up=2, bytes_received=1000, bytes_sent=2000),
        processes=321,
        is_root=True,
        warnings=("Running as root (effective UID 0): privileged local execution; verify the target and scope.",),
    )

    payload = vitals.vitals_to_dict(reading)

    assert set(payload) == {
        "hostname", "uptime_seconds", "load_average", "cpu_count", "cpu_percent", "memory",
        "disks", "battery", "temperature_c", "network", "processes", "is_root", "warnings",
    }
    assert payload["uptime_seconds"] == 3661.3
    assert payload["load_average"] == [0.12, 0.5, 0.9]
    assert payload["cpu_percent"] == 12.3
    assert payload["memory"]["percent_used"] == 75.3
    assert payload["disks"] == [
        {"path": "/", "total_bytes": 100 * _GIB, "free_bytes": 20 * _GIB, "percent_used": 80.3}
    ]
    assert payload["battery"] == {"available": True, "percent": 88, "plugged": True}
    assert payload["temperature_c"] == 45.7
    assert payload["network"] == {"interfaces_up": 2, "bytes_received": 1000, "bytes_sent": 2000}
    assert payload["warnings"] == [
        "Running as root (effective UID 0): privileged local execution; verify the target and scope."
    ]
    assert json.loads(json.dumps(payload)) == payload


def test_vitals_to_dict_handles_unavailable_fields():
    payload = vitals.vitals_to_dict(_vitals(
        uptime_seconds=None,
        load_average=None,
        cpu_count=None,
        cpu_percent=None,
        memory=vitals.MemoryReading(),
        disks=(),
        battery=vitals.BatteryReading(),
        temperature_c=None,
        network=vitals.NetworkReading(),
        processes=None,
        is_root=False,
        warnings=(),
    ))

    assert payload["uptime_seconds"] is None
    assert payload["load_average"] is None
    assert payload["cpu_percent"] is None
    assert payload["memory"] == {
        "total_bytes": None,
        "available_bytes": None,
        "percent_used": None,
        "swap_total_bytes": None,
        "swap_percent_used": None,
    }
    assert payload["disks"] == []
    assert payload["battery"] == {"available": False, "percent": None, "plugged": None}
    assert payload["temperature_c"] is None
    assert payload["network"] == {"interfaces_up": 0, "bytes_received": None, "bytes_sent": None}
    assert payload["processes"] is None
    assert payload["warnings"] == []
    assert json.loads(json.dumps(payload)) == payload


def test_percentage_helpers_reject_non_finite_values():
    assert vitals._clamp_percent(math.nan) is None
    assert vitals._clamp_percent(math.inf) is None
    assert vitals._byte_count(True) is None
    assert vitals._byte_count(-1) is None
    assert vitals._byte_count("100") is None
