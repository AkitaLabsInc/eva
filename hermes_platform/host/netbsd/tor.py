"""The pkgsrc Tor service is separate from the gateway and starts only on an opted-in launch."""
from __future__ import annotations

import re
import stat
import threading
import time
from collections.abc import Callable
from pathlib import Path

from hermes_platform.host import facts
from hermes_platform.host.netbsd.sensors import command

_START = threading.Lock()
_POLICY = b"# EvaOS on-demand Tor client\n: ${tor:=NO}\n"


def _trusted(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022


def _managed() -> bool:
    # Operator-provided services, configuration and disabled installations stay operator-managed.
    service = Path("/etc/rc.d/tor")
    example = Path("/usr/pkg/share/examples/rc.d/tor")
    policy = Path("/etc/rc.conf.d/tor")
    config = Path("/usr/pkg/etc/tor/torrc")
    sample = Path("/usr/pkg/share/examples/tor/torrc.sample")
    try:
        return (facts.is_root() and all(_trusted(p) for p in (service, example, policy, config, sample))
                and policy.read_bytes() == _POLICY and service.read_bytes() == example.read_bytes()
                and config.read_bytes() == sample.read_bytes()
                and not re.search(rb"(?m)^\s*(?:export\s+)?tor\s*=", Path("/etc/rc.conf").read_bytes()))
    except OSError:
        return False


def listener() -> bool | None:
    """True for the pkgsrc client's loopback listener, False for a free port, None if unsafe to start."""
    raw = command("/usr/bin/sockstat", "-nl", "-p", "9050", timeout=1)
    if raw is None:
        return None
    rows = [line.split() for line in raw.splitlines() if line.strip() and not line.startswith("USER ")]
    if not rows:
        return False
    if any(len(row) < 6 or row[:2] != ["tor", "tor"] or row[5] not in {"127.0.0.1.9050", "::1.9050"}
           for row in rows):
        return None
    return True if any(row[5] == "127.0.0.1.9050" for row in rows) else None


def prepare(handshake: Callable[[], bool]) -> bool:
    with _START:
        running = listener()
        if running is None:
            return False
        if not running:
            if not _managed():
                return False
            command("/etc/rc.d/tor", "onestart", timeout=8)
        # Tor binds before it can answer SOCKS. A concurrent start can also win the rc.d race.
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            ready = listener()
            if ready is None:
                return False
            if ready and handshake():
                return True
            time.sleep(0.1)
        return False
