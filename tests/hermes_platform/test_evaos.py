"""Contracts for the NetBSD appliance's read-only hardware and boot probes."""
from __future__ import annotations

import json

import pytest


def test_envstat_preserves_zero_fan_speed_and_ignores_invalid_or_nonfinite_values():
    from hermes_platform.host.netbsd.hardware import environment

    raw = json.dumps({"devices": {"coretemp0": [
        {"index": "sensor0", "invalid": 0, "cur-value": 64.5, "units": "degC", "description": "private"},
        {"index": "sensor1", "invalid": 1, "cur-value": 99, "units": "degC"},
        {"index": "sensor2", "invalid": 0, "cur-value": float("inf"), "units": "degC"},
    ], "ipmi0": [{"index": "sensor3", "invalid": 0, "cur-value": 0, "units": "RPM"}]}})
    assert environment(raw) == {"temperature_c": {"coretemp0.sensor0": 64.5}, "fans_rpm": {"ipmi0.sensor3": 0}}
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
