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


def test_login_summary_keeps_names_and_addresses_out_of_samples_and_journal(tmp_path, monkeypatch):
    from hermes_cli.body import monitor
    from hermes_platform.host.netbsd import logs

    path = tmp_path / "authlog"
    path.write_text("Accepted password for old from 192.0.2.8 port 22\n")
    cursor = {}
    original = logs.auth_window
    monkeypatch.setattr(logs, "auth_window", lambda _, cursor: original(path, cursor))
    monkeypatch.setattr(logs, "_pcap", lambda _: logs.Capture("unavailable"))
    monkeypatch.setattr(logs, "command", lambda *args: "rule\t192.0.2.8/32:22\tOK\t7\tx\n"
                        if args[0] == "/sbin/blocklistctl" else "")
    logs.signals(cursor)
    with path.open("a") as stream:
        stream.write("Accepted publickey for loguser from 192.0.2.8 port 22\n")
        stream.write("Failed password for loguser from 192.0.2.8 port 22\n")
    sample = logs.signals(cursor)
    state = {}
    events = monitor.changes(state, {**sample, "services": {}, "blind": []}, None)
    for value in (sample, events, state):
        assert "192.0.2.8" not in str(value) and "loguser" not in str(value)
    assert sample["auth_failures"] == sample["auth_accepts"] == sample["blocklistd"] == 1
    assert any("Accepted logins: 1" in event for event in events)
    assert logs.signals(cursor)["auth_accepts"] == 0
    monkeypatch.setattr(logs, "command", lambda *args: "")
    assert logs.blocklistd() == 0
    monkeypatch.setattr(logs, "command", lambda *args: None)
    assert logs.blocklistd() is None


def test_tor_waits_for_socks_after_port_opens(monkeypatch):
    from hermes_platform.host.netbsd import tor

    calls = []
    readings = iter(["", "tor tor 123 5 tcp 127.0.0.1.9050 *.*", "tor tor 123 5 tcp 127.0.0.1.9050 *.*"])
    replies = iter([False, True])

    def command(*argv, **kwargs):
        if argv[0] == "/usr/bin/sockstat":
            return next(readings)
        calls.append(argv)
        return ""

    monkeypatch.setattr(tor, "command", command)
    monkeypatch.setattr(tor, "_managed", lambda: True)
    assert tor.prepare(lambda: next(replies))
    assert calls == [("/etc/rc.d/tor", "onestart")]


def test_tor_leaves_a_different_listener_alone(monkeypatch):
    from hermes_platform.host.netbsd import tor

    def command(*argv, **kwargs):
        assert argv[0] == "/usr/bin/sockstat"
        return "someone other 123 5 tcp 127.0.0.1.9050 *.*"

    monkeypatch.setattr(tor, "command", command)
    assert not tor.prepare(lambda: True)


def test_fresh_log_rotation_waits_once_then_counts_the_first_record_only_once(tmp_path):
    import struct
    from hermes_platform.host.netbsd import logs

    path = tmp_path / "npflog0.pcap"
    header = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 116, 117)
    record = struct.pack("<IIII", 0, 0, 6, 123) + b"secret"
    path.write_bytes(header + record)
    cursor = {}
    logs._pcap(cursor, path)
    committed = cursor["pcap"].copy()
    path.rename(tmp_path / "previous")
    path.touch()
    waiting = logs._pcap(cursor, path)
    assert waiting.status == "awaiting_header" and waiting.sample is None
    assert logs._pcap(cursor, path).status == "unavailable"
    assert cursor["pcap"] == committed
    path.write_bytes(header + record)
    ready = logs._pcap(cursor, path)
    assert ready.status == "ok" and ready.sample["rotated"] and ready.sample["records_counted"] == 1
    assert "secret" not in str(ready)
    assert logs._pcap(cursor, path).sample["records_counted"] == 0


def test_a_missing_invalid_or_stale_capture_is_never_silenced_as_rotation(tmp_path):
    import os
    import struct
    from hermes_platform.host.netbsd import logs

    path = tmp_path / "capture"
    cursor = {}
    assert logs._pcap(cursor, path).status == "unavailable"
    path.touch()
    assert logs._pcap(cursor, path).status == "unavailable"
    path.write_bytes(struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 116, 117))
    assert logs._pcap(cursor, path).status == "ok"
    path.rename(tmp_path / "previous")
    path.touch()
    os.utime(path, (1, 1))
    assert logs._pcap(cursor, path).status == "unavailable"
    path.write_bytes(b"invalid" * 5)
    assert logs._pcap(cursor, path).status == "unavailable"
