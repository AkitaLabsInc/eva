"""``eva vpn`` CLI wiring, output, installer mode and parser coverage."""

from __future__ import annotations

import json
import types

from hermes_cli import vpn_cmd
from hermes_platform.host import vpn


def test_vpn_parser_registers_under_main_cli():
    from hermes_cli.main import _build_cli_parser

    parser, _ = _build_cli_parser()
    args = parser.parse_args(["vpn", "up", "tailscale", "--dry-run", "--accept-routes", "--hostname", "eva-node"])
    assert args.command == "vpn" and args.action == "up" and args.provider == "tailscale"
    assert args.dry_run and args.accept_routes is True and args.hostname == "eva-node"
    assert callable(args.func)


def test_status_json_includes_config_without_secrets(monkeypatch, capsys):
    monkeypatch.setattr(vpn, "collect_status", lambda: {
        "wireguard": {"installed": False, "tools": {}, "interfaces": [], "interface_count": 0},
        "tailscale": {"installed": False, "backend_state": "unavailable", "online": False},
    })
    cfg = {"install_on_setup": False, "wireguard": {"enabled": False, "interface": "wg0"}}
    args = types.SimpleNamespace(action="status", provider="all", json=True, dry_run=False)
    assert vpn_cmd._cmd_status(args, cfg) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["config"]["install_on_setup"] is False
    assert payload["wireguard"]["installed"] is False


def test_installer_mode_honors_install_on_setup_false(monkeypatch, capsys):
    called = []
    monkeypatch.setattr(vpn, "install_tools", lambda *a, **k: called.append((a, k)) or {"providers": {}})
    args = types.SimpleNamespace(provider="all", json=True, dry_run=False, from_installer=True)
    assert vpn_cmd._cmd_install(args, {"install_on_setup": False}) == 0
    assert called == []
    assert capsys.readouterr().out == ""


def test_installer_mode_is_best_effort_even_on_failure(monkeypatch):
    monkeypatch.setattr(vpn, "install_tools", lambda *a, **k: {
        "manager": None,
        "providers": {"wireguard": {"ok": False, "messages": ["failed"], "commands": []}},
    })
    args = types.SimpleNamespace(provider="wireguard", json=True, dry_run=False, from_installer=True)
    assert vpn_cmd._cmd_install(args, {"install_on_setup": True}) == 0


def test_interactive_install_returns_nonzero_on_failure(monkeypatch):
    monkeypatch.setattr(vpn, "install_tools", lambda *a, **k: {
        "manager": None,
        "providers": {"tailscale": {"ok": False, "messages": ["failed"], "commands": []}},
    })
    args = types.SimpleNamespace(provider="tailscale", json=True, dry_run=False, from_installer=False)
    assert vpn_cmd._cmd_install(args, {}) == 1


def test_up_uses_config_defaults_and_dry_run(monkeypatch):
    captured = {}

    def fake_wireguard_up(**kwargs):
        captured["wg"] = kwargs
        return {"ok": True, "provider": "wireguard", "commands": [], "messages": []}

    def fake_tailscale_up(**kwargs):
        captured["ts"] = kwargs
        return {"ok": True, "provider": "tailscale", "commands": [], "messages": []}

    monkeypatch.setattr(vpn, "wireguard_up", fake_wireguard_up)
    monkeypatch.setattr(vpn, "tailscale_up", fake_tailscale_up)
    cfg = {
        "wireguard": {"interface": "wg7", "config": "/etc/wireguard/wg7.conf"},
        "tailscale": {"hostname": "configured-host", "accept_routes": True},
    }
    args = types.SimpleNamespace(provider="all", interface="", config="", hostname="", accept_routes=None, dry_run=True, json=True)
    assert vpn_cmd._cmd_up(args, cfg) == 0
    assert captured["wg"]["interface"] == "wg7" and captured["wg"]["config"] == "/etc/wireguard/wg7.conf"
    assert captured["ts"]["hostname"] == "configured-host" and captured["ts"]["accept_routes"] is True
    assert captured["ts"]["dry_run"] is True


def test_down_tailscale_reports_failure_from_real_module(monkeypatch):
    monkeypatch.setattr(vpn, "tailscale_down", lambda **kwargs: {
        "ok": False, "provider": "tailscale", "commands": [], "messages": ["not running"],
    })
    args = types.SimpleNamespace(provider="tailscale", interface="", config="", dry_run=False, json=True)
    assert vpn_cmd._cmd_down(args, {}) == 1
