"""``eva host``: read-only host body identity, live vitals and warnings."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from hermes_cli import host_cmd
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


def _pin_readers(monkeypatch, reading: host_vitals.HostVitals) -> list[tuple[str, ...]]:
    calls: list[tuple[str, ...]] = []

    def _fake_read(disk_paths=()):
        calls.append(tuple(disk_paths))
        return reading

    monkeypatch.setattr(host_cmd.vitals, "read_host_vitals", _fake_read)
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
    monkeypatch.setattr(host_cmd.os.path, "expanduser", lambda _path: "/home/tester")
    monkeypatch.setattr(host_cmd.os, "getcwd", lambda: "/home/tester")
    assert host_cmd._disk_paths() == ("/home/tester",)

    monkeypatch.setattr(host_cmd.os, "getcwd", lambda: "/work")
    assert host_cmd._disk_paths() == ("/home/tester", "/work")


def test_disk_paths_survive_deleted_cwd(monkeypatch):
    monkeypatch.setattr(host_cmd.os.path, "expanduser", lambda _path: "/home/tester")

    def _deleted():
        raise FileNotFoundError("cwd no longer exists")

    monkeypatch.setattr(host_cmd.os, "getcwd", _deleted)
    assert host_cmd._disk_paths() == ("/home/tester",)


def test_cmd_host_reads_real_host_under_isolated_home(capsys, monkeypatch, tmp_path):
    """End-to-end with real sensors: JSON contract holds whatever this machine reports."""
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    host_cmd.cmd_host(SimpleNamespace(json=True))
    payload = json.loads(capsys.readouterr().out)
    expected = {"identity", "vitals"}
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


def test_native_temperature_and_health_warning_agree_without_hiding_a_hotter_reading():
    reading = _sample_vitals()
    hot = {"environment": {"temperature_c": {"cpu0.sensor0": 92.0, "cpu1.sensor0": 82.0}}}
    result = host_cmd._with_hardware(reading, hot)
    assert result.temperature_c == 92.0 and any("92" in warning for warning in result.warnings)
    assert host_cmd._with_hardware(result, {"environment": None}) == result
    assert host_cmd._with_hardware(result, {"environment": {"temperature_c": {"cpu1.sensor0": 42.0}}}) == result
