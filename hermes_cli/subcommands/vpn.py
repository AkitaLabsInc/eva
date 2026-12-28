"""``eva vpn`` subcommand parser."""

from __future__ import annotations

from typing import Callable


def build_vpn_parser(subparsers, *, cmd_vpn: Callable) -> None:
    """Attach the ``vpn`` subcommand to ``subparsers``."""
    vpn_parser = subparsers.add_parser(
        "vpn",
        help="Manage host VPNs (WireGuard and Tailscale)",
        description="Inspect, install and operate WireGuard and Tailscale as part of this host's body",
    )
    vpn_parser.add_argument("action", nargs="?", default="status",
                            choices=("status", "install", "up", "down"),
                            help="Action to perform (default: status)")
    vpn_parser.add_argument("provider", nargs="?", default="all",
                            choices=("all", "wireguard", "tailscale"),
                            help="VPN provider to act on (default: all)")
    vpn_parser.add_argument("--json", dest="json", action="store_true",
                            help="Emit machine-readable JSON")
    vpn_parser.add_argument("--dry-run", dest="dry_run", action="store_true",
                            help="Show the commands that would run without changing the host")
    vpn_parser.add_argument("--interface", default="",
                            help="WireGuard interface name (default: vpn.wireguard.interface or wg0)")
    vpn_parser.add_argument("--config", default="",
                            help="WireGuard config path (default: /etc/wireguard/<interface>.conf)")
    vpn_parser.add_argument("--hostname", default="",
                            help="Tailscale hostname (default: vpn.tailscale.hostname or system hostname)")
    vpn_parser.add_argument("--accept-routes", dest="accept_routes", action="store_true", default=None,
                            help="Accept Tailscale subnet routes")
    vpn_parser.add_argument("--no-accept-routes", dest="accept_routes", action="store_false",
                            help="Do not accept Tailscale subnet routes")
    vpn_parser.add_argument("--from-installer", dest="from_installer", action="store_true",
                            help="Best-effort installer mode: honor vpn.install_on_setup and never prompt")
    vpn_parser.set_defaults(func=cmd_vpn)
