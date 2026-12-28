"""Host VPN behavior: install/status/control with injected runners, no network or root."""

from __future__ import annotations

import json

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
    up_call = [call for call in runner.calls if "up" in call[0]][0]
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
