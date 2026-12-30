"""Read-only evidence for commissioning the dedicated EvaOS appliance."""
from __future__ import annotations

import os
import re
import stat
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from hermes_platform.host.netbsd.sensors import command

_ENTRY = "*/2 * * * * /etc/rc.d/eva_body sample"
_MARKER = "# Eva body monitor (managed by scripts/netbsd_body.sh)"
_MONITOR = ("eva_body=YES", "eva_body_heal=(YES|NO)", "eva_body_inbox=(YES|NO)")
_POLICIES = {"observe": (), "heal": ("--heal",), "inbox": ("--inbox",), "both": ("--heal", "--inbox")}
_DRIFT = {"policy", "service", "savecore", "archive", "schedule"}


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


def _settings(path: Path, settings: tuple[str, ...], *, live: bool) -> list[str]:
    # Compare literal installer settings. Never source a shell fragment to discover its policy.
    info = path.lstat()
    trusted = not live or (info.st_uid == 0 and not info.st_mode & 0o022)
    if not stat.S_ISREG(info.st_mode) or info.st_size > 4096 or not trusted or path.resolve() != path:
        raise ValueError(f"Review ownership and permissions on {path}.")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if (len(lines) != len(settings) + 1 or lines[0] != _MARKER
            or not all(re.fullmatch(pattern, line) for pattern, line in zip(settings, lines[1:]))):
        raise ValueError(f"Preserving unrecognized settings in {path}. Review the file before setup.")
    return lines[1:]


def _managed(name: str, settings: tuple[str, ...]) -> bool | None:
    try:
        _settings(Path("/etc/rc.conf.d") / name, settings, live=True)
    except (FileNotFoundError, ValueError):
        return False
    except OSError:
        return None
    return True


def inbox_enabled() -> bool:
    """Recheck the installed policy at each live crossing, including after a downgrade."""
    try:
        settings = _settings(Path("/etc/rc.conf.d/eva_body"), _MONITOR, live=True)
    except (OSError, ValueError):
        return False
    return settings[-1] == "eva_body_inbox=YES"


@dataclass(frozen=True)
class Installer:
    """Use the stock appliance installer for both staging and live verification."""

    script: Path
    stage: Path | None

    def policy(self) -> str | None:
        path = (self.stage or Path("/")) / "etc/rc.conf.d/eva_body"
        try:
            _, heal, inbox = _settings(path, _MONITOR, live=self.stage is None)
        except FileNotFoundError:
            return None
        flags = tuple(flag for flag, line in zip(("--heal", "--inbox"), (heal, inbox)) if line.endswith("=YES"))
        return next(name for name, options in _POLICIES.items() if options == flags)

    def _run(self, policy: str, *, check: bool) -> subprocess.CompletedProcess:
        args = ["/bin/sh", str(self.script), *_POLICIES[policy]]
        if self.stage is not None:
            args.extend(["--root", str(self.stage)])
        if check:
            args.append("--check")
        try:
            return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  errors="replace", timeout=30 if check else 900, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Setup timed out. Inspect the managed files and service status before retrying.") from exc

    def changes(self, policy: str) -> list[str]:
        result = self._run(policy, check=True)
        if result.returncode == 0:
            return []
        changes = [line.removeprefix("drift: ") for line in result.stdout.splitlines() if line.startswith("drift: ")]
        if result.returncode == 1 and changes and set(changes) <= _DRIFT:
            return changes
        detail = result.stderr.strip().splitlines()
        raise ValueError(detail[-1] if detail else "Could not check the EvaOS installation.")

    def install(self, policy: str) -> None:
        if self._run(policy, check=False).returncode:
            raise ValueError("Installer failed. Inspect the gateway, monitor and /var/backups/evaos before retrying.")
        if self.changes(policy) or self.policy() != policy:
            raise ValueError("EvaOS installation did not verify. Review the managed files and root schedule.")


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
        "monitor": _managed("eva_body", _MONITOR),
        "order": _order(workers),
        "cron": command("/etc/rc.d/cron", "status") is not None,
        "schedule": table.splitlines().count(_ENTRY) == 1 if table is not None else None,
        "sampling": Path("/var/run/eva_body.enabled").is_file() and os.access("/etc/rc.d/eva_body", os.X_OK),
        "dump_device": bool(command("/sbin/swapctl", "-z")),
        "dump_on_panic": dumping.strip() == "1" if dumping else None,
        "savecore": _managed("savecore", ("savecore=YES", 'savecore_flags="-z"', 'savecore_dir="/srv/crash"')),
        "archive": _archive(),
    }
