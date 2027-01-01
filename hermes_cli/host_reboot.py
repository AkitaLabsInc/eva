"""Operator-permitted self-reboot: the one power action Eva may take on her own host.

The terminal tool's hardline floor blocks shell power commands unconditionally and cannot be
bypassed, so an operator who wants Eva to be able to restart the host grants that here instead:
``eva host reboot --allow`` stores the permission in the profile (``body/reboot.allow``) and
``eva host reboot`` refuses unless it is present, the gateway has no live work, and the platform's
own shutdown command can be found. The request is written to the body journal first.
"""

from __future__ import annotations

import getpass
import json
import shutil
import subprocess
import time
from pathlib import Path

from hermes_cli.body import store
from hermes_constants import get_hermes_home

PERMISSION = "reboot.allow"


def permission_path(home: Path | None = None) -> Path:
    return (home or get_hermes_home()) / "body" / PERMISSION


def permitted(home: Path | None = None) -> bool:
    return permission_path(home).is_file()


def allow(home: Path | None = None, *, now: int | None = None) -> dict:
    path = permission_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"allowed": True, "set_at": int(now if now is not None else time.time()), "user": getpass.getuser()}
    tmp = path.with_name(f".{PERMISSION}.tmp")
    tmp.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)
    return record


def revoke(home: Path | None = None) -> bool:
    try:
        permission_path(home).unlink()
    except FileNotFoundError:
        return False
    return True


def live_sessions(home: Path) -> int:
    """How many turns, cron jobs or delegations the gateway serving ``home`` is running now."""
    from hermes_cli.gateway_lifecycle_guards import live_work

    work = live_work(home)
    if not isinstance(work, dict):
        return 0
    units = [unit for unit in work.get("active_work") or [] if isinstance(unit, dict)]
    return max(len(units), int(work.get("active_agents") or 0))


def shutdown_command() -> list[str]:
    """The platform's own reboot command: the one an operator would type."""
    for candidate in ("/sbin/shutdown", "/usr/sbin/shutdown"):
        if Path(candidate).is_file():
            return [candidate, "-r", "now"]
    systemctl = shutil.which("systemctl")
    if systemctl:
        return [systemctl, "reboot"]
    raise ValueError("No shutdown or systemctl command found. Reboot this host from its console.")


def request(reason: str = "", *, home: Path | None = None, run=subprocess.run) -> dict:
    """Record and start a host reboot. Refuses without the permission or with live work."""
    home = home or get_hermes_home()
    if not permitted(home):
        raise PermissionError("Self-reboot is not permitted for this profile. "
                              "An operator can allow it with: eva host reboot --allow")
    busy = live_sessions(home)
    if busy:
        raise ValueError(f"The gateway is running {busy} live session(s). Reboot after they finish.")
    command = shutdown_command()
    folder = home / "body"
    now = int(time.time())
    with store.exclusive(folder, maintenance=True):
        store.journal(folder, now, [f"Reboot requested: {reason.strip() or 'no reason given'}."])
    result = run(command, stdin=subprocess.DEVNULL, timeout=60, check=False)
    return {"command": command, "reason": reason.strip(), "at": now, "returncode": result.returncode}
