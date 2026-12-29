"""Host VPN behavior: install/status/control with injected runners, no network or root."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hermes_platform.host import vpn


class Recorder:
    def __init__(self, results=None):
        self.calls = []
        self.results = results or {}

    def __call__(self, argv, **kwargs):
        self.calls.append((list(argv), kwargs))
        key = " ".join(argv)
        for marker, result in self.results.items():
            if marker in key:
                return result
        return vpn.CommandResult(0, "", "")


def fake_which(names):
    present = set(names)
    return lambda name: f"/usr/bin/{name}" if name in present else None


def test_install_tools_prefers_pkgin_and_installs_both_providers():
    runner = Recorder()
    outcome = vpn.install_tools(
        ["wireguard", "tailscale"],
        runner=runner,
        which=fake_which({"pkgin"}),
        euid=0,
    )
    assert outcome["manager"] == "pkgin"
    assert all(entry["ok"] for entry in outcome["providers"].values())
    argv = [call[0] for call in runner.calls]
    assert ["pkgin", "update"] in argv
    assert ["pkgin", "-y", "install", "wireguard-tools", "wireguard-go"] in argv
    assert ["pkgin", "-y", "install", "tailscale"] in argv


def test_install_tools_falls_back_to_go_modules_at_latest():
    runner = Recorder()
    outcome = vpn.install_tools(
        ["tailscale"],
        runner=runner,
        which=fake_which({"go"}),
        euid=0,
    )
    entry = outcome["providers"]["tailscale"]
    assert entry["ok"] and entry["compiled"]
    commands = [call[0] for call in runner.calls]
    assert ["env", "GOBIN=/usr/local/bin", "/usr/bin/go", "install", "tailscale.com/cmd/tailscaled@latest"] in commands
    assert ["env", "GOBIN=/usr/local/bin", "/usr/bin/go", "install", "tailscale.com/cmd/tailscale@latest"] in commands


def test_install_tools_reports_unavailable_host_without_raising():
    outcome = vpn.install_tools(["wireguard"], runner=Recorder(), which=fake_which(set()), euid=0)
    entry = outcome["providers"]["wireguard"]
    assert not entry["ok"]
    assert any("no supported package manager" in message or "Go toolchain" in message for message in entry["messages"])


def test_status_parses_tailscale_and_wireguard_without_leaking_auth_fields():
    payload = {
        "BackendState": "Running",
        "AuthURL": "https://login.example/secret-token",
        "Self": {
            "HostName": "eva-host",
            "DNSName": "eva-host.tailnet.ts.net.",
            "TailscaleIPs": ["100.64.0.5", "fd7a:115c:a1e0::5"],
            "Online": True,
        },
    }
    runner = Recorder({
        "tailscale version": vpn.CommandResult(0, "1.102.4\n", ""),
        "tailscale status --json": vpn.CommandResult(0, json.dumps(payload), ""),
        "wg show interfaces": vpn.CommandResult(0, "wg0 wg1\n", ""),
    })
    status = vpn.collect_status(runner=runner, which=fake_which({"wg", "wg-quick", "tailscale"}))
    assert status["wireguard"]["interfaces"] == ["wg0", "wg1"]
    ts = status["tailscale"]
    assert ts["installed"] and ts["backend_state"] == "Running"
    assert ts["hostname"] == "eva-host" and ts["online"] is True
    assert ts["version"] == "1.102.4"
    assert "secret-token" not in json.dumps(status)
    assert "AuthURL" not in json.dumps(status)


def test_status_handles_missing_tools():
    status = vpn.collect_status(runner=Recorder(), which=fake_which(set()))
    assert not status["wireguard"]["installed"]
    assert status["tailscale"]["installed"] is False
    assert status["tailscale"]["backend_state"] == "unavailable"


def test_wireguard_up_validates_interface():
    with pytest.raises(ValueError):
        vpn.wireguard_up(interface="bad name", config="/etc/wireguard/x.conf", euid=0)


def test_wireguard_up_uses_wg_quick_and_warns_on_loose_config(tmp_path):
    cfg = tmp_path / "wg0.conf"
    cfg.write_text("[Interface]\nPrivateKey = secret\nAddress = 10.0.0.2/32\n")
    cfg.chmod(0o644)
    runner = Recorder()
    result = vpn.wireguard_up(
        interface="wg0", config=str(cfg), runner=runner,
        which=fake_which({"wg-quick", "wg"}), euid=0,
    )
    assert result["ok"] is True
    assert runner.calls == [(["/usr/bin/wg-quick", "up", str(cfg)], {"timeout": 60, "env": None, "input_text": None})]
    assert any("600" in message for message in result["messages"])
    assert "secret" not in json.dumps(result)


def test_wireguard_up_missing_config_is_refused(tmp_path):
    result = vpn.wireguard_up(interface="wg0", config=str(tmp_path / "missing.conf"), which=fake_which({"wg-quick"}), euid=0)
    assert not result["ok"]
    assert any("not found" in message for message in result["messages"])


def test_wireguard_up_dry_run_does_not_execute(tmp_path):
    cfg = tmp_path / "wg0.conf"
    cfg.write_text("[Interface]\nPrivateKey = secret\nAddress = 10.0.0.2/32\n")
    cfg.chmod(0o600)
    runner = Recorder()
    result = vpn.wireguard_up(interface="wg0", config=str(cfg), runner=runner,
                              which=fake_which({"wg-quick"}), euid=0, dry_run=True)
    assert result["ok"]
    assert runner.calls == []
    assert result["commands"] == ["/usr/bin/wg-quick up " + str(cfg)]


def _netbsd_config(tmp_path):
    cfg = tmp_path / "wg0.conf"
    cfg.write_text("[Interface]\nPrivateKey = secret\nAddress = 10.99.0.2/32\n")
    cfg.chmod(0o600)
    return cfg


def test_wireguard_up_netbsd_addresses_a_free_tun_then_hands_it_to_wireguard_go(tmp_path, monkeypatch):
    monkeypatch.setattr(vpn, "sys_platform", lambda: "netbsd")
    cfg = _netbsd_config(tmp_path)
    calls = []
    setconf_texts = []

    def runner(argv, **kwargs):
        argv = list(argv)
        calls.append(argv)
        if argv[-2:] == ["tun0", "create"]:
            return vpn.CommandResult(1, "", "ifconfig: SIOCIFCREATE2 tun0: Device busy")
        if "setconf" in argv:
            setconf_texts.append(Path(argv[-1]).read_text())
        return vpn.CommandResult(0, "", "")

    result = vpn.wireguard_up(
        interface="wg0", config=str(cfg), runner=runner,
        which=fake_which({"wg", "wireguard-go"}), euid=0,
    )
    assert result["ok"] is True, result["messages"]
    setconf_path = calls[-1][-1]
    assert calls == [
        ["ifconfig", "tun0", "create"],
        ["ifconfig", "tun1", "create"],
        ["ifconfig", "tun1", "mtu", "1420"],
        ["ifconfig", "tun1", "inet", "10.99.0.2/32", "up"],
        ["/usr/bin/wireguard-go", "tun1"],
        ["/usr/bin/wg", "setconf", "tun1", setconf_path],
    ]
    assert "Address" not in setconf_texts[0] and "PrivateKey = secret" in setconf_texts[0]
    assert not Path(setconf_path).exists()


def test_wireguard_up_netbsd_dry_run_plans_without_running(tmp_path, monkeypatch):
    monkeypatch.setattr(vpn, "sys_platform", lambda: "netbsd")
    runner = Recorder()
    result = vpn.wireguard_up(
        interface="wg0", config=str(_netbsd_config(tmp_path)), runner=runner,
        which=fake_which({"wg", "wireguard-go"}), euid=0, dry_run=True,
    )
    assert result["ok"] is True
    assert runner.calls == []
    assert any("wireguard-go tun0" in command for command in result["commands"])


def test_wireguard_up_netbsd_needs_wireguard_go(tmp_path, monkeypatch):
    monkeypatch.setattr(vpn, "sys_platform", lambda: "netbsd")
    result = vpn.wireguard_up(
        interface="wg0", config=str(_netbsd_config(tmp_path)), runner=Recorder(),
        which=fake_which({"wg"}), euid=0,
    )
    assert not result["ok"]
    assert any("wireguard-go" in message for message in result["messages"])


def test_wireguard_down_netbsd_stops_daemon_before_destroying_tun(tmp_path, monkeypatch):
    monkeypatch.setattr(vpn, "sys_platform", lambda: "netbsd")
    state = {"daemon": True}
    calls = []
    ifconfig_output = (
        "lo0: flags=8048<LOOPBACK>\n\tinet 127.0.0.1/8\n"
        "tun1: flags=8051<UP,POINTOPOINT,RUNNING>\n\tinet 10.99.0.2/32 ->   flags 0x4<DETACHED>\n"
    )

    def runner(argv, **kwargs):
        argv = list(argv)
        calls.append(argv)
        if argv[0] == "ps":
            body = "  PID  COMMAND\n 3014  wireguard-go tun1\n" if state["daemon"] else "  PID  COMMAND\n"
            return vpn.CommandResult(0, body, "")
        if argv[:3] == ["kill", "-TERM", "3014"]:
            state["daemon"] = False
        if argv == ["ifconfig", "-a"]:
            return vpn.CommandResult(0, ifconfig_output, "")
        return vpn.CommandResult(0, "", "")

    result = vpn.wireguard_down(
        interface="wg0", config=str(_netbsd_config(tmp_path)), runner=runner,
        which=fake_which({"wg", "wireguard-go"}), euid=0,
    )
    assert result["ok"] is True, result["messages"]
    assert ["ifconfig", "-a"] in calls
    assert calls.index(["kill", "-TERM", "3014"]) < calls.index(["ifconfig", "tun1", "destroy"])


def test_wireguard_down_netbsd_reports_when_nothing_is_up(tmp_path, monkeypatch):
    monkeypatch.setattr(vpn, "sys_platform", lambda: "netbsd")
    runner = Recorder()
    result = vpn.wireguard_down(
        interface="wg0", config=str(_netbsd_config(tmp_path)), runner=runner,
        which=fake_which({"wg", "wireguard-go"}), euid=0,
    )
    assert not result["ok"]
    assert any("no WireGuard link" in message for message in result["messages"])
    assert not any("destroy" in " ".join(call[0]) for call in runner.calls)


def test_tailscale_up_passes_auth_key_only_in_environment():
    runner = Recorder({
        "status --json": vpn.CommandResult(0, "{}", ""),
        "up": vpn.CommandResult(0, "", ""),
    })
    result = vpn.tailscale_up(
        hostname="eva-node", accept_routes=True, runner=runner,
        which=fake_which({"tailscale"}), euid=0, auth_key="tskey-secret",
    )
    assert result["ok"]
    up_call = next(call for call in runner.calls if "up" in call[0])
    argv, kwargs = up_call
    assert argv == ["/usr/bin/tailscale", "up", "--hostname=eva-node", "--accept-routes"]
    assert kwargs["env"] == {"TS_AUTHKEY": "tskey-secret"}
    assert "tskey-secret" not in " ".join(argv)
    assert "tskey-secret" not in json.dumps(result)


def test_tailscale_up_rejects_invalid_hostname():
    with pytest.raises(ValueError):
        vpn.tailscale_up(hostname="bad host;rm", runner=Recorder(), which=fake_which({"tailscale"}), euid=0)


def test_tailscale_up_failure_redacts_and_reports():
    runner = Recorder({"up": vpn.CommandResult(1, "", "needs login")})
    result = vpn.tailscale_up(runner=runner, which=fake_which({"tailscale"}), euid=0)
    assert not result["ok"]
    assert any("needs login" in message for message in result["messages"])
