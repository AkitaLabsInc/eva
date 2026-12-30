"""Opt-in proxy routing for Eva's temporary local Chromium, scoped to one browser launch."""
from __future__ import annotations

import logging
import socket
from dataclasses import dataclass

from browser import session_cloud
from hermes_platform.host import facts

logger = logging.getLogger(__name__)

_PROXY_FLAGS = {"--proxy-server", "--proxy-pac-url", "--proxy-auto-detect", "--no-proxy-server", "--proxy-bypass-list"}
_TOR_ARGS = (
    "--proxy-server=socks5://127.0.0.1:9050,direct://",
    "--proxy-bypass-list=<local>;*.localhost;*.local;*.home.arpa;10.0.0.0/8;172.16.0.0/12;"
    "192.168.0.0/16;169.254.0.0/16;fc00::/7;fe80::/10",
)


@dataclass(frozen=True)
class Route:
    flags: tuple[str, ...] = ()
    note: str = ""


def socks_ready(port: int = 9050) -> bool:
    """Negotiate SOCKS5 locally without sending a destination or performing an external IP lookup."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1) as client:
            client.sendall(b"\x05\x01\x00")
            return client.recv(1) == b"\x05" and client.recv(1) == b"\x00"
    except OSError:
        return False


def prepare_client() -> bool:
    if facts.os_family() == "netbsd":
        from hermes_platform.host.netbsd import tor

        return tor.prepare(socks_ready)
    return socks_ready()


def launch_route() -> Route:
    if session_cloud.browser_cfg("use_tor", False) is not True:
        return Route()
    if any(arg.partition("=")[0] in _PROXY_FLAGS for arg in session_cloud.chromium_args()):
        logger.info("Keeping the explicit Chromium proxy configuration.")
        return Route()
    if not prepare_client():
        note = "Tor unavailable. Using normal browsing, which can expose your public IP on a direct connection."
        logger.warning(note)
        return Route(note=note)
    # Let Chromium determine when a connection can be retried. Never replay user code or form submissions.
    return Route(_TOR_ARGS, "Tor preferred. Direct fallback is enabled and may expose your public IP.")
