"""Behaviour tests for ``hermes_platform.host.telemetry``: deep readings, conversions and degradation."""

from __future__ import annotations

import json
import sys
import types

import pytest

from hermes_platform.host import cuda_driver, facts, products, telemetry, vitals

_GIB = 2**30


def _fake_psutil(monkeypatch, **attrs):
    module = types.ModuleType("psutil")
    for name, value in attrs.items():
        setattr(module, name, value)
    monkeypatch.setitem(sys.modules, "psutil", module)
    return module


def _readings(**attrs):
    return types.SimpleNamespace(**attrs)


def _no_psutil(monkeypatch):
    monkeypatch.setitem(sys.modules, "psutil", None)


def _fake_time(monkeypatch, *, ticks: list[float]):
    values = iter(ticks)
    monkeypatch.setattr(
        telemetry, "time", types.SimpleNamespace(monotonic=lambda: next(values), sleep=lambda _s: None)
    )


def test_every_reading_degrades_without_psutil(monkeypatch):
    _no_psutil(monkeypatch)
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(vitals, "load_average", lambda: (1.0, 0.5, 0.25))

    cpu = telemetry.cpu_readings(sample_seconds=0.0)
    assert cpu["logical_count"] == 8 and cpu["physical_count"] is None
    assert cpu["percent"] is None and cpu["per_core_percent"] == []
    assert cpu["frequency_mhz"] is None and cpu["times_seconds"] == {} and cpu["times_percent"] == {}
    assert cpu["load_average"] == [1.0, 0.5, 0.25] and cpu["load_per_core"] == 0.12
    assert set(telemetry.memory_detail().values()) == {None}
    assert telemetry.disk_partitions() == []
    assert telemetry.disk_io() == {}
    assert telemetry.network_interfaces() == {"interfaces": {}, "totals": None}
    assert telemetry.sensors() == {
        "temperatures": [], "fans": [], "battery": {"available": False, "percent": None, "plugged": None, "seconds_left": None},
    }
    assert telemetry.processes(sample_seconds=0.0) == {"count": None, "top_cpu": [], "top_rss": []}
    assert telemetry.boot_time() is None
    assert json.loads(json.dumps(telemetry.read_telemetry())).keys() == {
        "boot_time", "cpu", "memory", "disks", "disk_io", "network", "sensors", "processes", "gpu",
    }


def test_cpu_readings_topology_per_core_frequency_times_and_load(monkeypatch):
    _fake_psutil(
        monkeypatch,
        cpu_count=lambda logical=True: 8 if logical else 4,
        cpu_percent=lambda *, interval, percpu: [10.0, 50.0, None, 120.0],
        cpu_freq=lambda: _readings(current=2400.4, min=800.0, max=3600.0),
        cpu_times=lambda: _readings(_fields=("user", "system", "idle"), user=100.0, system=50.0, idle=850.0),
    )
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(vitals, "load_average", lambda: (2.0, 1.0, 0.5))

    cpu = telemetry.cpu_readings(sample_seconds=0.0)

    assert cpu["logical_count"] == 8 and cpu["physical_count"] == 4
    assert cpu["per_core_percent"] == [10.0, 50.0, 100.0]
    assert cpu["percent"] == 53.3
    assert cpu["frequency_mhz"] == {"current": 2400, "min": 800, "max": 3600}
    assert cpu["times_seconds"] == {"user": 100.0, "system": 50.0, "idle": 850.0}
    assert cpu["times_percent"] == {"user": 10.0, "system": 5.0, "idle": 85.0}
    assert cpu["load_average"] == [2.0, 1.0, 0.5] and cpu["load_per_core"] == 0.25


def test_cpu_readings_ignore_bad_sensor_payloads(monkeypatch):
    _fake_psutil(
        monkeypatch,
        cpu_count=lambda logical=True: 8 if logical else "bad",
        cpu_percent=lambda *, interval, percpu: "not a list",
        cpu_freq=lambda: _readings(current=float("nan"), min=-5, max=0),
        cpu_times=lambda: _readings(_fields=("user", "system"), user=-1.0, system="bad"),
    )
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(vitals, "load_average", lambda: None)

    cpu = telemetry.cpu_readings(sample_seconds=0.0)

    assert cpu["physical_count"] is None
    assert cpu["percent"] is None and cpu["per_core_percent"] == []
    assert cpu["frequency_mhz"] == {"current": None, "min": None, "max": None}
    assert cpu["times_seconds"] == {} and cpu["times_percent"] == {}
    assert cpu["load_average"] is None and cpu["load_per_core"] is None


def test_memory_detail_reports_every_virtual_and_swap_field(monkeypatch):
    _fake_psutil(
        monkeypatch,
        virtual_memory=lambda: _readings(
            total=16 * _GIB, available=8 * _GIB, used=7 * _GIB, free=1 * _GIB, percent=50.0,
            active=6 * _GIB, inactive=2 * _GIB, buffers=1 * _GIB, cached=3 * _GIB, shared=1 * _GIB,
            slab=2 * _GIB,
        ),
        swap_memory=lambda: _readings(
            total=8 * _GIB, used=2 * _GIB, free=6 * _GIB, percent=25.0, sin=1024, sout=2048
        ),
    )

    memory = telemetry.memory_detail()

    assert memory["total_bytes"] == 16 * _GIB and memory["used_bytes"] == 7 * _GIB
    assert memory["percent_used"] == 50.0
    assert memory["cached_bytes"] == 3 * _GIB and memory["slab_bytes"] == 2 * _GIB
    assert memory["swap_total_bytes"] == 8 * _GIB and memory["swap_used_bytes"] == 2 * _GIB
    assert memory["swap_percent_used"] == 25.0
    assert memory["swap_in_bytes"] == 1024 and memory["swap_out_bytes"] == 2048


def test_memory_detail_derives_percent_and_clamps_bad_values(monkeypatch):
    _fake_psutil(
        monkeypatch,
        virtual_memory=lambda: _readings(total=100, available=25, percent=float("nan")),
        swap_memory=lambda: _readings(total=-1, free="bad", percent=-5.0),
    )

    memory = telemetry.memory_detail()

    assert memory["percent_used"] == 75.0
    assert memory["swap_total_bytes"] is None and memory["swap_percent_used"] == 0.0


def test_disk_partitions_are_deduped_sorted_and_measured(monkeypatch):
    _fake_psutil(
        monkeypatch,
        disk_partitions=lambda all=False: [
            _readings(device="/dev/sdb1", mountpoint="/data", fstype="ext4", opts="rw,relatime"),
            _readings(device="/dev/sda1", mountpoint="/", fstype="ext4", opts="ro,relatime"),
            _readings(device="/dev/sdb2", mountpoint="/data", fstype="ext4", opts="rw"),
            _readings(device="none", mountpoint="", fstype="", opts=""),
        ],
    )
    usage = {
        "/data": vitals.DiskReading(path="/data", total_bytes=200, free_bytes=50, percent_used=75.0),
        "/": vitals.DiskReading(path="/", total_bytes=100, free_bytes=20, percent_used=80.0),
    }
    monkeypatch.setattr(vitals, "disk_usage", lambda path: usage[path])

    rows = telemetry.disk_partitions()

    assert [row["mountpoint"] for row in rows] == ["/", "/data"]
    assert rows[0]["device"] == "/dev/sda1" and rows[0]["readonly"] is True
    assert rows[0]["used_bytes"] == 80 and rows[0]["percent_used"] == 80.0
    assert rows[1]["readonly"] is False and rows[1]["used_bytes"] == 150 and rows[1]["free_bytes"] == 50


def test_disk_io_converts_counters_and_honours_limit(monkeypatch):
    counters = {
        "sda": _readings(
            read_count=10, write_count=20, read_bytes=1024, write_bytes=2048,
            read_time=5, write_time=6, busy_time=7,
        ),
        "sdb": _readings(read_count=1, write_count=1, read_bytes=0, write_bytes=0,
                         read_time=0, write_time=0, busy_time=0),
    }
    _fake_psutil(monkeypatch, disk_io_counters=lambda perdisk=True: counters)

    io = telemetry.disk_io()

    assert list(io) == ["sda", "sdb"]
    assert io["sda"] == {
        "read_count": 10, "write_count": 20, "read_bytes": 1024, "write_bytes": 2048,
        "read_time_ms": 5, "write_time_ms": 6, "busy_time_ms": 7,
    }
    assert list(telemetry.disk_io(limit=1)) == ["sda"]


def test_network_interfaces_state_duplex_and_totals(monkeypatch):
    stats = {
        "eth0": _readings(isup=True, speed=1000, mtu=1500, duplex=2),
        "wlan0": _readings(isup=False, speed=0, mtu=1500, duplex=1),
        "lo": _readings(isup=True, speed=0, mtu=65536, duplex=0),
    }
    counters = {
        "eth0": _readings(bytes_sent=100, bytes_recv=200, packets_sent=1, packets_recv=2,
                          errin=3, errout=4, dropin=5, dropout=6),
        "lo": _readings(bytes_sent=7, bytes_recv=8, packets_sent=0, packets_recv=0,
                        errin=0, errout=0, dropin=0, dropout=0),
    }
    totals = _readings(bytes_sent=107, bytes_recv=208, packets_sent=1, packets_recv=2,
                       errin=3, errout=4, dropin=5, dropout=6)
    _fake_psutil(
        monkeypatch,
        net_if_stats=lambda: stats,
        net_io_counters=lambda pernic=False: counters if pernic else totals,
    )

    network = telemetry.network_interfaces()

    assert list(network["interfaces"]) == ["eth0", "lo", "wlan0"]
    eth0 = network["interfaces"]["eth0"]
    assert eth0 == {
        "isup": True, "speed_mbps": 1000, "mtu": 1500, "duplex": "full",
        "bytes_sent": 100, "bytes_recv": 200, "packets_sent": 1, "packets_recv": 2,
        "errors_in": 3, "errors_out": 4, "drops_in": 5, "drops_out": 6,
    }
    assert network["interfaces"]["wlan0"]["duplex"] == "half"
    assert network["interfaces"]["wlan0"]["speed_mbps"] is None
    assert network["interfaces"]["lo"]["duplex"] is None
    assert network["interfaces"]["wlan0"]["bytes_sent"] is None
    assert network["totals"] == {
        "bytes_sent": 107, "bytes_recv": 208, "packets_sent": 1, "packets_recv": 2,
        "errors_in": 3, "errors_out": 4, "drops_in": 5, "drops_out": 6,
    }


def test_sensors_report_temperatures_fans_and_battery(monkeypatch):
    _fake_psutil(
        monkeypatch,
        sensors_temperatures=lambda: {
            "nvme": [_readings(current=55.5, high=None, critical=None, label="")],
            "coretemp": [
                _readings(current=45.0, high=90.0, critical=100.0, label="Core 0"),
                _readings(current=None, high=90.0, critical=100.0, label="Core 1"),
            ],
        },
        sensors_fans=lambda: {"thinkpad": [_readings(current=1200, label="fan1"), _readings(current=None, label="")]},
        sensors_battery=lambda: _readings(percent=80.0, power_plugged=False, secsleft=3600),
    )

    sensors = telemetry.sensors()

    assert [row["group"] for row in sensors["temperatures"]] == ["coretemp", "nvme"]
    assert sensors["temperatures"][0] == {
        "group": "coretemp", "label": "Core 0", "current_c": 45.0, "high_c": 90.0, "critical_c": 100.0,
    }
    assert sensors["temperatures"][1]["high_c"] is None
    assert sensors["fans"] == [{"group": "thinkpad", "label": "fan1", "rpm": 1200}]
    assert sensors["battery"] == {"available": True, "percent": 80, "plugged": False, "seconds_left": 3600}


@pytest.mark.parametrize("secsleft", [-1, -2, None])
def test_battery_unknown_seconds_left_is_none(monkeypatch, secsleft):
    _fake_psutil(
        monkeypatch,
        sensors_battery=lambda: _readings(percent=50, power_plugged=True, secsleft=secsleft),
    )
    assert telemetry.sensors()["battery"]["seconds_left"] is None
    assert telemetry.sensors()["battery"]["plugged"] is True


def test_processes_compute_cpu_from_two_cpu_time_scans(monkeypatch):
    first = [
        _readings(info={"pid": 1, "name": "init", "cpu_times": _readings(user=1.0, system=0.5),
                        "memory_info": _readings(rss=1000)}),
        _readings(info={"pid": 2, "name": "worker", "cpu_times": _readings(user=0.0, system=0.0),
                        "memory_info": _readings(rss=500)}),
    ]
    second = [
        _readings(info={"pid": 1, "name": "init", "cpu_times": _readings(user=1.0, system=0.5),
                        "memory_info": _readings(rss=1000)}),
        _readings(info={"pid": 2, "name": "worker", "cpu_times": _readings(user=1.0, system=1.0),
                        "memory_info": _readings(rss=500)}),
        _readings(info={"pid": 4, "name": "fresh", "cpu_times": _readings(user=0.0, system=0.0),
                        "memory_info": _readings(rss=2 * _GIB)}),
        _readings(info={"pid": "bad", "name": "ignored"}),
    ]
    scans = iter([first, second])
    _fake_psutil(monkeypatch, process_iter=lambda _attrs: next(scans))
    _fake_time(monkeypatch, ticks=[100.0, 101.0])

    result = telemetry.processes(sample_seconds=0.5)

    assert result["count"] == 3
    assert result["top_cpu"] == [
        {"pid": 2, "name": "worker", "cpu_percent": 200.0, "rss_bytes": 500},
        {"pid": 1, "name": "init", "cpu_percent": 0.0, "rss_bytes": 1000},
    ]
    assert [row["pid"] for row in result["top_rss"]] == [4, 1, 2]
    assert result["top_rss"][0]["cpu_percent"] is None


def test_processes_honour_limit(monkeypatch):
    def _scan(seconds: float):
        return [
            _readings(info={"pid": pid, "name": f"p{pid}", "cpu_times": _readings(user=seconds, system=0.0),
                            "memory_info": _readings(rss=pid)})
            for pid in (1, 2, 3)
        ]

    scans = iter([_scan(0.0), _scan(3.0)])
    _fake_psutil(monkeypatch, process_iter=lambda _attrs: next(scans))
    _fake_time(monkeypatch, ticks=[0.0, 1.0])

    result = telemetry.processes(limit=2, sample_seconds=0.0)

    assert len(result["top_cpu"]) == 2 and len(result["top_rss"]) == 2
    assert [row["pid"] for row in result["top_cpu"]] == [1, 2]
    assert [row["pid"] for row in result["top_rss"]] == [3, 2]


def test_gpu_reads_cuda_driver_only_for_nvidia(monkeypatch):
    monkeypatch.setattr(facts, "gpu_class", lambda: "nvidia")
    monkeypatch.setattr(products, "nvidia_platform", lambda: "ampere")
    monkeypatch.setattr(cuda_driver, "cuda_driver_version", lambda: (13, 5))

    assert telemetry.gpu() == {
        "class": "nvidia", "nvidia_platform": "ampere", "cuda_driver_version": "13.5",
    }

    def _unexpected():
        raise AssertionError("CUDA driver must not be queried without an NVIDIA GPU")

    monkeypatch.setattr(facts, "gpu_class", lambda: "intel")
    monkeypatch.setattr(cuda_driver, "cuda_driver_version", _unexpected)
    assert telemetry.gpu()["class"] == "intel"
    assert telemetry.gpu()["cuda_driver_version"] is None

    monkeypatch.setattr(facts, "gpu_class", lambda: "none")
    assert telemetry.gpu()["class"] is None


def test_boot_time_rounds_and_rejects_bad_readings(monkeypatch):
    _fake_psutil(monkeypatch, boot_time=lambda: 1_700_000_000.04)
    assert telemetry.boot_time() == 1_700_000_000.0

    _fake_psutil(monkeypatch, boot_time=lambda: -1)
    assert telemetry.boot_time() is None

    def _boom():
        raise RuntimeError("no boot time")

    _fake_psutil(monkeypatch, boot_time=_boom)
    assert telemetry.boot_time() is None


def test_read_telemetry_is_json_ready_on_a_fake_host(monkeypatch):
    _fake_psutil(
        monkeypatch,
        cpu_count=lambda logical=True: 8 if logical else 4,
        cpu_percent=lambda *, interval, percpu: [10.0, 20.0],
        cpu_freq=lambda: _readings(current=2400.0, min=800.0, max=3600.0),
        cpu_times=lambda: _readings(user=10.0, system=5.0, idle=85.0),
        virtual_memory=lambda: _readings(total=16 * _GIB, available=8 * _GIB, percent=50.0),
        swap_memory=lambda: _readings(total=0, used=0, free=0, percent=0.0),
        disk_partitions=lambda all=False: [],
        disk_io_counters=lambda perdisk=True: {},
        net_if_stats=dict,
        net_io_counters=lambda pernic=False: None,
        sensors_temperatures=dict,
        sensors_fans=dict,
        sensors_battery=lambda: _readings(percent=50, power_plugged=True, secsleft=-1),
        process_iter=lambda _attrs: [],
        boot_time=lambda: 1_700_000_000.0,
    )
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(vitals, "load_average", lambda: (0.5, 0.25, 0.1))
    monkeypatch.setattr(facts, "gpu_class", lambda: "none")
    monkeypatch.setattr(products, "nvidia_platform", lambda: None)
    _fake_time(monkeypatch, ticks=[0.0, 0.1])

    payload = json.loads(json.dumps(telemetry.read_telemetry()))

    assert set(payload) == {
        "boot_time", "cpu", "memory", "disks", "disk_io", "network", "sensors", "processes", "gpu",
    }
    assert payload["cpu"]["logical_count"] == 8 and payload["cpu"]["percent"] == 15.0
    assert payload["memory"]["percent_used"] == 50.0
    assert payload["sensors"]["battery"]["available"] is True
    assert payload["boot_time"] == 1_700_000_000.0
    assert payload["gpu"] == {"class": None, "nvidia_platform": None, "cuda_driver_version": None}


def test_readings_survive_psutil_without_optional_attributes(monkeypatch):
    """NetBSD's psutil has no cpu_freq, net_if_stats or sensor readers: readings must degrade, not raise."""
    _fake_psutil(
        monkeypatch,
        cpu_count=lambda logical=True: 8 if logical else 4,
        cpu_percent=lambda *, interval, percpu: [10.0, 20.0],
        cpu_times=lambda: _readings(_fields=("user", "system"), user=1.0, system=1.0),
        virtual_memory=lambda: _readings(total=16 * _GIB, available=8 * _GIB, percent=50.0),
        swap_memory=lambda: _readings(total=0, used=0, free=0, percent=0.0),
        disk_partitions=lambda all=False: [],
        disk_io_counters=lambda perdisk=True: {},
        net_io_counters=lambda pernic=False: None,
        process_iter=lambda _attrs: [],
        boot_time=lambda: 1_700_000_000.0,
    )
    monkeypatch.setattr(facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(vitals, "load_average", lambda: (0.5, 0.25, 0.1))
    monkeypatch.setattr(facts, "gpu_class", lambda: "none")
    monkeypatch.setattr(products, "nvidia_platform", lambda: None)
    _fake_time(monkeypatch, ticks=[0.0, 0.1])

    cpu = telemetry.cpu_readings(sample_seconds=0.0)

    assert cpu["frequency_mhz"] is None
    assert cpu["per_core_percent"] == [10.0, 20.0] and cpu["percent"] == 15.0
    assert cpu["times_percent"] == {"user": 50.0, "system": 50.0}
    assert telemetry.network_interfaces() == {"interfaces": {}, "totals": None}
    sensors = telemetry.sensors()
    assert sensors["temperatures"] == [] and sensors["fans"] == []
    assert sensors["battery"]["available"] is False
    payload = json.loads(json.dumps(telemetry.read_telemetry()))
    assert payload["cpu"]["frequency_mhz"] is None
    assert payload["sensors"]["battery"]["available"] is False
