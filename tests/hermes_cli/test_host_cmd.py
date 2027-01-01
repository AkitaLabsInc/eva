"""``eva host``: read-only host body identity, live vitals and warnings."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from hermes_cli import host_cmd, host_watch
from hermes_platform.host import vitals as host_vitals

_GIB = 2**30


def _sample_vitals(warnings=()) -> host_vitals.HostVitals:
    return host_vitals.HostVitals(
        hostname="workstation",
        uptime_seconds=90061.0,
        load_average=(0.5, 0.25, 0.1),
        cpu_count=8,
        cpu_percent=12.34,
        memory=host_vitals.MemoryReading(
            total_bytes=32 * _GIB,
            available_bytes=16 * _GIB,
            percent_used=50.0,
            swap_total_bytes=8 * _GIB,
            swap_percent_used=25.0,
        ),
        disks=(
            host_vitals.DiskReading(
                path="/home", total_bytes=100 * _GIB, free_bytes=40 * _GIB, percent_used=60.0
            ),
        ),
        battery=host_vitals.BatteryReading(available=True, percent=80, plugged=False),
        temperature_c=45.6,
        network=host_vitals.NetworkReading(
            interfaces_up=2, bytes_received=1 * _GIB, bytes_sent=1 * 2**20
        ),
        processes=123,
        is_root=False,
        warnings=tuple(warnings),
    )


def _sample_telemetry() -> dict:
    return {
        "boot_time": 1_700_000_000.0,
        "cpu": {
            "logical_count": 8,
            "physical_count": 4,
            "percent": 12.3,
            "per_core_percent": [5.0, 20.0],
            "frequency_mhz": {"current": 2400, "min": 800, "max": 3600},
            "load_per_core": 0.25,
        },
        "memory": {
            "percent_used": 50.0,
            "used_bytes": 16 * _GIB,
            "cached_bytes": 4 * _GIB,
            "swap_total_bytes": 8 * _GIB,
            "swap_percent_used": 25.0,
        },
        "disks": [
            {
                "device": "/dev/sda1",
                "mountpoint": "/home",
                "fstype": "ext4",
                "total_bytes": 100 * _GIB,
                "free_bytes": 40 * _GIB,
                "percent_used": 60.0,
            }
        ],
        "disk_io": {"sda": {"read_bytes": 1 * _GIB, "write_bytes": 2 * _GIB}},
        "network": {
            "interfaces": {
                "eth0": {
                    "isup": True,
                    "speed_mbps": 1000,
                    "bytes_recv": 1 * _GIB,
                    "bytes_sent": 1 * 2**20,
                    "errors_in": 0,
                    "errors_out": 0,
                    "drops_in": 0,
                    "drops_out": 0,
                }
            },
            "totals": {"bytes_recv": 1 * _GIB, "bytes_sent": 1 * 2**20},
        },
        "sensors": {
            "temperatures": [
                {"group": "cpu", "label": "cpu0", "current_c": 45.6, "high_c": 90.0, "critical_c": 100.0}
            ],
            "fans": [{"group": "fan", "label": "fan0", "rpm": 1200}],
            "battery": {"available": True, "percent": 80, "plugged": False, "seconds_left": 3600},
        },
        "processes": {
            "count": 123,
            "top_cpu": [{"pid": 42, "name": "python", "cpu_percent": 5.5, "rss_bytes": 100 * 2**20}],
            "top_rss": [{"pid": 43, "name": "chrome", "cpu_percent": 1.0, "rss_bytes": 500 * 2**20}],
        },
        "gpu": {"class": "nvidia", "nvidia_platform": None, "cuda_driver_version": "13.5"},
    }


def _sample_logs() -> dict:
    return {
        "window_hours": 1.0,
        "sources": [{"name": "journalctl", "status": "ok"}],
        "counts": {"kernel": 1, "errors": 2, "auth": 0, "failed_services": 0},
        "kernel_lines": ["kernel: eth0 link up"],
        "error_lines": ["service foo failed", "service bar failed"],
        "auth_lines": [],
        "failed_services": [],
        "firewall": {"tool": "ufw", "state": "active", "detail": ""},
        "updates": {"detail": "up to date", "reboot_required": False},
    }


def _sample_watch() -> dict:
    return {
        "status": "fresh",
        "at": 1_700_000_000,
        "age_seconds": 12,
        "active_warnings": [],
        "events": [
            {"at": 1_700_000_000, "kind": "memory", "text": "Memory use 40% -> 60% (+20 pp)."}
        ],
        "logs": None,
    }


def _pin_readers(monkeypatch, reading: host_vitals.HostVitals) -> list[tuple[str, ...]]:
    calls: list[tuple[str, ...]] = []

    def _fake_read(disk_paths=()):
        calls.append(tuple(disk_paths))
        return reading

    monkeypatch.setattr(host_cmd.vitals, "read_host_vitals", _fake_read)
    monkeypatch.setattr(host_cmd.telemetry, "read_telemetry", _sample_telemetry)
    monkeypatch.setattr(host_cmd.host_watch, "collect_logs", lambda *args, **kwargs: _sample_logs())
    monkeypatch.setattr(host_cmd.host_watch, "watch_report", _sample_watch)
    monkeypatch.setattr(
        host_cmd.summary,
        "machine_facts",
        lambda: {
            "machine": {
                "os_family": "linux",
                "os_release": "6.14.0",
                "native_arch": "amd64",
                "cpu_model": "Test CPU 9000",
                "ram_gb": 16,
                "gpu_class": "nvidia",
                "wsl": False,
                "container": True,
            },
            "machine_kind": "PC",
            "has_nvidia_gpu": True,
            "nvidia_platform": None,
        },
    )
    monkeypatch.setattr(host_cmd.summary, "os_label", lambda: "Linux 6.14.0")
    monkeypatch.setattr(host_cmd.facts, "cpu_count", lambda: 8)
    monkeypatch.setattr(host_cmd, "_disk_paths", lambda: ("/home", "/work"))
    return calls


def test_acknowledged_root_stays_visible_without_a_repeated_incident(capsys, tmp_path, monkeypatch):
    from dataclasses import replace
    from hermes_cli import diagnose_cmd
    from hermes_cli.config import atomic_config_write

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    atomic_config_write(tmp_path / "config.yaml", {"security": {"root_access_acknowledged": True}})
    sample = replace(_sample_vitals(), is_root=True, temperature_c=99)
    sample = replace(sample, warnings=host_vitals.vitals_warnings(sample))
    _pin_readers(monkeypatch, sample)
    assert "host:root" in {row.fingerprint for row in diagnose_cmd.findings_from_vitals(sample)}
    host_cmd.cmd_host(SimpleNamespace(json=True))
    report = json.loads(capsys.readouterr().out)["vitals"]
    assert report["is_root"] and report["root_access_acknowledged"]
    assert len(report["warnings"]) == 1 and "hot" in report["warnings"][0]
    result = diagnose_cmd.collect_diagnosis()
    found = {row.fingerprint for row in result.findings}
    assert "host:thermal" in found and "host:root" not in found


def test_host_parser_wires_json_flag_to_main_handler():
    from hermes_cli.main import _build_cli_parser, _single_subcommand_target, cmd_host

    assert _single_subcommand_target(["host", "--json"]) == "host"
    parser, _ = _build_cli_parser(only_command="host")
    plain = parser.parse_args(["host"])
    as_json = parser.parse_args(["host", "--json"])
    assert plain.func is cmd_host and plain.json is False
    assert as_json.func is cmd_host and as_json.json is True


def test_cmd_host_json_emits_identity_and_vitals(capsys, monkeypatch):
    calls = _pin_readers(monkeypatch, _sample_vitals())
    host_cmd.cmd_host(SimpleNamespace(json=True))
    payload = json.loads(capsys.readouterr().out)

    assert calls == [("/home", "/work")]
    identity = payload["identity"]
    assert identity["machine_kind"] == "PC"
    assert identity["os"] == "Linux 6.14.0"
    assert identity["cpu_count"] == 8
    assert identity["has_nvidia_gpu"] is True
    assert identity["machine"]["cpu_model"] == "Test CPU 9000"
    assert payload["vitals"]["hostname"] == "workstation"
    assert payload["vitals"]["uptime_seconds"] == 90061.0
    assert payload["vitals"]["load_average"] == [0.5, 0.25, 0.1]
    assert payload["vitals"]["cpu_percent"] == 12.3
    assert payload["vitals"]["memory"]["percent_used"] == 50.0
    assert payload["vitals"]["disks"][0]["path"] == "/home"
    assert payload["vitals"]["battery"] == {"available": True, "percent": 80, "plugged": False}
    assert payload["vitals"]["warnings"] == []
    assert set(payload["telemetry"]) == {
        "boot_time", "cpu", "memory", "disks", "disk_io", "network", "sensors", "processes", "gpu",
    }
    assert payload["telemetry"]["cpu"]["logical_count"] == 8
    assert payload["telemetry"]["processes"]["top_cpu"][0]["name"] == "python"
    assert payload["telemetry"]["gpu"]["cuda_driver_version"] == "13.5"
    assert payload["logs"]["failed_services"] == []
    assert payload["logs"]["error_lines"] == ["service foo failed", "service bar failed"]
    assert payload["watch"]["status"] == "fresh"
    assert payload["watch"]["events"][0]["kind"] == "memory"


def test_cmd_host_human_report_shows_body_vitals_and_warnings(capsys, monkeypatch):
    warning = "Running as root (effective UID 0): privileged local execution; verify the target and scope."
    _pin_readers(monkeypatch, _sample_vitals(warnings=(warning,)))
    host_cmd.cmd_host(SimpleNamespace(json=False))
    out = capsys.readouterr().out

    assert "◆ Host body" in out
    assert "Hostname" in out and "workstation" in out
    assert "PC" in out and "Linux 6.14.0" in out
    assert "amd64" in out and "Test CPU 9000 (8 cores)" in out
    assert "16 GB RAM" in out and "NVIDIA GPU" in out and "container" in out
    assert "1d 1h" in out
    assert "0.50, 0.25, 0.10 (1m, 5m, 15m over 8 cores)" in out
    assert "12.3% busy across 8 cores" in out
    assert "50.0% used (16.0 GiB available of 32.0 GiB)" in out
    assert "25.0% used of 8.0 GiB" in out
    assert "Disk /home" in out and "60.0% used, 40.0 GiB free of 100.0 GiB" in out
    assert "80% (on battery)" in out
    assert "45.6 C" in out
    assert "2 interfaces up, 1.0 GiB received, 1.0 MiB sent" in out
    assert "Processes" in out and "123" in out
    assert "◆ Environment" in out
    assert "8 logical / 4 physical" in out and "2400 MHz (800-3600 MHz)" in out
    assert "Memory detail" in out and "cached 4.0 GiB" in out
    assert "Thermal sensors" in out and "cpu/cpu0 45.6 C (high 90, crit 100)" in out
    assert "Fans" in out and "fan/fan0 1200 rpm" in out
    assert "Top CPU" in out and "python 5.5% (pid 42)" in out
    assert "Top memory" in out and "chrome 500.0 MiB (pid 43)" in out
    assert "Filesystems" in out and "/home (ext4) 60% used, 40.0 GiB free of 100.0 GiB" in out
    assert "Disk I/O" in out and "sda: read 1.0 GiB, write 2.0 GiB" in out
    assert "Network ifaces" in out and "eth0 up 1000 Mbps 1.0 GiB in 1.0 MiB out" in out
    assert "GPU" in out and "nvidia" in out and "CUDA driver 13.5" in out
    assert "◆ Live logs (last 1.0h)" in out and "journalctl ok" in out
    assert "System errors" in out and "2 line(s)" in out
    assert "Firewall" in out and "active (ufw)" in out
    assert "Updates" in out and "up to date" in out
    assert "◆ Recent changes" in out
    assert "fresh, sampled 12s ago, 0 warning(s) active" in out
    assert "Memory use 40% -> 60% (+20 pp)." in out
    assert "◆ Attention" in out and warning in out


def test_cmd_host_human_report_clears_without_warnings(capsys, monkeypatch):
    _pin_readers(monkeypatch, _sample_vitals())
    host_cmd.cmd_host(SimpleNamespace(json=False))
    out = capsys.readouterr().out
    assert "No host warnings" in out
    assert "!" not in out


def test_cmd_host_degrades_to_unavailable_readings(capsys, monkeypatch):
    empty = host_vitals.HostVitals(
        hostname="",
        uptime_seconds=None,
        load_average=None,
        cpu_count=None,
        cpu_percent=None,
        memory=host_vitals.MemoryReading(),
        disks=(),
        battery=host_vitals.BatteryReading(),
        temperature_c=None,
        network=host_vitals.NetworkReading(),
        processes=None,
        is_root=False,
    )
    _pin_readers(monkeypatch, empty)
    monkeypatch.setattr(
        host_cmd.summary, "machine_facts", lambda: {"machine": {}, "machine_kind": "computer"}
    )
    monkeypatch.setattr(host_cmd.summary, "os_label", lambda: "")
    monkeypatch.setattr(host_cmd.facts, "cpu_count", lambda: None)
    host_cmd.cmd_host(SimpleNamespace(json=False))
    out = capsys.readouterr().out

    assert "Host body" in out and "computer" in out
    assert "not detected" in out and "native" in out
    assert out.count("unavailable") >= 8
    assert "None" not in out and "nan" not in out.lower()


@pytest.mark.parametrize("battery,expected", [
    (host_vitals.BatteryReading(), "unavailable"),
    (host_vitals.BatteryReading(available=True, percent=None, plugged=None),
     "level unavailable (plug state unknown)"),
    (host_vitals.BatteryReading(available=True, percent=55, plugged=True), "55% (charging)"),
    (host_vitals.BatteryReading(available=True, percent=55, plugged=False), "55% (on battery)"),
    (host_vitals.BatteryReading(available=True, percent=55, plugged=None), "55% (plug state unknown)"),
])
def test_battery_value_wording(battery, expected):
    assert host_cmd._battery_value(battery) == expected


def test_swap_with_zero_total_is_none_not_unavailable():
    memory = host_vitals.MemoryReading(swap_total_bytes=0, swap_percent_used=None)
    assert host_cmd._swap_value(memory) == "none"


@pytest.mark.parametrize("count,expected", [
    (None, ""),
    (-1, ""),
    (0, "0 B"),
    (1023, "1023 B"),
    (2048, "2.0 KiB"),
    (5 * 2**20, "5.0 MiB"),
    (int(3.5 * _GIB), "3.5 GiB"),
])
def test_format_bytes(count, expected):
    assert host_cmd.format_bytes(count) == expected


@pytest.mark.parametrize("seconds,expected", [
    (None, ""),
    (-5, ""),
    (0, "0s"),
    (59, "59s"),
    (60, "1m 0s"),
    (3661, "1h 1m"),
    (90061, "1d 1h"),
])
def test_format_duration(seconds, expected):
    assert host_cmd.format_duration(seconds) == expected


def test_disk_paths_deduplicate_home_and_cwd(monkeypatch):
    monkeypatch.setattr(host_watch.os.path, "expanduser", lambda _path: "/home/tester")
    monkeypatch.setattr(host_watch.os, "getcwd", lambda: "/home/tester")
    assert host_cmd._disk_paths() == ("/home/tester",)

    monkeypatch.setattr(host_watch.os, "getcwd", lambda: "/work")
    assert host_cmd._disk_paths() == ("/home/tester", "/work")


def test_disk_paths_survive_deleted_cwd(monkeypatch):
    monkeypatch.setattr(host_watch.os.path, "expanduser", lambda _path: "/home/tester")

    def _deleted():
        raise FileNotFoundError("cwd no longer exists")

    monkeypatch.setattr(host_watch.os, "getcwd", _deleted)
    assert host_cmd._disk_paths() == ("/home/tester",)


def test_cmd_host_reads_real_host_under_isolated_home(capsys, monkeypatch, tmp_path):
    """End-to-end with real sensors: JSON contract holds whatever this machine reports."""
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    host_cmd.cmd_host(SimpleNamespace(json=True))
    payload = json.loads(capsys.readouterr().out)
    expected = {"identity", "vitals", "telemetry", "logs", "watch"}
    if host_cmd.facts.os_family() == "netbsd":
        expected.add("body")
        assert "services" in payload["body"] and "pulse" in payload["body"]
    assert set(payload) == expected
    assert set(payload["identity"]) >= {"machine", "machine_kind", "os", "cpu_count"}
    assert set(payload["vitals"]) == {
        "hostname", "uptime_seconds", "load_average", "cpu_count", "cpu_percent", "memory",
        "disks", "battery", "temperature_c", "network", "processes", "is_root", "warnings",
    }
    assert isinstance(payload["vitals"]["warnings"], list)
    assert set(payload["telemetry"]) == {
        "boot_time", "cpu", "memory", "disks", "disk_io", "network", "sensors", "processes", "gpu",
    }
    assert set(payload["logs"]) >= {"window_hours", "sources", "counts", "failed_services", "firewall"}
    assert set(payload["watch"]) == {
        "status", "at", "age_seconds", "active_warnings", "events", "logs",
    }
    assert payload["watch"]["status"] == "unavailable"


def test_cmd_host_monitor_records_sample_and_renders(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    recorded: list[bool] = []

    def _fake_record(*, include_logs=False, **_kwargs):
        recorded.append(include_logs)
        return {
            "at": 1_700_000_000,
            "skipped": False,
            "baseline": True,
            "events": [],
            "warnings": ["Disk / is 95% full."],
            "sample": {},
            "logs": None,
        }

    monkeypatch.setattr(host_cmd.host_watch, "record_sample", _fake_record)
    host_cmd.cmd_host(SimpleNamespace(body_action="monitor", json=False))
    out = capsys.readouterr().out
    assert recorded == [True]
    assert "◆ Host watch" in out and "0 change(s) recorded" in out
    assert "Baseline sample recorded" in out
    assert "Disk / is 95% full." in out


def test_cmd_host_monitor_json_and_event_render(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(
        host_cmd.host_watch,
        "record_sample",
        lambda *, include_logs=False, **_kwargs: {
            "at": 1_700_000_000,
            "skipped": False,
            "baseline": False,
            "events": [{"at": 1_700_000_000, "kind": "memory", "text": "Memory use 40% -> 60%."}],
            "warnings": [],
            "sample": {},
            "logs": None,
        },
    )
    host_cmd.cmd_host(SimpleNamespace(body_action="monitor", json=True))
    payload = json.loads(capsys.readouterr().out)
    assert payload["events"][0]["text"] == "Memory use 40% -> 60%."

    host_cmd.cmd_host(SimpleNamespace(body_action="monitor", json=False))
    out = capsys.readouterr().out
    assert "1 change(s) recorded" in out and "Memory use 40% -> 60%." in out
    assert "Baseline sample recorded" not in out


def test_cmd_host_monitor_rejects_body_only_flags():
    with pytest.raises(SystemExit, match="host sample or boot"):
        host_cmd.cmd_host(SimpleNamespace(body_action="monitor", json=False, heal=True, inbox=False))


def test_native_temperature_and_health_warning_agree_without_hiding_a_hotter_reading():
    reading = _sample_vitals()
    hot = {"environment": {"temperature_c": {"cpu0.sensor0": 92.0, "cpu1.sensor0": 82.0}}}
    result = host_cmd._with_hardware(reading, hot)
    assert result.temperature_c == 92.0 and any("92" in warning for warning in result.warnings)
    assert host_cmd._with_hardware(result, {"environment": None}) == result
    assert host_cmd._with_hardware(result, {"environment": {"temperature_c": {"cpu1.sensor0": 42.0}}}) == result
