"""``eva vpn`` — let Eva know, install and manage this host's WireGuard and Tailscale links.

Read-only ``status`` never exposes private keys or auth keys. Mutating actions validate inputs and
run argv arrays without a shell; secrets are passed through the environment only.
"""

from __future__ import annotations

import json
from typing import Any

from hermes_cli.colors import Colors, color
from hermes_platform.host import vpn

_PROVIDERS = ("wireguard", "tailscale")


def _load_vpn_config() -> dict:
    try:
        from hermes_cli.config import load_config_readonly

        cfg = load_config_readonly()
    except Exception:
        return {}
    section = cfg.get("vpn") if isinstance(cfg, dict) else None
    return section if isinstance(section, dict) else {}


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _wireguard_config(cfg: dict) -> dict:
    return _mapping(cfg.get("wireguard"))


def _tailscale_config(cfg: dict) -> dict:
    return _mapping(cfg.get("tailscale"))


def _provider_arg(args) -> str:
    provider = getattr(args, "provider", "all") or "all"
    return provider if provider in ("all", *_PROVIDERS) else "all"


def _selected(args) -> list[str]:
    provider = _provider_arg(args)
    return list(_PROVIDERS) if provider == "all" else [provider]


def _field(label: str, value: str) -> str:
    return f"  {label:<16} {value}"


def _render_status(status: dict, cfg: dict) -> str:
    lines = [color("◆ VPN links", Colors.CYAN, Colors.BOLD)]
    wg = _mapping(status.get("wireguard"))
    wg_cfg = _wireguard_config(cfg)
    tools = _mapping(wg.get("tools"))
    tool_text = ", ".join(name for name, present in tools.items() if present) or "not installed"
    interfaces = wg.get("interfaces") or []
    lines.extend([
        _field("WireGuard", f"{tool_text}; interfaces: {', '.join(interfaces) if interfaces else 'none'}"),
        _field("WG configured", f"{str(wg_cfg.get('interface') or 'wg0')} "
                              f"({'enabled' if wg_cfg.get('enabled') else 'disabled'})"),
    ])
    if wg.get("error"):
        lines.append(_field("WG error", str(wg["error"])))
    ts = _mapping(status.get("tailscale"))
    ts_cfg = _tailscale_config(cfg)
    if ts.get("installed"):
        summary = str(ts.get("backend_state") or "unknown")
        if ts.get("online"):
            summary += ", online"
        if ts.get("hostname"):
            summary += f", {ts['hostname']}"
        if ts.get("ips"):
            summary += f" ({', '.join(ts['ips'])})"
        if ts.get("version"):
            summary += f" v{ts['version']}"
    else:
        summary = "not installed"
    lines.append(_field("Tailscale", summary))
    lines.append(_field("TS configured", f"{'enabled' if ts_cfg.get('enabled') else 'disabled'}"))
    if ts.get("error"):
        lines.append(_field("TS error", str(ts["error"])))
    return "\n".join(lines)


def _cmd_status(args, cfg: dict) -> int:
    status = vpn.collect_status()
    payload = {
        "config": {
            "install_on_setup": bool(cfg.get("install_on_setup", True)),
            "wireguard": _wireguard_config(cfg),
            "tailscale": _tailscale_config(cfg),
        },
        **status,
    }
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(_render_status(status, cfg))
    return 0


def _cmd_install(args, cfg: dict) -> int:
    if getattr(args, "from_installer", False) and not bool(cfg.get("install_on_setup", True)):
        return 0
    providers = _selected(args)
    outcome = vpn.install_tools(providers, dry_run=bool(getattr(args, "dry_run", False)))
    if getattr(args, "json", False):
        print(json.dumps(outcome, indent=2, sort_keys=True))
    else:
        lines = [color("◆ VPN tooling", Colors.CYAN, Colors.BOLD)]
        lines.append(_field("Package manager", str(outcome.get("manager") or "none detected")))
        for name, entry in _mapping(outcome.get("providers")).items():
            state = "ready" if entry.get("ok") else "failed"
            lines.append(_field(name.title(), state))
            for message in entry.get("messages") or []:
                lines.append(f"    {message}")
            for command in entry.get("commands") or []:
                lines.append(f"    $ {command}")
        print("\n".join(lines))
    if getattr(args, "from_installer", False):
        return 0
    failed = any(not entry.get("ok") for entry in _mapping(outcome.get("providers")).values())
    return 1 if failed else 0


def _wireguard_up(args, cfg: dict) -> dict:
    wg_cfg = _wireguard_config(cfg)
    interface = getattr(args, "interface", "") or str(wg_cfg.get("interface") or "wg0")
    config = getattr(args, "config", "") or str(wg_cfg.get("config") or "")
    return vpn.wireguard_up(interface=interface, config=config, dry_run=bool(getattr(args, "dry_run", False)))


def _tailscale_options(args, cfg: dict) -> tuple[str, bool]:
    ts_cfg = _tailscale_config(cfg)
    hostname = getattr(args, "hostname", "") or str(ts_cfg.get("hostname") or "")
    accept = getattr(args, "accept_routes", None)
    if accept is None:
        accept = bool(ts_cfg.get("accept_routes", False))
    return hostname, accept


def _cmd_up(args, cfg: dict) -> int:
    results = []
    for provider in _selected(args):
        if provider == "wireguard":
            results.append(_wireguard_up(args, cfg))
        else:
            hostname, accept = _tailscale_options(args, cfg)
            results.append(vpn.tailscale_up(hostname=hostname, accept_routes=accept,
                                            dry_run=bool(getattr(args, "dry_run", False))))
    return _finish(args, "VPN up", results)


def _cmd_down(args, cfg: dict) -> int:
    results = []
    for provider in _selected(args):
        if provider == "wireguard":
            wg_cfg = _wireguard_config(cfg)
            interface = getattr(args, "interface", "") or str(wg_cfg.get("interface") or "wg0")
            config = getattr(args, "config", "") or str(wg_cfg.get("config") or "")
            results.append(vpn.wireguard_down(interface=interface, config=config,
                                              dry_run=bool(getattr(args, "dry_run", False))))
        else:
            results.append(vpn.tailscale_down(dry_run=bool(getattr(args, "dry_run", False))))
    return _finish(args, "VPN down", results)


def _finish(args, title: str, results: list[dict]) -> int:
    if getattr(args, "json", False):
        print(json.dumps({"results": results}, indent=2, sort_keys=True))
    else:
        lines = [color(f"◆ {title}", Colors.CYAN, Colors.BOLD)]
        for entry in results:
            mark = "✓" if entry.get("ok") else "!"
            lines.append(f"  {mark} {str(entry.get('provider') or '').title()}: "
                         f"{'ok' if entry.get('ok') else 'failed'}")
            for command in entry.get("commands") or []:
                lines.append(f"    $ {command}")
            for message in entry.get("messages") or []:
                lines.append(f"    {message}")
        print("\n".join(lines))
    return 0 if all(entry.get("ok") for entry in results) else 1


def cmd_vpn(args) -> int:
    """Dispatch ``eva vpn`` actions and return a process exit code."""
    cfg = _load_vpn_config()
    action = getattr(args, "action", "status") or "status"
    if action == "status":
        return _cmd_status(args, cfg)
    if action == "install":
        return _cmd_install(args, cfg)
    if action == "up":
        return _cmd_up(args, cfg)
    if action == "down":
        return _cmd_down(args, cfg)
    return 2


if __name__ == "__main__":
    raise SystemExit(1)
