"""Deep live telemetry of the machine running this process: the host's senses in long form.

:mod:`hermes_platform.host.vitals` is the headline reading every surface shares; this module is
the long form — topology and per-core busy %, frequency, cumulative CPU time split and load, every
physical-memory and swap field ``psutil`` reports, every mounted filesystem with usage and I/O
counters, each network interface with its counters and state, every thermal and fan sensor, the
battery detail, the busiest processes, the GPU driver and the boot time.

Readings come from ``psutil`` and the cached host facts; every sensor degrades to ``None`` or an
empty collection instead of raising, so a container without a thermometer or a host without
battery still reports the rest. Values are ints, rounded floats, booleans and short sanitized
strings — ready for JSON as they are. Nothing here reads environment variables, spawns a
subprocess or touches the network.
"""

from __future__ import annotations

import time
from typing import Any

from hermes_platform.host import facts, vitals

_MAX_PARTITIONS = 32
_MAX_DISKS = 32
_MAX_INTERFACES = 32
_MAX_TEMPERATURES = 64
_MAX_FANS = 32
_MAX_PROCESSES = 5

_EMPTY_BATTERY: dict[str, Any] = {
    "available": False,
    "percent": None,
    "plugged": None,
    "seconds_left": None,
}


def _nonneg_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = vitals._finite(value)
    if number is None or number < 0:
        return None
    return int(number)


def _mhz(value: Any) -> int | None:
    number = vitals._finite(value)
    return round(number) if number is not None and number > 0 else None


def _temperature(value: Any) -> float | None:
    number = vitals._finite(value)
    if number is None or not -273.15 < number < 1000.0:
        return None
    return round(number, 1)


def _field(source: Any, name: str) -> Any:
    return getattr(source, name, None) if source is not None else None


def cpu_readings(sample_seconds: float | None = None) -> dict[str, Any]:
    """Topology, live busy %, per-core split, frequency, cumulative time split and load."""
    ps = vitals._psutil()
    logical = facts.cpu_count()
    physical = (
        vitals._attempt("physical cpu count", lambda: ps.cpu_count(logical=False), None)
        if ps is not None
        else None
    )
    cpu: dict[str, Any] = {
        "logical_count": logical,
        "physical_count": physical if isinstance(physical, int) and physical > 0 else None,
        "percent": None,
        "per_core_percent": [],
        "frequency_mhz": None,
        "times_seconds": {},
        "times_percent": {},
        "load_average": None,
        "load_per_core": None,
    }
    load = vitals.load_average()
    if load is not None:
        cpu["load_average"] = [vitals._rounded(value, 2) for value in load]
        if isinstance(logical, int) and logical > 0:
            cpu["load_per_core"] = vitals._rounded(load[0] / logical, 2)
    if ps is None:
        return cpu
    interval = vitals._CPU_SAMPLE_SECONDS if sample_seconds is None else sample_seconds
    per_core = vitals._attempt(
        "per-core cpu percent", lambda: ps.cpu_percent(interval=interval, percpu=True), None
    )
    cores = [vitals._clamp_percent(value) for value in per_core] if isinstance(per_core, list) else []
    valid = [value for value in cores if value is not None]
    if valid:
        cpu["per_core_percent"] = [vitals._rounded(value) for value in valid]
        cpu["percent"] = vitals._rounded(sum(valid) / len(valid))
    frequency = vitals._attempt("cpu frequency", lambda: ps.cpu_freq(), None)
    if frequency is not None:
        cpu["frequency_mhz"] = {
            "current": _mhz(_field(frequency, "current")),
            "min": _mhz(_field(frequency, "min")),
            "max": _mhz(_field(frequency, "max")),
        }
    times = vitals._attempt("cpu times", lambda: ps.cpu_times(), None)
    seconds: dict[str, float] = {}
    for name in getattr(times, "_fields", ()) if times is not None else ():
        number = vitals._finite(getattr(times, name, None))
        if number is not None and number >= 0:
            seconds[str(name)] = round(number, 1)
    if seconds:
        cpu["times_seconds"] = seconds
        total = sum(seconds.values())
        if total > 0:
            cpu["times_percent"] = {
                name: round(value / total * 100.0, 1) for name, value in seconds.items()
            }
    return cpu


def memory_detail() -> dict[str, Any]:
    """Every physical-memory and swap field psutil reports; unavailable fields stay None."""
    memory: dict[str, Any] = {
        "total_bytes": None,
        "available_bytes": None,
        "used_bytes": None,
        "free_bytes": None,
        "percent_used": None,
        "active_bytes": None,
        "inactive_bytes": None,
        "buffers_bytes": None,
        "cached_bytes": None,
        "shared_bytes": None,
        "slab_bytes": None,
        "swap_total_bytes": None,
        "swap_used_bytes": None,
        "swap_free_bytes": None,
        "swap_percent_used": None,
        "swap_in_bytes": None,
        "swap_out_bytes": None,
    }
    ps = vitals._psutil()
    if ps is None:
        return memory
    virtual = vitals._attempt("memory", lambda: ps.virtual_memory(), None)
    if virtual is not None:
        for key, attribute in (
            ("total_bytes", "total"),
            ("available_bytes", "available"),
            ("used_bytes", "used"),
            ("free_bytes", "free"),
            ("active_bytes", "active"),
            ("inactive_bytes", "inactive"),
            ("buffers_bytes", "buffers"),
            ("cached_bytes", "cached"),
            ("shared_bytes", "shared"),
            ("slab_bytes", "slab"),
        ):
            memory[key] = vitals._byte_count(getattr(virtual, attribute, None))
        memory["percent_used"] = vitals._clamp_percent(getattr(virtual, "percent", None))
        if memory["percent_used"] is None:
            memory["percent_used"] = vitals._used_percent(
                memory["total_bytes"], memory["available_bytes"]
            )
    swap = vitals._attempt("swap", lambda: ps.swap_memory(), None)
    if swap is not None:
        memory["swap_total_bytes"] = vitals._byte_count(getattr(swap, "total", None))
        memory["swap_used_bytes"] = vitals._byte_count(getattr(swap, "used", None))
        memory["swap_free_bytes"] = vitals._byte_count(getattr(swap, "free", None))
        memory["swap_percent_used"] = vitals._clamp_percent(getattr(swap, "percent", None))
        memory["swap_in_bytes"] = vitals._byte_count(getattr(swap, "sin", None))
        memory["swap_out_bytes"] = vitals._byte_count(getattr(swap, "sout", None))
    return memory


def disk_partitions(limit: int = _MAX_PARTITIONS) -> list[dict[str, Any]]:
    """Every mounted filesystem psutil considers physical, with usage, sorted by mountpoint."""
    ps = vitals._psutil()
    if ps is None:
        return []
    partitions = vitals._attempt(
        "disk partitions", lambda: list(ps.disk_partitions(all=False)), []
    )
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for partition in partitions or []:
        mountpoint = str(getattr(partition, "mountpoint", "") or "").strip()
        if not mountpoint or mountpoint in seen:
            continue
        seen.add(mountpoint)
        usage = vitals.disk_usage(mountpoint)
        used = None
        if usage.total_bytes is not None and usage.free_bytes is not None:
            used = max(0, usage.total_bytes - usage.free_bytes)
        opts = str(getattr(partition, "opts", "") or "")
        rows.append(
            {
                "device": facts.one_line(str(getattr(partition, "device", "") or ""), 120),
                "mountpoint": facts.one_line(mountpoint, 200),
                "fstype": facts.one_line(str(getattr(partition, "fstype", "") or ""), 40),
                "readonly": "ro" in opts.split(","),
                "total_bytes": usage.total_bytes,
                "used_bytes": used,
                "free_bytes": usage.free_bytes,
                "percent_used": vitals._rounded(usage.percent_used),
            }
        )
    rows.sort(key=lambda row: row["mountpoint"])
    return rows[:limit]


_DISK_IO_FIELDS = (
    ("read_count", "read_count", _nonneg_int),
    ("write_count", "write_count", _nonneg_int),
    ("read_bytes", "read_bytes", vitals._byte_count),
    ("write_bytes", "write_bytes", vitals._byte_count),
    ("read_time_ms", "read_time", _nonneg_int),
    ("write_time_ms", "write_time", _nonneg_int),
    ("busy_time_ms", "busy_time", _nonneg_int),
)


def disk_io(limit: int = _MAX_DISKS) -> dict[str, dict[str, Any]]:
    """Per-disk I/O counters (counts, bytes and time in ms); ``{}`` when psutil has none."""
    ps = vitals._psutil()
    if ps is None:
        return {}
    counters = vitals._attempt("disk io", lambda: ps.disk_io_counters(perdisk=True), None)
    if not isinstance(counters, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for name in sorted(counters)[:limit]:
        row = counters[name]
        out[facts.one_line(str(name), 64)] = {
            key: convert(getattr(row, attribute, None))
            for key, attribute, convert in _DISK_IO_FIELDS
        }
    return out


def _duplex(value: Any) -> str | None:
    # psutil.NIC_DUPLEX_HALF == 1, psutil.NIC_DUPLEX_FULL == 2, NIC_DUPLEX_UNKNOWN == 0.
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return {1: "half", 2: "full"}.get(value)


def _interface_row(stat: Any, counters: Any) -> dict[str, Any]:
    return {
        "isup": None if stat is None else bool(getattr(stat, "isup", False)),
        "speed_mbps": _nonneg_int(_field(stat, "speed")) or None,
        "mtu": _nonneg_int(_field(stat, "mtu")) or None,
        "duplex": _duplex(_field(stat, "duplex")),
        "bytes_sent": vitals._byte_count(_field(counters, "bytes_sent")),
        "bytes_recv": vitals._byte_count(_field(counters, "bytes_recv")),
        "packets_sent": _nonneg_int(_field(counters, "packets_sent")),
        "packets_recv": _nonneg_int(_field(counters, "packets_recv")),
        "errors_in": _nonneg_int(_field(counters, "errin")),
        "errors_out": _nonneg_int(_field(counters, "errout")),
        "drops_in": _nonneg_int(_field(counters, "dropin")),
        "drops_out": _nonneg_int(_field(counters, "dropout")),
    }


_NET_COUNTER_FIELDS = (
    ("bytes_sent", "bytes_sent", vitals._byte_count),
    ("bytes_recv", "bytes_recv", vitals._byte_count),
    ("packets_sent", "packets_sent", _nonneg_int),
    ("packets_recv", "packets_recv", _nonneg_int),
    ("errors_in", "errin", _nonneg_int),
    ("errors_out", "errout", _nonneg_int),
    ("drops_in", "dropin", _nonneg_int),
    ("drops_out", "dropout", _nonneg_int),
)


def network_interfaces(limit: int = _MAX_INTERFACES) -> dict[str, Any]:
    """Per-interface state and traffic plus the machine-wide totals."""
    ps = vitals._psutil()
    if ps is None:
        return {"interfaces": {}, "totals": None}
    stats = vitals._attempt("network interfaces", lambda: ps.net_if_stats(), None)
    counters = vitals._attempt("network io", lambda: ps.net_io_counters(pernic=True), None)
    stats = stats if isinstance(stats, dict) else {}
    counters = counters if isinstance(counters, dict) else {}
    interfaces: dict[str, dict[str, Any]] = {}
    for name in sorted(set(stats) | set(counters))[:limit]:
        interfaces[facts.one_line(str(name), 64)] = _interface_row(
            stats.get(name), counters.get(name)
        )
    total = vitals._attempt("network totals", lambda: ps.net_io_counters(), None)
    totals = (
        {
            key: convert(getattr(total, attribute, None))
            for key, attribute, convert in _NET_COUNTER_FIELDS
        }
        if total is not None
        else None
    )
    return {"interfaces": interfaces, "totals": totals}


def _temperature_rows(ps: Any) -> list[dict[str, Any]]:
    reader = getattr(ps, "sensors_temperatures", None)
    if reader is None:
        return []
    groups = vitals._attempt("temperatures", reader, None)
    if not isinstance(groups, dict):
        return []
    rows: list[dict[str, Any]] = []
    for group in sorted(groups):
        for entry in groups[group] or ():
            current = _temperature(getattr(entry, "current", None))
            if current is None:
                continue
            rows.append(
                {
                    "group": facts.one_line(str(group), 40),
                    "label": facts.one_line(str(getattr(entry, "label", "") or ""), 64),
                    "current_c": current,
                    "high_c": _temperature(getattr(entry, "high", None)),
                    "critical_c": _temperature(getattr(entry, "critical", None)),
                }
            )
    return rows[:_MAX_TEMPERATURES]


def _fan_rows(ps: Any) -> list[dict[str, Any]]:
    reader = getattr(ps, "sensors_fans", None)
    if reader is None:
        return []
    groups = vitals._attempt("fans", reader, None)
    if not isinstance(groups, dict):
        return []
    rows: list[dict[str, Any]] = []
    for group in sorted(groups):
        for entry in groups[group] or ():
            rpm = _nonneg_int(getattr(entry, "current", None))
            if rpm is None:
                continue
            rows.append(
                {
                    "group": facts.one_line(str(group), 40),
                    "label": facts.one_line(str(getattr(entry, "label", "") or ""), 64),
                    "rpm": rpm,
                }
            )
    return rows[:_MAX_FANS]


def _battery_detail(ps: Any) -> dict[str, Any]:
    detail = dict(_EMPTY_BATTERY)
    reader = getattr(ps, "sensors_battery", None)
    if reader is None:
        return detail
    reading = vitals._attempt("battery", reader, None)
    if reading is None:
        return detail
    plugged = getattr(reading, "power_plugged", None)
    detail.update(
        {
            "available": True,
            "percent": vitals._int_percent(getattr(reading, "percent", None)),
            "plugged": None if plugged is None else bool(plugged),
            "seconds_left": _nonneg_int(getattr(reading, "secsleft", None)),
        }
    )
    return detail


def sensors() -> dict[str, Any]:
    """Every readable thermal sensor, fan speed and the battery detail."""
    ps = vitals._psutil()
    if ps is None:
        return {"temperatures": [], "fans": [], "battery": dict(_EMPTY_BATTERY)}
    return {
        "temperatures": _temperature_rows(ps),
        "fans": _fan_rows(ps),
        "battery": _battery_detail(ps),
    }


def _process_table(ps: Any) -> dict[int, dict[str, Any]]:
    """pid -> {"name", "cpu_seconds" (user + system so far), "rss_bytes"} for every readable process."""
    table: dict[int, dict[str, Any]] = {}
    for process in ps.process_iter(["pid", "name", "cpu_times", "memory_info"]):
        info = getattr(process, "info", None)
        if not isinstance(info, dict):
            continue
        pid = info.get("pid")
        if not isinstance(pid, int) or isinstance(pid, bool):
            continue
        times = info.get("cpu_times")
        user = vitals._finite(_field(times, "user")) or 0.0
        system = vitals._finite(_field(times, "system")) or 0.0
        table[pid] = {
            "name": facts.one_line(str(info.get("name") or "?"), 64),
            "cpu_seconds": max(0.0, user) + max(0.0, system),
            "rss_bytes": vitals._byte_count(_field(info.get("memory_info"), "rss")),
        }
    return table


def _cpu_percent(before: dict[str, Any] | None, after: dict[str, Any], elapsed: float) -> float | None:
    """CPU percentage of one core from two CPU-time readings of the same process (may exceed 100)."""
    if before is None:
        return None
    delta = after["cpu_seconds"] - before["cpu_seconds"]
    return round(max(0.0, delta) / elapsed * 100.0, 1)


def _top(rows: list[dict[str, Any]], field: str, limit: int) -> list[dict[str, Any]]:
    ranked = [row for row in rows if isinstance(row.get(field), (int, float))]
    ranked.sort(key=lambda row: (-row[field], row.get("pid") or 0))
    return ranked[:limit]


def processes(limit: int = _MAX_PROCESSES, sample_seconds: float = vitals._CPU_SAMPLE_SECONDS) -> dict[str, Any]:
    """Process count and the busiest processes by CPU over a short sample and by resident memory."""
    ps = vitals._psutil()
    if ps is None:
        return {"count": None, "top_cpu": [], "top_rss": []}
    started = time.monotonic()
    before = vitals._attempt("process list", lambda: _process_table(ps), None)
    if before is None:
        return {"count": None, "top_cpu": [], "top_rss": []}
    time.sleep(max(0.0, sample_seconds))
    after = vitals._attempt("process list", lambda: _process_table(ps), None) or before
    elapsed = max(0.001, time.monotonic() - started)
    rows = [
        {
            "pid": pid,
            "name": row["name"],
            "cpu_percent": _cpu_percent(before.get(pid), row, elapsed),
            "rss_bytes": row["rss_bytes"],
        }
        for pid, row in after.items()
    ]
    return {
        "count": len(after),
        "top_cpu": _top(rows, "cpu_percent", limit),
        "top_rss": _top(rows, "rss_bytes", limit),
    }


def gpu() -> dict[str, Any]:
    """GPU class, NVIDIA platform and the CUDA driver version when the driver answers."""
    from hermes_platform.host import cuda_driver, products

    gpu_class = facts.gpu_class()
    version = cuda_driver.cuda_driver_version() if gpu_class == "nvidia" else None
    return {
        "class": None if gpu_class in ("", "none", "unknown") else gpu_class,
        "nvidia_platform": products.nvidia_platform(),
        "cuda_driver_version": f"{version[0]}.{version[1]}" if version else None,
    }


def boot_time() -> float | None:
    """Wall-clock boot time in Unix seconds, or None when the OS cannot report it."""
    ps = vitals._psutil()
    if ps is None:
        return None
    boot = vitals._finite(vitals._attempt("boot time", lambda: ps.boot_time(), None))
    return round(boot, 1) if boot is not None and boot > 0 else None


def read_telemetry() -> dict[str, Any]:
    """One deep reading: cpu, memory, disks, disk_io, network, sensors, processes, gpu, boot_time."""
    return {
        "boot_time": boot_time(),
        "cpu": cpu_readings(),
        "memory": memory_detail(),
        "disks": disk_partitions(),
        "disk_io": disk_io(),
        "network": network_interfaces(),
        "sensors": sensors(),
        "processes": processes(),
        "gpu": gpu(),
    }
