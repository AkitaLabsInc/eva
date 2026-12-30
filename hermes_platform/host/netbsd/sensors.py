"""Numeric kernel readings. No kernel addresses, packet payloads, or process arguments in reports."""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from hermes_platform.host import vitals
from hermes_platform.host.netbsd import guard, hardware


_CONFIG_PATHS = ("/etc/rc.conf", "/etc/npf.conf", "/etc/blocklistd.conf", "/etc/ssh/sshd_config", "/var/cron/tabs/root")


def _digest(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as handle:
            return hashlib.sha256(handle.read(1 << 20)).hexdigest()[:16]
    except OSError:
        return None


def configs(profile_config: Path) -> dict[str, str] | None:
    """Fingerprints of the files that define this body. Paths and hashes only, never contents."""
    paths = [Path(p) for p in _CONFIG_PATHS]
    try:
        paths.extend(sorted(p for p in Path("/etc/rc.conf.d").iterdir() if p.is_file())[:64])
    except OSError:
        pass
    paths.append(profile_config)
    out = {}
    for path in paths:
        digest = _digest(path)
        if digest is not None:
            out[str(path)] = digest
    return out or None


def command(*argv: str, timeout: float = 3, stderr_if_empty: bool = False) -> str | None:
    """Only fixed system binaries. A failed or partial reading is unknown, never zero."""
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, check=False,
                                env={"PATH": "/sbin:/usr/sbin:/bin:/usr/bin:/usr/pkg/bin", "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = result.stderr if stderr_if_empty and not result.stdout else result.stdout
    if result.returncode or len(output) > 2**21:
        return None
    return output.decode(errors="replace")


def http_probe(port: int, path: str = "/", timeout: float = 1.5) -> bool | None:
    """True when a loopback HTTP server answers below 500, False when it refuses or stalls."""
    if not 0 < port < 65536:
        return None
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        # A probe never reuses the socket. Finishing the response immediately avoids
        # a roughly 200 ms wait between headers and body on NetBSD loopback.
        conn.request("GET", path, headers={"Connection": "close"})
        response = conn.getresponse()
        response.read(64)
        return response.status < 500
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def egress(host: str = "openrouter.ai", port: int = 443, timeout: float = 2.0) -> bool | None:
    """True when the model endpoint accepts a TCP handshake from this host."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _timed_probe(port: int | None) -> tuple[bool | None, float]:
    started = time.monotonic()
    answered = egress() if port is None else http_probe(port)
    return answered, round((time.monotonic() - started) * 1000, 2)


def probe_all(ports: dict[str, int], *, external: bool) -> dict:
    """Overlap independent waits. Only the caller resolves profile settings and enables egress."""
    targets: dict[str, int | None] = dict(ports)
    if external:
        targets["egress"] = None
    if len(targets) > 1:
        with ThreadPoolExecutor(max_workers=min(len(targets), 3)) as pool:
            readings = dict(zip(targets, pool.map(_timed_probe, targets.values())))
    else:
        readings = {key: _timed_probe(port) for key, port in targets.items()}
    result: dict = {
        "probes": {name: ok for name, (ok, _) in readings.items() if name in ports and ok is not None},
        "probe_ms": {name: ms for name, (ok, ms) in readings.items() if ok is not None},
    }
    if external:
        result["egress"] = readings["egress"][0]
    return result


def pulse_rates(data: object) -> dict | None:
    if not isinstance(data, dict):
        return None
    rates = {}
    for name in ("faults_s", "ctxsw_s", "syscalls_s"):
        value = data.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1e15:
            return None
        rates[name] = value
    return rates


def pulse() -> dict | None:
    # Never use the operator's proxies or follow redirects from a process on this port.
    conn = http.client.HTTPConnection("127.0.0.1", 9137, timeout=1)
    try:
        conn.request("GET", "/vitals", headers={"Connection": "close"})
        response = conn.getresponse()
        if response.status != 200:
            return None
        data = response.read(8193)
        return pulse_rates(json.loads(data)) if len(data) <= 8192 else None
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return None
    finally:
        conn.close()


def blocked_packets(text: str) -> int | None:
    counts = re.findall(r"(?m)^[ \t]*(\d{1,20})[ \t]+(?:ether|default|ruleset) block[ \t]*$", text)
    return sum(map(int, counts)) if counts else None


def filtering(text: str) -> str:
    match = re.search(r"(?m)^# filtering:\s*(active|inactive)\s*$", text)
    return match[1] if match else "unknown"


def _socket_counts() -> dict | None:
    counts = {}
    for family in ("inet", "inet6"):
        result = command("/usr/bin/netstat", "-an", "-f", family)
        if result is None:
            return None
        for proto in re.findall(r"(?m)^(tcp6?|udp6?)\s", result):
            counts[proto] = counts.get(proto, 0) + 1
    return counts


def _integer(key: str) -> int | None:
    result = (command("/sbin/sysctl", "-n", key) or "").strip()
    return int(result) if result.isdigit() and len(result) <= 20 else None


def _processes() -> list[dict]:
    listing = command("/bin/ps", "-ax", "-o", "pid,pcpu,rss,ucomm")
    own = os.getpid()
    rows = []
    for line in (listing or "").splitlines():
        match = re.fullmatch(r"\s*(\d+)\s+([\d]+(?:\.\d+)?)\s+(\d+)\s+(.+)", line)
        if match:
            pid = int(match[1])
            name = re.sub(r"[^a-zA-Z0-9_.+-]", "_", match[4].strip())[:48]
            # ps reports cpu% since process start, so the short-lived sampler and its
            # ps child always look hot; they are the thermometer, not a fever.
            if pid == own or name == "ps":
                continue
            rows.append({"pid": pid, "cpu_pct": float(match[2]), "rss_kib": int(match[3]), "name": name})
    return rows


def firewall() -> dict:
    path = Path("/etc/npf.conf")
    live = command("/sbin/npfctl", "show")
    checked = command("/sbin/npfctl", "validate", str(path)) if guard.trusted_policy(path) else None
    return {"state": filtering(live or ""), "guard": guard.policy_status(live, checked),
            "blocks": blocked_packets(command("/sbin/npfctl", "stats") or "")}


def boot_reading() -> dict:
    result = {"boot": _integer("kern.boottime")}
    ps = vitals._psutil()
    if ps is not None:
        try:
            result["init_started_us"] = round(ps.Process(1).create_time() * 1_000_000)
        except (ps.Error, OSError, ValueError):
            return result
    return result


def boot_identity(reading: dict, previous: dict) -> dict:
    # The wall-clock boot estimate can shift while init and all workers keep running.
    # A close timestamp alone cannot distinguish that from a real fast reboot.
    kernel = reading.get("boot")
    result = {"boot": kernel, "kernel_boot": kernel}
    started = reading.get("init_started_us")
    if type(started) is int and started > 0:
        result["init_started_us"] = started
        if kernel is not None and previous.get("init_started_us") == started and previous.get("boot"):
            result["boot"] = previous["boot"]
    return result


def kernel() -> dict:
    rows = _processes()
    return {
        **boot_reading(),
        "pulse": pulse(),
        "hardware": hardware.read(command, disk_paths()),
        "entropy_needed_bits": _integer("kern.entropy.needed"),
        "sockets": _socket_counts(),
        "process_count": len(rows) or None,
        "self_pid": os.getpid(),
        "top_cpu": sorted(rows, key=lambda row: row["cpu_pct"], reverse=True)[:5],
        "top_rss": sorted(rows, key=lambda row: row["rss_kib"], reverse=True)[:5],
        "npf": firewall(),
    }


def packages() -> list[str] | None:
    try:
        return sorted(p.name for p in Path("/usr/pkg/pkgdb").iterdir()
                      if re.fullmatch(r"[\w.+-]{1,160}-\d[\w.+-]*", p.name) and p.is_dir())
    except OSError:
        return None


def disk_paths() -> tuple[str, ...]:
    paths = ["/"]
    if Path("/srv").is_dir():
        paths.append("/srv")
    return tuple(paths)
