"""Contracts for the NetBSD appliance's read-only hardware and boot probes."""
from __future__ import annotations

import json

import pytest


def test_envstat_preserves_zero_fan_speed_and_ignores_invalid_or_nonfinite_values():
    from hermes_platform.host.netbsd.hardware import environment, read

    raw = json.dumps({"devices": {"coretemp0": [
        {"index": "sensor0", "invalid": 0, "cur-value": 64.5, "units": "degC", "description": "private"},
        {"index": "sensor1", "invalid": 1, "cur-value": 99, "units": "degC"},
        {"index": "sensor2", "invalid": 0, "cur-value": float("inf"), "units": "degC"},
    ], "ipmi0": [{"index": "sensor3", "invalid": 0, "cur-value": 0, "units": "RPM"}]}})
    assert environment(raw) == {"temperature_c": {"coretemp0.sensor0": 64.5}, "fans_rpm": {"ipmi0.sensor3": 0}}
    hw = read(lambda *args, **kwargs: raw if args == ("/usr/sbin/envstat", "-j") else None, ())
    assert hw["environment_status"] == "ok" and hw["environment"] == environment(raw)
    for missing in (None, "", "envstat: no drivers registered", '{"devices":[]}', '{"devices":{"cpu0":[null]}}'):
        assert environment(missing) is None


def test_hardware_discards_addresses_and_distinguishes_no_link_from_no_observation():
    from hermes_platform.host.netbsd.hardware import file_table, links

    raw = """vioif0: flags=0x8843<UP,BROADCAST,RUNNING> mtu 1500
        address: 00:11:22:33:44:55
        inet 192.0.2.1/24
        status: active
wm1: flags=0x8843<UP,BROADCAST,RUNNING> mtu 1500
        status: no carrier
lo0: flags=0x8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 33624
        status: active
tun0: flags=0x10<POINTOPOINT> mtu 1280
        status: down
wm2: flags=0x8802<BROADCAST,SIMPLEX,MULTICAST>
        status: no carrier
"""
    assert links(raw) == {"vioif0": "active", "wm1": "no carrier"}
    assert links(None) is None
    assert file_table(" 300/400 files\n 185 vnodes\n30/40 blocks swap space\n") == {
        "used": 300, "limit": 400, "percent": 75.0}
    assert file_table("30/40 blocks swap space") is None
    assert file_table("0/0 files") is None


def test_mounts_report_only_monitored_filesystems_with_their_journal_state():
    from hermes_platform.host.netbsd.hardware import mounts

    raw = """/dev/dk1 on / type ffs (log, local)
tmpfs on /tmp type tmpfs (local)
/dev/dk0 on /srv type ffs (log, local)
/dev/dk9 on /old type ffs (local)
procfs on /proc type procfs (local)
"""
    assert mounts(raw, ("/", "/srv")) == {"/": {"type": "ffs", "log": True},
                                          "/srv": {"type": "ffs", "log": True}}
    unlogged = raw.replace("/srv type ffs (log, local)", "/srv type ffs (local)")
    assert mounts(unlogged, ("/", "/srv"))["/srv"] == {"type": "ffs", "log": False}
    assert mounts(None, ("/",)) is None
    assert mounts("not a mount line\n", ("/",)) == {}


def test_boot_order_requires_all_registered_workers_between_savecore_and_cron():
    from hermes_platform.host.netbsd.appliance import boot_order

    service = "eva_gateway_0123456789abcdef"
    order = ["/etc/rc.d/" + name for name in ("savecore", "LOGIN", service, "pulse", "eva_body", "cron")]
    assert boot_order("\n".join(order), [service, "pulse"])
    assert not boot_order("\n".join(order), [service, "eva_dashboard"])
    assert not boot_order("\n".join(order[:-2] + order[-2:][::-1]), [service])
    assert boot_order(None, [service]) is None


@pytest.mark.platforms("netbsd")
def test_native_file_capacity_and_root_inode_percent_are_measurable():
    from hermes_platform.host.netbsd import sensors

    snapshot = sensors.kernel()["hardware"]
    assert snapshot["files"]["limit"] > 0
    assert 0 <= snapshot["inodes_pct"]["/"] <= 100
    assert snapshot["disks"]


def test_independent_probes_overlap_and_keep_their_own_timing(monkeypatch):
    import threading

    from hermes_platform.host.netbsd import sensors

    rendezvous = threading.Barrier(3, timeout=5)

    def local(port):
        rendezvous.wait()
        return port == 9119

    def public():
        rendezvous.wait()
        return False

    monkeypatch.setattr(sensors, "http_probe", local)
    monkeypatch.setattr(sensors, "egress", public)
    result = sensors.probe_all({"dashboard": 9119, "webapp": 9120}, external=True)
    assert result["probes"] == {"dashboard": True, "webapp": False}
    assert result["egress"] is False
    assert set(result["probe_ms"]) == {"dashboard", "webapp", "egress"}
    assert all(ms >= 0 for ms in result["probe_ms"].values())


def test_one_shot_http_probe_asks_the_server_to_finish_the_response():
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    from hermes_platform.host.netbsd.sensors import http_probe

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            self.send_response(200 if self.close_connection else 503)
            self.send_header("Content-Length", "64")
            self.end_headers()
            self.wfile.write(b"x" * 64)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 5
        worker = Thread(target=server.handle_request)
        worker.start()
        try:
            assert http_probe(server.server_port) is True
        finally:
            worker.join(timeout=5)
        assert not worker.is_alive()


@pytest.mark.parametrize(("diagnostic", "exit_code", "status"), [
    ("envstat: no drivers registered", 0, "no_drivers"),
    ("envstat: no drivers registered", 1, "unavailable"),
    ("envstat: input/output error", 0, "unavailable"),
    ("", 0, "unavailable"),
])
def test_environment_requires_explicit_evidence_for_absent_drivers(diagnostic, exit_code, status):
    import sys
    from hermes_platform.host.netbsd import hardware, sensors

    def command(*args, **options):
        if args == ("/usr/sbin/envstat", "-j"):
            script = f"import sys; sys.stderr.write({diagnostic!r}); sys.exit({exit_code})"
            return sensors.command(sys.executable, "-c", script, **options)
        return None

    hw = hardware.read(command, ())
    assert hw["environment"] is None
    assert hw["environment_status"] == status
    assert "input/output error" not in str(hw)
