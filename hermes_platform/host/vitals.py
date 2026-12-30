"""Read-only health of the machine running this process: the host as Eva's body.

Static hardware facts come from :mod:`hermes_platform.host.facts`; live readings (CPU, memory,
disk, battery, thermals, network, process count) come from ``psutil``. Every sensor degrades to an
unavailable reading (``None`` / empty) instead of raising, so a host without a battery or a
container without a temperature sensor still reports everything else. Nothing here reads
environment variables, spawns a subprocess or touches the network.
"""

from __future__ import annotations

import logging
import math
import os
import shutil
import socket
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import TypeVar

from hermes_platform.host import facts

logger = logging.getLogger(__name__)

T = TypeVar("T")

_GIB = 2**30
_CPU_SAMPLE_SECONDS = 0.1
_MAX_HOSTNAME_CHARS = 128

MEMORY_PRESSURE_PERCENT = 90.0
DISK_PRESSURE_PERCENT = 90.0
LOW_DISK_FREE_BYTES = 1 * _GIB
LOW_BATTERY_PERCENT = 15
HOT_TEMPERATURE_C = 85.0
LOAD_PER_CORE_LIMIT = 2.0


@dataclass(frozen=True)
class MemoryReading:
    total_bytes: int | None = None
    available_bytes: int | None = None
    percent_used: float | None = None
    swap_total_bytes: int | None = None
    swap_percent_used: float | None = None


@dataclass(frozen=True)
class DiskReading:
    path: str
    total_bytes: int | None = None
    free_bytes: int | None = None
    percent_used: float | None = None


@dataclass(frozen=True)
class BatteryReading:
    available: bool = False
    percent: int | None = None
    plugged: bool | None = None

    @property
    def charging(self) -> bool:
        return bool(self.plugged)


@dataclass(frozen=True)
class NetworkReading:
    interfaces_up: int = 0
    bytes_received: int | None = None
    bytes_sent: int | None = None


@dataclass(frozen=True)
class HostVitals:
    hostname: str
    uptime_seconds: float | None
    load_average: tuple[float, float, float] | None
    cpu_count: int | None
    cpu_percent: float | None
    memory: MemoryReading
    disks: tuple[DiskReading, ...]
    battery: BatteryReading
    temperature_c: float | None
    network: NetworkReading
    processes: int | None
    is_root: bool
    warnings: tuple[str, ...] = ()
    root_access_acknowledged: bool = False


def _psutil():
    """Import the optional sensor library at call time so importing this module stays stdlib-only."""
    try:
        import psutil
    except ImportError:
        return None
    return psutil


def _attempt(label: str, reader: Callable[[], T], fallback: T) -> T:
    """Run one sensor read, degrading to ``fallback`` with a debug traceback on any failure."""
    try:
        return reader()
    except Exception as exc:
        logger.debug("Host vital %s unavailable: %s", label, exc, exc_info=True)
        return fallback


def _finite(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _byte_count(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = _finite(value)
    if number is None or number < 0:
        return None
    return int(value)


def _clamp_percent(value) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return max(0.0, min(100.0, number))


def _used_percent(total: int | None, available: int | None) -> float | None:
    if total is None or available is None or total <= 0:
        return None
    return _clamp_percent((total - available) / total * 100.0)


def _int_percent(value) -> int | None:
    number = _clamp_percent(value)
    return None if number is None else round(number)


def _rounded(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(float(value), digits)


def hostname() -> str:
    """This machine's hostname, sanitized to one clipped line."""
    raw = _attempt("hostname", socket.gethostname, "")
    return facts.one_line(raw if isinstance(raw, str) else "", _MAX_HOSTNAME_CHARS)


def uptime_seconds() -> float | None:
    """Seconds since boot, or None when the OS cannot report it."""
    psutil = _psutil()
    if psutil is None:
        return None
    boot = _finite(_attempt("boot time", lambda: psutil.boot_time(), None))
    if boot is None or boot <= 0:
        return None
    elapsed = time.time() - boot
    return elapsed if math.isfinite(elapsed) and elapsed >= 0 else None


def load_average() -> tuple[float, float, float] | None:
    """The 1/5/15-minute load averages; None on platforms without ``os.getloadavg`` (Windows).

    ``os.getloadavg`` is used rather than ``psutil.getloadavg`` because psutil emulates it on
    Windows by blocking a worker thread for five seconds.
    """
    getloadavg = getattr(os, "getloadavg", None)
    if getloadavg is None:
        return None
    raw = _attempt("load average", getloadavg, None)
    if not isinstance(raw, (tuple, list)) or len(raw) < 3:
        return None
    first, second, third = (_finite(value) for value in raw[:3])
    if first is None or second is None or third is None:
        return None
    return (first, second, third)


def cpu_percent(sample_seconds: float = _CPU_SAMPLE_SECONDS) -> float | None:
    """CPU busy percentage over one short sample, clamped to 0-100."""
    psutil = _psutil()
    if psutil is None:
        return None
    raw = _attempt("cpu percent", lambda: psutil.cpu_percent(interval=sample_seconds), None)
    return _clamp_percent(raw)


def memory() -> MemoryReading:
    """Physical memory and swap usage; fields the OS cannot report stay None."""
    psutil = _psutil()
    if psutil is None:
        return MemoryReading()
    virtual = _attempt("memory", lambda: psutil.virtual_memory(), None)
    total = _byte_count(getattr(virtual, "total", None))
    available = _byte_count(getattr(virtual, "available", None))
    percent = _clamp_percent(getattr(virtual, "percent", None))
    if percent is None:
        percent = _used_percent(total, available)
    swap = _attempt("swap", lambda: psutil.swap_memory(), None)
    swap_total = _byte_count(getattr(swap, "total", None))
    swap_percent = _clamp_percent(getattr(swap, "percent", None))
    if swap_percent is None:
        swap_percent = _used_percent(swap_total, _byte_count(getattr(swap, "free", None)))
    return MemoryReading(
        total_bytes=total,
        available_bytes=available,
        percent_used=percent,
        swap_total_bytes=swap_total,
        swap_percent_used=swap_percent,
    )


def disk_usage(path: str) -> DiskReading:
    """Usage for one filesystem path; an unreadable path yields an empty reading."""
    usage = _attempt(f"disk {path}", lambda: shutil.disk_usage(path), None)
    total = _byte_count(getattr(usage, "total", None))
    free = _byte_count(getattr(usage, "free", None))
    return DiskReading(
        path=path,
        total_bytes=total,
        free_bytes=free,
        percent_used=_used_percent(total, free),
    )


def battery() -> BatteryReading:
    """Battery charge and AC state; unavailable on desktops, servers and VMs."""
    psutil = _psutil()
    if psutil is None:
        return BatteryReading()
    sensors = getattr(psutil, "sensors_battery", None)
    if sensors is None:
        return BatteryReading()
    reading = _attempt("battery", sensors, None)
    if reading is None:
        return BatteryReading()
    plugged = getattr(reading, "power_plugged", None)
    return BatteryReading(
        available=True,
        percent=_int_percent(getattr(reading, "percent", None)),
        plugged=None if plugged is None else bool(plugged),
    )


def _max_temperature(psutil) -> float | None:
    groups = psutil.sensors_temperatures()
    if not isinstance(groups, dict):
        return None
    readings = []
    for entries in groups.values():
        for entry in entries or ():
            current = _finite(getattr(entry, "current", None))
            if current is not None and -273.15 < current < 1000.0:
                readings.append(current)
    return max(readings) if readings else None


def temperature_celsius() -> float | None:
    """Hottest readable sensor temperature in Celsius, or None when no sensor exists."""
    psutil = _psutil()
    if psutil is None:
        return None
    return _attempt("temperature", lambda: _max_temperature(psutil), None)


def _interfaces_up(psutil) -> int:
    rows = psutil.net_if_stats()
    return sum(1 for row in rows.values() if getattr(row, "isup", False))


def _network_bytes(psutil) -> tuple[int | None, int | None]:
    row = psutil.net_io_counters()
    if row is None:
        return (None, None)
    return (_byte_count(getattr(row, "bytes_recv", None)), _byte_count(getattr(row, "bytes_sent", None)))


def network() -> NetworkReading:
    """Count of up interfaces and cumulative bytes moved; each half degrades independently."""
    psutil = _psutil()
    if psutil is None:
        return NetworkReading()
    interfaces = _attempt("network interfaces", lambda: _interfaces_up(psutil), 0)
    received, sent = _attempt("network counters", lambda: _network_bytes(psutil), (None, None))
    return NetworkReading(interfaces_up=interfaces, bytes_received=received, bytes_sent=sent)


def process_count() -> int | None:
    """Number of processes on this host, or None when it cannot be read."""
    psutil = _psutil()
    if psutil is None:
        return None
    count = _attempt("processes", lambda: len(psutil.pids()), None)
    return count if count is not None and count >= 0 else None


def _disk_warnings(disk: DiskReading) -> list[str]:
    path = facts.one_line(disk.path, 200)
    if disk.percent_used is not None and disk.percent_used >= DISK_PRESSURE_PERCENT:
        return [f"Disk almost full: {path} at {disk.percent_used:.0f}% used (threshold {DISK_PRESSURE_PERCENT:.0f}%)."]
    if disk.free_bytes is not None and disk.free_bytes < LOW_DISK_FREE_BYTES:
        free_gib = disk.free_bytes / _GIB
        return [f"Disk space low: {path} has {free_gib:.1f} GiB free (minimum {LOW_DISK_FREE_BYTES // _GIB} GiB)."]
    return []


def acknowledge_root(reading: HostVitals) -> HostVitals:
    """A profile's explicit acknowledgement changes the alert, never the observed UID."""
    if not reading.is_root:
        return reading
    acknowledged = replace(reading, root_access_acknowledged=True)
    return replace(acknowledged, warnings=vitals_warnings(acknowledged))


def vitals_warnings(vitals: HostVitals) -> tuple[str, ...]:
    """Deterministic stability and security warnings derived from one reading."""
    warnings: list[str] = []
    if vitals.is_root and not vitals.root_access_acknowledged:
        warnings.append("Running as root (effective UID 0): privileged local execution; verify the target and scope.")
    memory_percent = vitals.memory.percent_used
    if memory_percent is not None and memory_percent >= MEMORY_PRESSURE_PERCENT:
        warnings.append(f"Memory pressure: {memory_percent:.0f}% of RAM in use (threshold {MEMORY_PRESSURE_PERCENT:.0f}%).")
    for disk in vitals.disks:
        warnings.extend(_disk_warnings(disk))
    battery = vitals.battery
    if (battery.available and battery.percent is not None and not battery.charging
            and battery.percent <= LOW_BATTERY_PERCENT):
        warnings.append(f"Battery low: {battery.percent}% on battery power (threshold {LOW_BATTERY_PERCENT}%).")
    if vitals.temperature_c is not None and vitals.temperature_c >= HOT_TEMPERATURE_C:
        warnings.append(f"Host running hot: {vitals.temperature_c:.0f} C (threshold {HOT_TEMPERATURE_C:.0f} C).")
    if vitals.load_average is not None and vitals.cpu_count is not None and vitals.cpu_count > 0:
        load_per_core = vitals.load_average[0] / vitals.cpu_count
        if load_per_core >= LOAD_PER_CORE_LIMIT:
            warnings.append(
                f"High load: {vitals.load_average[0]:.2f} over {vitals.cpu_count} cores "
                f"({load_per_core:.1f} per core, threshold {LOAD_PER_CORE_LIMIT:.1f})."
            )
    return tuple(warnings)


def read_host_vitals(disk_paths: Iterable[str] = ()) -> HostVitals:
    """Take one full reading of the host. ``disk_paths`` is deduplicated and empty paths dropped."""
    unique_paths = tuple(dict.fromkeys(path for path in disk_paths if path))
    vitals = HostVitals(
        hostname=hostname(),
        uptime_seconds=uptime_seconds(),
        load_average=load_average(),
        cpu_count=facts.cpu_count(),
        cpu_percent=cpu_percent(),
        memory=memory(),
        disks=tuple(disk_usage(path) for path in unique_paths),
        battery=battery(),
        temperature_c=temperature_celsius(),
        network=network(),
        processes=process_count(),
        is_root=facts.is_root(),
    )
    return replace(vitals, warnings=vitals_warnings(vitals))


def vitals_to_dict(vitals: HostVitals) -> dict:
    """JSON-ready shape of one reading (floats rounded so scripted diffs stay stable)."""
    return {
        "hostname": vitals.hostname,
        "uptime_seconds": _rounded(vitals.uptime_seconds),
        "load_average": [_rounded(value, 2) for value in vitals.load_average] if vitals.load_average else None,
        "cpu_count": vitals.cpu_count,
        "cpu_percent": _rounded(vitals.cpu_percent),
        "memory": {
            "total_bytes": vitals.memory.total_bytes,
            "available_bytes": vitals.memory.available_bytes,
            "percent_used": _rounded(vitals.memory.percent_used),
            "swap_total_bytes": vitals.memory.swap_total_bytes,
            "swap_percent_used": _rounded(vitals.memory.swap_percent_used),
        },
        "disks": [
            {
                "path": disk.path,
                "total_bytes": disk.total_bytes,
                "free_bytes": disk.free_bytes,
                "percent_used": _rounded(disk.percent_used),
            }
            for disk in vitals.disks
        ],
        "battery": {
            "available": vitals.battery.available,
            "percent": vitals.battery.percent,
            "plugged": vitals.battery.plugged,
        },
        "temperature_c": _rounded(vitals.temperature_c),
        "network": {
            "interfaces_up": vitals.network.interfaces_up,
            "bytes_received": vitals.network.bytes_received,
            "bytes_sent": vitals.network.bytes_sent,
        },
        "processes": vitals.processes,
        "is_root": vitals.is_root,
        **({"root_access_acknowledged": True} if vitals.root_access_acknowledged else {}),
        "warnings": list(vitals.warnings),
    }
