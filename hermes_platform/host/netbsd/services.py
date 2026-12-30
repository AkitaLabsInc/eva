"""Verify the Eva appliance supervisors and their workers independently of stale pidfiles."""
from __future__ import annotations

import re
import stat
import time
from pathlib import Path

from hermes_platform.host import vitals
from hermes_platform.host.netbsd.sensors import command, firewall

_NAME = re.compile(r"(?:eva_gateway_[0-9a-f]{16}|eva_dashboard|eva_model|pulse|blocklistd|npfd)")


_PROTECTION = {"blocklistd": "/sbin/blocklistd", "npfd": "/usr/sbin/npfd"}


def _trusted(script: Path) -> bool:
    try:
        info = script.lstat()
        return bool(_NAME.fullmatch(script.name) and stat.S_ISREG(info.st_mode)
                    and info.st_uid == 0 and not info.st_mode & 0o022)
    except OSError:
        return False


def _enabled(script: Path) -> bool | None:
    raw = command(str(script), "rcvar") or ""
    match = re.search(rf"(?im)^{script.name}(?:_enable)?=(yes|no|true|false|on|off|0|1)$", raw)
    return match[1].lower() in ("yes", "true", "on", "1") if match else None


def _process(script: Path, pid: int) -> dict:
    ps = vitals._psutil()
    if ps is None:
        return {"status": "unknown"}
    try:
        owner = ps.Process(pid)
        argv = owner.cmdline()
        if binary := _PROTECTION.get(script.name):
            if owner.exe() != binary or owner.uids().real != 0:
                return {"status": "stale-pid"}
            worker = owner
        elif script.name == "pulse":
            if not argv or Path(argv[0]).name != "pulse" or owner.name() != "pulse":
                return {"status": "stale-pid"}
            worker = owner
        else:
            if argv not in (["/bin/sh", str(script), "supervise"], [str(script), "supervise"]):
                return {"status": "stale-pid"}
            children = owner.children()
            if len(children) != 1:
                return {"status": "no-worker", "supervisor_pid": pid}
            worker = children[0]
        if worker.status() == ps.STATUS_ZOMBIE or worker.name() == "sleep":
            return {"status": "no-worker", "supervisor_pid": pid}
        return {"status": "running", "supervisor_pid": pid, "pid": worker.pid,
                "started": int(worker.create_time()), "rss_kib": worker.memory_info().rss // 1024}
    except ps.NoSuchProcess:
        return {"status": "down"}
    except (ps.Error, OSError, ValueError):
        return {"status": "unknown"}


def inspect_service(script: Path) -> dict:
    if not _trusted(script):
        return {"enabled": None, "status": "unknown"}
    result = {"enabled": _enabled(script)}
    try:
        pid = int((Path("/var/run") / f"{script.name}.pid").read_text().strip())
    except FileNotFoundError:
        return {**result, "status": "down"}
    except (OSError, ValueError):
        return {**result, "status": "unknown"}
    return {**result, **(_process(script, pid) if 1 < pid < 2**31 else {"status": "unknown"})}


def inventory() -> dict:
    return {path.name: inspect_service(path) for path in sorted(Path("/etc/rc.d").iterdir())
            if _NAME.fullmatch(path.name)}


def _already_running(script: Path) -> bool:
    # A lost pidfile must never cause a second supervisor to be launched.
    ps = vitals._psutil()
    if ps is None:
        return True
    expected = ["/bin/sh", str(script), "supervise"]
    try:
        for process in ps.process_iter(["name", "cmdline"]):
            if script.name in _PROTECTION and process.info["name"] == script.name:
                return True
            if script.name == "pulse" and process.info["name"] == "pulse":
                return True
            if process.info["cmdline"] in (expected, expected[1:]):
                return True
    except (ps.Error, OSError):
        return True
    return False


def start_missing(name: str) -> str:
    """Only start an enabled, absent service once. Never stop a process or replace a supervisor."""
    if not _NAME.fullmatch(name) or name == "eva_model":
        return "ineligible"
    script = Path("/etc/rc.d") / name
    if inspect_service(script) != {"enabled": True, "status": "down"}:
        return "state changed before start"
    if _already_running(script):
        return "start withheld, another owner may exist"
    if name in _PROTECTION:
        policy = firewall()
        if policy["state"] != "active" or not all(policy["guard"].values()):
            return "start withheld, check active NPF policy"
    if command(str(script), "start", timeout=20) is None:
        return "start failed"
    for _ in range(5):
        time.sleep(1)
        if inspect_service(script)["status"] == "running":
            return "worker verified"
    return "worker unverified"
