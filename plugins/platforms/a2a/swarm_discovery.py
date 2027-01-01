"""Swarm discovery sources: candidate peers that are not in ``a2a_agents`` yet.

Currently one source: the local tailnet. ``tailscale status --json`` lists online peers with a
MagicDNS name; each becomes a candidate A2A base URL on the configured inbound port, which
``swarm_discover`` probes like any other extra URL (nothing is cached or added to config).
"""

from __future__ import annotations

import json
import logging
import subprocess
from typing import Any

logger = logging.getLogger(__name__)

_TAILSCALE_TIMEOUT = 10
_DEFAULT_PORT = 9900


def default_port() -> int:
    """Inbound A2A port from this profile's env scope (A2A_PORT), else 9900."""
    from . import security

    raw = security._startup_env("A2A_PORT")
    try:
        port = int(raw)
    except ValueError:
        return _DEFAULT_PORT
    return port if 0 < port < 65536 else _DEFAULT_PORT


def _tailscale_binary() -> str | None:
    from hermes_platform import resolver

    command = resolver.locate_command("tailscale").command
    return command[0] if command else None


def _peer_dns_names(status: Any) -> list[str]:
    """Online peers' MagicDNS names (without the trailing dot), excluding this node."""
    if not isinstance(status, dict):
        return []
    self_node = status.get("Self") if isinstance(status.get("Self"), dict) else {}
    self_dns = str(self_node.get("DNSName") or "").rstrip(".").lower()
    peers = status.get("Peer")
    if isinstance(peers, dict):
        rows = list(peers.values())
    elif isinstance(peers, list):
        rows = peers
    else:
        rows = []
    names = []
    for peer in rows:
        if not isinstance(peer, dict) or peer.get("Online") is False:
            continue
        dns = str(peer.get("DNSName") or "").strip().rstrip(".")
        if not dns or dns.lower() == self_dns:
            continue
        names.append(dns)
    return sorted(set(names))


def tailnet_urls(port: int) -> tuple[list[str], str]:
    """Candidate base URLs for online tailnet peers, plus a one-line note for the report."""
    binary = _tailscale_binary()
    if binary is None:
        return [], "tailnet: tailscale is not installed"
    try:
        completed = subprocess.run(
            [binary, "status", "--json"],
            capture_output=True,
            text=True,
            timeout=_TAILSCALE_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [], f"tailnet: tailscale status failed — {exc}"
    if completed.returncode != 0:
        detail = " ".join((completed.stderr or completed.stdout or "").split())[:160]
        return [], f"tailnet: tailscale status failed — {detail or completed.returncode}"
    try:
        status = json.loads(completed.stdout or "{}")
    except ValueError:
        return [], "tailnet: tailscale status returned invalid JSON"
    names = _peer_dns_names(status)
    if not names:
        return [], "tailnet: no online peers with a MagicDNS name"
    urls = [f"http://{name}:{port}" for name in names]
    return urls, f"tailnet: {len(urls)} online peer(s) on port {port} — add useful ones to a2a_agents"
