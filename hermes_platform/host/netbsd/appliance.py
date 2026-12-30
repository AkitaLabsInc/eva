"""Read-only evidence for commissioning the dedicated EvaOS appliance."""
from __future__ import annotations

import os
import re
import stat
from collections.abc import Iterable
from pathlib import Path

from hermes_platform.host.netbsd.sensors import command

_ENTRY = "*/2 * * * * /etc/rc.d/eva_body sample"
_MARKER = "# Eva body monitor (managed by scripts/netbsd_body.sh)"


def boot_order(raw: str | None, workers: Iterable[str]) -> bool | None:
    if raw is None:
        return None
    sequence = {Path(line).name: n for n, line in enumerate(raw.splitlines())}
    before = {"LOGIN", "savecore", *workers}
    if not before.union({"eva_body", "cron"}) <= sequence.keys():
        return False
    return max(sequence[name] for name in before) < sequence["eva_body"] < sequence["cron"]


def _order(workers: Iterable[str]) -> bool | None:
    try:
        scripts = sorted(str(p) for p in Path("/etc/rc.d").iterdir() if p.is_file() and not p.name.startswith("."))
    except OSError:
        return None
    return boot_order(command("/sbin/rcorder", *scripts), workers) if scripts else None


def _managed(name: str, settings: tuple[str, ...]) -> bool | None:
    # Compare literal installer settings. Never source a shell fragment to discover its policy.
    path = Path("/etc/rc.conf.d") / name
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or info.st_size > 4096:
            return False
        lines = path.read_text(errors="replace").splitlines()
    except FileNotFoundError:
        return False
    except OSError:
        return None
    return (len(lines) == len(settings) + 1 and lines[0] == _MARKER
            and all(re.fullmatch(pattern, line) for pattern, line in zip(settings, lines[1:])))


def _archive() -> bool | None:
    directory = Path("/srv/crash")
    reserve = directory / "minfree"
    try:
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
            return False
        policy = reserve.lstat()
        if not stat.S_ISREG(policy.st_mode) or policy.st_size > 32:
            return False
        value = reserve.read_text(errors="replace").strip()
        disk = os.statvfs(directory)
    except FileNotFoundError:
        return False
    except OSError:
        return None
    return bool(re.fullmatch(r"[0-9]+", value) and disk.f_bavail * disk.f_frsize > int(value) * 1024)


def inspect(home: Path, workers: Iterable[str]) -> dict[str, bool | None]:
    table = command("/usr/bin/crontab", "-u", "root", "-l")
    dumping = command("/sbin/sysctl", "-n", "kern.dump_on_panic")
    return {
        "profile": home.resolve() == Path("/srv/eva-home").resolve(),
        "storage": os.path.ismount("/srv"),
        "launcher": os.access("/root/.local/bin/eva", os.X_OK),
        "monitor": _managed("eva_body", ("eva_body=YES", "eva_body_heal=(YES|NO)", "eva_body_inbox=(YES|NO)")),
        "order": _order(workers),
        "cron": command("/etc/rc.d/cron", "status") is not None,
        "schedule": table.splitlines().count(_ENTRY) == 1 if table is not None else None,
        "sampling": Path("/var/run/eva_body.enabled").is_file() and os.access("/etc/rc.d/eva_body", os.X_OK),
        "dump_device": bool(command("/sbin/swapctl", "-z")),
        "dump_on_panic": dumping.strip() == "1" if dumping else None,
        "savecore": _managed("savecore", ("savecore=YES", 'savecore_flags="-z"', 'savecore_dir="/srv/crash"')),
        "archive": _archive(),
    }
