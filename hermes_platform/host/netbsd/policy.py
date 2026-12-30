"""Restrict the two optional diagnostic exceptions on a managed EvaOS firewall."""
from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from hermes_platform.host.netbsd import guard, logs, operations, sensors
from utils.files import atomic_write_text

_DIAGNOSTICS = """    pass in family inet4 proto icmp icmp-type echo all
    pass in proto udp to any port 33434-33600
"""
_RESTRICTED = "    # EvaOS inbound diagnostics restricted\n"
_MANAGEMENT = '    pass stateful in on $ext_if proto tcp from any to $ext_addrs port ssh apply "log"\n'


def restricted(original: str) -> str:
    """Only remove the two exact appliance allowances. Leave management and DHCP untouched."""
    if (not original.startswith("# >>> eva appliance >>>\n") or not original.endswith("# <<< eva appliance <<<\n")
            or original.count("# >>> eva appliance >>>") != 1 or original.count("# <<< eva appliance <<<") != 1
            or original.count(_MANAGEMENT) != 1 or original.count('    ruleset "blocklistd"\n') != 1):
        raise ValueError("Expected the managed EvaOS policy with SSH and blocklistd.")
    if original.count(_RESTRICTED) == 1 and _DIAGNOSTICS not in original:
        return original
    if original.count(_DIAGNOSTICS) != 1 or _RESTRICTED in original:
        raise ValueError("No unique appliance diagnostic exceptions. Review the policy locally.")
    return original.replace(_DIAGNOSTICS, _RESTRICTED)


def _replace(path: Path, expected: str, content: str) -> None:
    def unchanged() -> None:
        if path.is_symlink() or path.read_bytes() != expected.encode():
            raise ValueError("Firewall configuration changed during maintenance. Review it locally.")

    atomic_write_text(path, content, preserve_mode=True, fsync_dir=True, before_replace=unchanged)


def install(path: Path, folder: Path, original: str, candidate: str, reload_and_verify: Callable[[Path], bool]) -> str:
    backup = folder / f"npf-{time.time_ns()}.conf"
    atomic_write_text(backup, original, mode=0o600, fsync_dir=True)
    if backup.read_bytes() != original.encode():
        raise ValueError("Firewall backup did not verify.")
    _replace(path, original, candidate)
    if reload_and_verify(path):
        return backup.name
    _replace(path, candidate, original)
    if reload_and_verify(path):
        raise ValueError("Firewall change did not verify. Original policy restored.")
    raise ValueError("Original file restored but the loaded policy is unverified. Check the console now.")


def _reload(path: Path) -> bool:
    if sensors.command("/sbin/npfctl", "reload", str(path), timeout=20) is None:
        return False
    current = sensors.firewall()
    return current["state"] == "active" and current["guard"] == {"hook": True, "policy_match": True}


def _ready(path: Path) -> None:
    if not guard.trusted_policy(path) or operations.firewall(False)["state"] != "active":
        raise ValueError("A matching, active, root-managed NPF policy is required.")
    if logs.blocklistd() != 0:
        raise ValueError("Active or unreadable blocklistd entries. Leave dynamic rules in place.")


def restrict(folder: Path, apply: bool) -> dict:
    path = Path("/etc/npf.conf")
    _ready(path)
    original = path.read_bytes().decode()
    candidate = restricted(original)
    if original == candidate:
        return {"action": "none", "restricted": True}
    with tempfile.TemporaryDirectory(prefix="eva-npf-") as staging:
        proposal = Path(staging) / "npf.conf"
        proposal.write_text(candidate, encoding="utf-8")
        checked = sensors.command("/sbin/npfctl", "validate", str(proposal))
        if guard.policy_status(checked, checked)["hook"] is not True:
            raise ValueError("NPF rejected the candidate or its blocklistd hook is missing.")
    if not apply:
        return {"action": "remove inbound IPv4 echo and UDP 33434-33600 exceptions", "validated": True}
    _ready(path)
    return {"restricted": True, "backup": install(path, folder, original, candidate, _reload)}
