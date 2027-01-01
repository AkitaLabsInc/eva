"""EvaOS hardware observations. Keep interface addresses and free-form device labels out of history."""
from __future__ import annotations

import json
import os
import re
from collections.abc import Callable

_DEVICE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,30}[0-9]")
_HEADER = re.compile(r"^([a-zA-Z][a-zA-Z0-9_]{0,30}[0-9]): flags=[^<]*<([^>]+)>")
_MOUNT = re.compile(r"^\S+ on (.+) type (\S+) \(([^)]*)\)$")
_UNITS = {"degC": ("temperature_c", -273.15, 500), "RPM": ("fans_rpm", 0, 1_000_000)}


def _record_sensor(values: dict, device: str, row: object) -> None:
    if not isinstance(row, dict) or row.get("invalid") != 0:
        return
    index, units, value = row.get("index"), row.get("units"), row.get("cur-value")
    if not isinstance(index, str) or not re.fullmatch(r"sensor[0-9]{1,6}", index):
        return
    if not isinstance(units, str) or units not in _UNITS:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return
    target, low, high = _UNITS[units]
    if low <= value <= high:
        values[target][f"{device}.{index}"] = value


def environment(raw: str | None) -> dict | None:
    try:
        data = json.loads(raw or "")
    except (ValueError, RecursionError):
        return None
    devices = data.get("devices") if isinstance(data, dict) else None
    if not isinstance(devices, dict):
        return None
    values = {"temperature_c": {}, "fans_rpm": {}}
    for device, rows in devices.items():
        if isinstance(rows, list) and _DEVICE.fullmatch(device):
            for row in rows:
                _record_sensor(values, device, row)
    return values if any(values.values()) else None


def links(raw: str | None) -> dict[str, str] | None:
    """Only report explicit carrier states of enabled broadcast interfaces."""
    current = None
    result = {}
    for line in (raw or "").splitlines():
        if line and not line[0].isspace():
            current = None
            header = _HEADER.match(line)
            if header and {"UP", "BROADCAST"} <= set(header[2].split(",")):
                current = header[1]
        elif current and (match := re.fullmatch(r"\s*status:\s+(active|no carrier)\s*", line)):
            result[current] = match[1]
    return result or None


def file_table(raw: str | None) -> dict | None:
    match = re.search(r"(?m)^[ \t]*([0-9]{1,20})/([0-9]{1,20}) files[ \t]*$", raw or "")
    if not match or not (limit := int(match[2])):
        return None
    used = int(match[1])
    return {"used": used, "limit": limit, "percent": round(used * 100 / limit, 2)}


def _inodes(path: str) -> float | None:
    try:
        stats = os.statvfs(path)
    except OSError:
        return None
    if not 0 <= stats.f_ffree <= stats.f_files or not stats.f_files:
        return None
    return round((stats.f_files - stats.f_ffree) * 100 / stats.f_files, 2)


def mounts(raw: str | None, paths: tuple[str, ...]) -> dict[str, dict] | None:
    """Filesystem type and whether WAPBL journaling (log) is active, for the monitored mount points only."""
    if raw is None:
        return None
    result = {}
    for line in raw.splitlines():
        match = _MOUNT.match(line.strip())
        if match and match[1] in paths:
            options = [option.strip() for option in match[3].split(",") if option.strip()]
            result[match[1]] = {"type": match[2], "log": "log" in options}
    return result


def read(command: Callable[..., str | None], paths: tuple[str, ...]) -> dict:
    disks = (command("/sbin/sysctl", "-n", "hw.disknames") or "").split()
    # With no envsys drivers, envstat exits successfully and writes only to stderr.
    raw = command("/usr/sbin/envstat", "-j", stderr_if_empty=True)
    readings = environment(raw)
    status = "ok" if readings else "unavailable"
    if (raw or "").strip() == "envstat: no drivers registered":
        status = "no_drivers"
    # A malformed inventory must not manufacture a disk removal.
    complete = disks and all(_DEVICE.fullmatch(name) for name in disks)
    return {
        "disks": sorted(set(disks)) if complete else None,
        "links": links(command("/sbin/ifconfig", "-a")),
        "files": file_table(command("/usr/sbin/pstat", "-T")),
        "inodes_pct": {path: _inodes(path) for path in paths},
        "mounts": mounts(command("/sbin/mount"), paths),
        "environment": readings,
        "environment_status": status,
    }
