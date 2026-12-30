"""Native counters and crash evidence are data, never commands."""
from hermes_platform.host.netbsd.sensors import blocked_packets, pulse_rates
from hermes_platform.host.netbsd.crashes import frames


def test_npf_and_pulse_use_only_valid_counters():
    raw = "Packets passed:\n 99 default pass\nPackets blocked:\n 0 ether block\n 3 default block\n 4 ruleset block\n"
    assert blocked_packets(raw) == 7
    assert blocked_packets("command failed") is None
    assert pulse_rates({"faults_s": 1, "ctxsw_s": 2, "syscalls_s": 3, "extra": "ignore"}) == {
        "faults_s": 1, "ctxsw_s": 2, "syscalls_s": 3}
    assert pulse_rates({"faults_s": -3, "ctxsw_s": True, "syscalls_s": float("inf")}) is None


def test_crash_report_excludes_memory_arguments_and_log_text():
    trace = "panic: arbitrary text\n#0  0xffff in panic (arg=secret)\n#1  tunread (arg=secret)\n"
    assert frames(trace) == ["panic", "tunread"]
    assert frames("cpu0: netbsd: ignored\ntunread() at netbsd:tunread+0x1f") == ["tunread"]


def test_reading_ddb_settings_is_not_a_panic():
    from hermes_platform.host.netbsd.logs import boot_reason

    baseline = "ddb.onpanic: 1 -> 0\nsavecore: no core dump"
    assert boot_reason(baseline, ["reboot", "reboot"]) == "no shutdown record"
    assert boot_reason(baseline, ["reboot", "shutdown"]) == "clean shutdown recorded"
    assert boot_reason("savecore: reboot after panic: trap", []) == "panic or kernel dump"


def test_rotated_log_recovers_only_unseen_auth_failures(tmp_path):
    import gzip
    from hermes_platform.host.netbsd.logs import auth_window, kernel_window

    path = tmp_path / "authlog"
    path.write_text("Failed password for test\n")
    cursor = {}
    assert auth_window(path, cursor) == (0, False)
    with gzip.open(tmp_path / "authlog.0.gz", "wb") as f:
        f.write(path.read_bytes() + b"authentication failure\n")
    path.rename(tmp_path / "old")
    path.write_text("Failed publickey\n")
    assert auth_window(path, cursor) == (2, False)
    assert auth_window(path, cursor) == (0, False)
    first = "[123] I/O error"
    assert kernel_window(first, cursor) == 0
    assert kernel_window(first + "\n[124] I/O error", cursor) == 1
    assert kernel_window(first + "\n[124] I/O error", cursor) == 0


def test_autopsy_uses_saved_pair_once_and_keeps_originals(tmp_path, monkeypatch):
    import gzip
    from types import SimpleNamespace
    from hermes_platform.host.netbsd import crashes

    archive = tmp_path / "crash"
    archive.mkdir()
    paths = [archive / "netbsd.4.core.gz", archive / "netbsd.4.gz"]
    for path in paths:
        with gzip.open(path, "wb") as output:
            output.write(path.name.encode())
    pair = crashes.Pair(*paths, "pair-4", 50)
    monkeypatch.setattr(crashes, "pairs", lambda directory: ([pair], []))
    monkeypatch.setattr(crashes, "_private_archive", lambda directory: True)
    calls = []

    def command(*argv, **kwargs):
        calls.append(argv)
        assert "set auto-load off" in argv
        assert any(arg.startswith("target kvm ") for arg in argv)
        return "#0  tunread (value=secret)\n#1  sys_read ()"

    monkeypatch.setattr(crashes, "command", command)
    monkeypatch.setattr(crashes.shutil, "disk_usage", lambda path: SimpleNamespace(free=4 * 1024**3))
    state = {}
    events = crashes.examine(state, directory=archive)
    assert "tunread" in events[0] and "secret" not in events[0]
    assert crashes.examine(state, directory=archive) == []
    assert len(calls) == 1 and set(archive.iterdir()) == set(paths)


def test_capture_counts_skip_payload_and_retry_partial_writes():
    from io import BytesIO
    import struct
    from hermes_platform.host.netbsd.logs import capture_records

    header = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 116, 117)
    record = struct.pack("<IIII", 0, 0, 6, 123) + b"secret"
    data = header + record + record
    first = capture_records(BytesIO(data), 24, len(data) - 1)
    assert first == {"records_counted": 1, "wire_bytes_counted": 123, "offset": 46, "unprocessed_bytes": 21}
    assert capture_records(BytesIO(data), first["offset"], len(data))["records_counted"] == 1


def test_missing_pidfile_does_not_start_an_existing_supervisor(monkeypatch):
    from types import SimpleNamespace
    from hermes_platform.host.netbsd import services

    worker = SimpleNamespace(info={"name": "sh", "cmdline": ["/bin/sh", "/etc/rc.d/eva_dashboard", "supervise"]})
    monkeypatch.setattr(services.vitals, "_psutil", lambda: SimpleNamespace(process_iter=lambda fields: [worker]))
    monkeypatch.setattr(services, "inspect_service", lambda script: {"enabled": True, "status": "down"})
    calls = []
    monkeypatch.setattr(services, "command", lambda *args, **kwargs: calls.append(args))
    assert "withheld" in services.start_missing("eva_dashboard")
    assert not calls
