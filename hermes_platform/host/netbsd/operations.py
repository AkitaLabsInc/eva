"""NetBSD maintenance actions with fixed command arguments and observable postconditions."""
from __future__ import annotations

import re
import stat
from pathlib import Path

from hermes_platform.host.netbsd import sensors


def trusted_directory(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022 and path.resolve() == path


def filter_enabled() -> bool:
    config = sensors.command("/etc/rc.d/npf", "rcvar") or ""
    return bool(re.search(r"(?im)^npf=(yes|true|on|1)$", config))


def _policy() -> dict:
    policy = sensors.firewall()
    if policy["state"] not in ("active", "inactive") or not filter_enabled():
        raise ValueError("NPF state unknown or disabled in rc.conf. Inspect locally.")
    if policy["guard"] != {"hook": True, "policy_match": True}:
        raise ValueError("Check the loaded policy, blocklistd hook and validated /etc/npf.conf before rearming NPF.")
    return policy


def firewall(apply: bool) -> dict:
    """Re-enable inspection of the already loaded, validated policy. No reload or flush."""
    before = _policy()["state"]
    if not apply or before == "active":
        return {"state": before, "action": "start" if before == "inactive" else "none"}
    if sensors.command("/sbin/npfctl", "start") is None or _policy()["state"] != "active":
        raise ValueError("NPF start did not verify. Check the local console.")
    return {"state": "active", "action": "started"}


def packages(apply: bool) -> dict:
    """Refresh only the pkgsrc index on apply. A package transaction is separate."""
    if apply and sensors.command("/usr/pkg/bin/pkgin", "update", timeout=300) is None:
        raise ValueError("pkgin index refresh failed.")
    report = sensors.command("/usr/pkg/bin/pkgin", "-n", "upgrade", timeout=120)
    if not report:
        raise ValueError("No package plan available. Inspect pkgin locally.")
    pending = "nothing to do." not in report.lower()
    return {"index_refreshed": apply, "review_upgrade": pending, "packages_changed": False}
