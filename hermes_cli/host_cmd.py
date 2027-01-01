"""``eva host`` — read-only report of this machine as Eva's body: identity and live vitals."""

from __future__ import annotations

import json
from dataclasses import replace

from hermes_cli import host_watch
from hermes_cli.colors import Colors, color
from hermes_cli.security_audit_startup import posture_config, root_access_acknowledged
from hermes_platform.host import facts, summary, telemetry, vitals

_GIB = 2**30
_MIB = 2**20
_KIB = 2**10
_ENV_MAX_SENSORS = 6
_ENV_MAX_FILESYSTEMS = 8
_ENV_MAX_INTERFACES = 6
_ENV_MAX_DISKS = 4
_LOG_LINES_SHOWN = 2
_WATCH_EVENTS_SHOWN = 5


def format_bytes(count: int | None) -> str:
    """Human-readable byte size; empty string when the count is unavailable."""
    if count is None or count < 0:
        return ""
    if count >= _GIB:
        return f"{count / _GIB:.1f} GiB"
    if count >= _MIB:
        return f"{count / _MIB:.1f} MiB"
    if count >= _KIB:
        return f"{count / _KIB:.1f} KiB"
    return f"{count} B"


def format_duration(seconds: float | None) -> str:
    """Human-readable duration; empty string when unavailable."""
    if seconds is None or seconds < 0:
        return ""
    days, remainder = divmod(int(seconds), 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def _disk_paths() -> tuple[str, ...]:
    """Filesystems to measure: the home and current directories, deduplicated."""
    return host_watch.default_disk_paths()


def _identity() -> dict:
    return {
        **summary.machine_facts(),
        "os": summary.os_label(),
        "cpu_count": facts.cpu_count(),
    }


def _cpu_summary(model, cores) -> str:
    name = str(model or "").strip()
    if name and cores:
        return f"{name} ({cores} cores)"
    if name:
        return name
    return f"{cores} cores" if cores else "unavailable"


def _ram_summary(ram_gb) -> str:
    if isinstance(ram_gb, (int, float)) and ram_gb > 0:
        return f"{ram_gb:g} GB RAM"
    return "unavailable"


def _battery_value(battery: vitals.BatteryReading) -> str:
    if not battery.available:
        return "unavailable"
    level = f"{battery.percent}%" if battery.percent is not None else "level unavailable"
    if battery.plugged is True:
        return f"{level} (charging)"
    if battery.plugged is False:
        return f"{level} (on battery)"
    return f"{level} (plug state unknown)"


def _load_value(reading: vitals.HostVitals) -> str:
    load = reading.load_average
    if load is None:
        return "unavailable"
    values = ", ".join(f"{value:.2f}" for value in load)
    if reading.cpu_count:
        return f"{values} (1m, 5m, 15m over {reading.cpu_count} cores)"
    return f"{values} (1m, 5m, 15m)"


def _cpu_busy_value(reading: vitals.HostVitals) -> str:
    if reading.cpu_percent is None:
        return "unavailable"
    if reading.cpu_count:
        return f"{reading.cpu_percent:.1f}% busy across {reading.cpu_count} cores"
    return f"{reading.cpu_percent:.1f}% busy"


def _memory_value(memory: vitals.MemoryReading) -> str:
    used = f"{memory.percent_used:.1f}% used" if memory.percent_used is not None else ""
    detail = ""
    if memory.available_bytes is not None and memory.total_bytes is not None:
        detail = f"{format_bytes(memory.available_bytes)} available of {format_bytes(memory.total_bytes)}"
    if used and detail:
        return f"{used} ({detail})"
    return used or detail or "unavailable"


def _swap_value(memory: vitals.MemoryReading) -> str:
    if memory.swap_total_bytes == 0:
        return "none"
    if memory.swap_total_bytes is None and memory.swap_percent_used is None:
        return "unavailable"
    parts = []
    if memory.swap_percent_used is not None:
        parts.append(f"{memory.swap_percent_used:.1f}% used")
    if memory.swap_total_bytes is not None:
        parts.append(f"of {format_bytes(memory.swap_total_bytes)}")
    return " ".join(parts) or "unavailable"


def _disk_value(disk: vitals.DiskReading) -> str:
    parts = []
    if disk.percent_used is not None:
        parts.append(f"{disk.percent_used:.1f}% used")
    if disk.free_bytes is not None and disk.total_bytes is not None:
        parts.append(f"{format_bytes(disk.free_bytes)} free of {format_bytes(disk.total_bytes)}")
    elif disk.free_bytes is not None:
        parts.append(f"{format_bytes(disk.free_bytes)} free")
    elif disk.total_bytes is not None:
        parts.append(f"{format_bytes(disk.total_bytes)} total")
    return ", ".join(parts) or "unavailable"


def _network_value(network: vitals.NetworkReading) -> str:
    if network.interfaces_up == 0 and network.bytes_received is None and network.bytes_sent is None:
        return "unavailable"
    received = format_bytes(network.bytes_received) or "unavailable"
    sent = format_bytes(network.bytes_sent) or "unavailable"
    return f"{network.interfaces_up} interfaces up, {received} received, {sent} sent"


def _field(label: str, value: str) -> str:
    return f"  {label:<16} {value}"


def _identity_rows(identity: dict, reading: vitals.HostVitals) -> list[tuple[str, str]]:
    machine = identity.get("machine") or {}
    runtime = []
    if machine.get("wsl"):
        runtime.append("WSL")
    if machine.get("container"):
        runtime.append("container")
    return [
        ("Hostname", reading.hostname or "unavailable"),
        ("Kind", str(identity.get("machine_kind") or "unavailable")),
        ("OS", str(identity.get("os") or "unavailable")),
        ("Architecture", str(machine.get("native_arch") or "unavailable")),
        ("CPU", _cpu_summary(machine.get("cpu_model"), identity.get("cpu_count"))),
        ("Memory", _ram_summary(machine.get("ram_gb"))),
        ("GPU", summary.gpu_label(machine.get("gpu_class")) or "not detected"),
        ("Runtime", ", ".join(runtime) or "native"),
        *([("Host access", "root (UID 0, acknowledged)")] if reading.root_access_acknowledged else []),
    ]


def _vitals_rows(reading: vitals.HostVitals) -> list[tuple[str, str]]:
    rows = [
        ("Uptime", format_duration(reading.uptime_seconds) or "unavailable"),
        ("Load average", _load_value(reading)),
        ("CPU busy", _cpu_busy_value(reading)),
        ("Memory use", _memory_value(reading.memory)),
        ("Swap", _swap_value(reading.memory)),
    ]
    rows.extend((f"Disk {disk.path}", _disk_value(disk)) for disk in reading.disks)
    temperature = (
        f"{reading.temperature_c:.1f} C" if reading.temperature_c is not None else "unavailable"
    )
    rows.extend([
        ("Battery", _battery_value(reading.battery)),
        ("Temperature", temperature),
        ("Network", _network_value(reading.network)),
        ("Processes", str(reading.processes) if reading.processes is not None else "unavailable"),
    ])
    return rows


def _cpu_environment(cpu: dict) -> str:
    parts = []
    logical, physical = cpu.get("logical_count"), cpu.get("physical_count")
    counts = []
    if logical:
        counts.append(f"{logical} logical")
    if physical:
        counts.append(f"{physical} physical")
    if counts:
        parts.append(" / ".join(counts))
    if isinstance(cpu.get("percent"), (int, float)):
        parts.append(f"{cpu['percent']:.1f}% busy")
    frequency = cpu.get("frequency_mhz") or {}
    if isinstance(frequency.get("current"), (int, float)):
        clock = f"{int(frequency['current'])} MHz"
        low, high = frequency.get("min"), frequency.get("max")
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            clock += f" ({int(low)}-{int(high)} MHz)"
        parts.append(clock)
    if isinstance(cpu.get("load_per_core"), (int, float)):
        parts.append(f"load {cpu['load_per_core']:.2f}/core")
    return " · ".join(parts) or "unavailable"


def _memory_detail(memory: dict) -> str:
    parts = []
    percent = memory.get("percent_used")
    if isinstance(percent, (int, float)):
        parts.append(f"{percent:.1f}% used")
    for key, label in (
        ("used_bytes", "used"),
        ("cached_bytes", "cached"),
        ("buffers_bytes", "buffers"),
        ("shared_bytes", "shared"),
        ("slab_bytes", "slab"),
    ):
        value = memory.get(key)
        if isinstance(value, int):
            parts.append(f"{label} {format_bytes(value)}")
    swap_total, swap_pct = memory.get("swap_total_bytes"), memory.get("swap_percent_used")
    if isinstance(swap_total, int):
        if swap_total == 0:
            parts.append("swap none")
        elif isinstance(swap_pct, (int, float)):
            parts.append(f"swap {swap_pct:.1f}% of {format_bytes(swap_total)}")
    return " · ".join(parts) or "unavailable"


def _sensor_name(row: dict) -> str:
    return "/".join(part for part in (str(row.get("group") or ""), str(row.get("label") or "")) if part)


def _temperature_text(sensors: dict) -> str:
    rows = sensors.get("temperatures") or []
    parts = []
    for row in rows[:_ENV_MAX_SENSORS]:
        current = row.get("current_c")
        if not isinstance(current, (int, float)):
            continue
        text = f"{_sensor_name(row) or 'sensor'} {current:.1f} C"
        limits = []
        if isinstance(row.get("high_c"), (int, float)):
            limits.append(f"high {row['high_c']:.0f}")
        if isinstance(row.get("critical_c"), (int, float)):
            limits.append(f"crit {row['critical_c']:.0f}")
        if limits:
            text += f" ({', '.join(limits)})"
        parts.append(text)
    if len(rows) > _ENV_MAX_SENSORS:
        parts.append(f"+{len(rows) - _ENV_MAX_SENSORS} more")
    return " · ".join(parts) or "unavailable"


def _fan_text(sensors: dict) -> str:
    rows = sensors.get("fans") or []
    parts = [f"{_sensor_name(row) or 'fan'} {row.get('rpm')} rpm" for row in rows[:4] if isinstance(row, dict)]
    return " · ".join(parts)


def _battery_detail(battery: dict) -> str:
    if not battery.get("available"):
        return ""
    parts = []
    if battery.get("percent") is not None:
        parts.append(f"{battery['percent']}%")
    if battery.get("plugged") is True:
        parts.append("charging")
    elif battery.get("plugged") is False:
        parts.append("on battery")
    if isinstance(battery.get("seconds_left"), int):
        parts.append(f"{format_duration(battery['seconds_left'])} left")
    return " · ".join(parts)


def _process_text(rows: list, *, metric: str) -> str:
    parts = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "?")
        detail = ""
        if metric == "cpu" and isinstance(row.get("cpu_percent"), (int, float)):
            detail = f"{row['cpu_percent']:.1f}%"
        elif metric == "rss" and isinstance(row.get("rss_bytes"), int):
            detail = format_bytes(row["rss_bytes"])
        parts.append(f"{name} {detail} (pid {row.get('pid')})" if detail else f"{name} (pid {row.get('pid')})")
    return " · ".join(parts) or "unavailable"


def _filesystem_text(disks: list) -> str:
    parts = []
    for row in disks[:_ENV_MAX_FILESYSTEMS] if isinstance(disks, list) else []:
        if not isinstance(row, dict):
            continue
        mount = str(row.get("mountpoint") or "?")
        fstype = str(row.get("fstype") or "")
        label = f"{mount} ({fstype})" if fstype else mount
        details = []
        if isinstance(row.get("percent_used"), (int, float)):
            details.append(f"{row['percent_used']:.0f}% used")
        if isinstance(row.get("free_bytes"), int) and isinstance(row.get("total_bytes"), int):
            details.append(f"{format_bytes(row['free_bytes'])} free of {format_bytes(row['total_bytes'])}")
        parts.append(label + (" " + ", ".join(details) if details else ""))
    if isinstance(disks, list) and len(disks) > _ENV_MAX_FILESYSTEMS:
        parts.append(f"+{len(disks) - _ENV_MAX_FILESYSTEMS} more")
    return " · ".join(parts) or "unavailable"


def _disk_io_text(counters: dict) -> str:
    parts = []
    for name, row in list(counters.items())[:_ENV_MAX_DISKS]:
        if not isinstance(row, dict):
            continue
        bits = []
        if isinstance(row.get("read_bytes"), int):
            bits.append(f"read {format_bytes(row['read_bytes'])}")
        if isinstance(row.get("write_bytes"), int):
            bits.append(f"write {format_bytes(row['write_bytes'])}")
        if bits:
            parts.append(f"{name}: " + ", ".join(bits))
    return " · ".join(parts) or "unavailable"


def _interface_text(network: dict) -> str:
    interfaces = network.get("interfaces") or {}
    parts = []
    for name, row in list(interfaces.items())[:_ENV_MAX_INTERFACES]:
        if not isinstance(row, dict):
            continue
        up = row.get("isup")
        bits = ["up" if up else "down" if up is False else "unknown"]
        if isinstance(row.get("speed_mbps"), int):
            bits.append(f"{row['speed_mbps']} Mbps")
        if isinstance(row.get("bytes_recv"), int):
            bits.append(f"{format_bytes(row['bytes_recv'])} in")
        if isinstance(row.get("bytes_sent"), int):
            bits.append(f"{format_bytes(row['bytes_sent'])} out")
        errors = sum(
            value
            for value in (
                row.get("errors_in"),
                row.get("errors_out"),
                row.get("drops_in"),
                row.get("drops_out"),
            )
            if isinstance(value, int)
        )
        if errors:
            bits.append(f"{errors} err/drop")
        parts.append(f"{name} " + " ".join(bits))
    return " · ".join(parts) or "unavailable"


def _gpu_text(gpu: dict) -> str:
    parts = []
    if gpu.get("class"):
        parts.append(str(gpu["class"]))
    if gpu.get("nvidia_platform"):
        parts.append(str(gpu["nvidia_platform"]))
    if gpu.get("cuda_driver_version"):
        parts.append(f"CUDA driver {gpu['cuda_driver_version']}")
    return " · ".join(parts)


def _environment_rows(deep: dict) -> list[tuple[str, str]]:
    if not isinstance(deep, dict) or not deep:
        return [("Environment", "unavailable")]
    cpu = deep.get("cpu") or {}
    cores = " ".join(
        f"{value:.0f}%"
        for value in cpu.get("per_core_percent") or []
        if isinstance(value, (int, float))
    )
    sensors = deep.get("sensors") or {}
    processes = deep.get("processes") or {}
    rows = [
        ("CPU cores", _cpu_environment(cpu)),
        ("Per core", cores or "unavailable"),
        ("Memory detail", _memory_detail(deep.get("memory") or {})),
        ("Thermal sensors", _temperature_text(sensors)),
    ]
    fans = _fan_text(sensors)
    if fans:
        rows.append(("Fans", fans))
    battery = _battery_detail(sensors.get("battery") or {})
    if battery:
        rows.append(("Battery detail", battery))
    rows.extend(
        [
            ("Top CPU", _process_text(processes.get("top_cpu") or [], metric="cpu")),
            ("Top memory", _process_text(processes.get("top_rss") or [], metric="rss")),
            ("Filesystems", _filesystem_text(deep.get("disks") or [])),
            ("Disk I/O", _disk_io_text(deep.get("disk_io") or {})),
            ("Network ifaces", _interface_text(deep.get("network") or {})),
        ]
    )
    gpu = _gpu_text(deep.get("gpu") or {})
    if gpu:
        rows.append(("GPU", gpu))
    return rows


def _logs_lines(logs: dict) -> list[str]:
    lines = [color(f"◆ Live logs (last {logs.get('window_hours', 1)}h)", Colors.CYAN, Colors.BOLD)]
    sources = ", ".join(
        f"{item.get('name')} {item.get('status')}"
        for item in logs.get("sources") or []
        if isinstance(item, dict)
    )
    lines.append(_field("Sources", sources or "unavailable"))
    failed = [str(name) for name in logs.get("failed_services") or []]
    lines.append(_field("Failed services", ", ".join(failed) if failed else "none"))
    counts = logs.get("counts") or {}
    for key, count_key, label in (
        ("error_lines", "errors", "System errors"),
        ("kernel_lines", "kernel", "Kernel lines"),
        ("auth_lines", "auth", "Auth lines"),
    ):
        rows = [str(line) for line in logs.get(key) or []]
        total = counts.get(count_key)
        if not isinstance(total, int):
            total = len(rows)
        lines.append(_field(label, f"{total} line(s)" if total else "none"))
        lines.extend(f"    - {row[:200]}" for row in rows[-_LOG_LINES_SHOWN:])
    firewall = logs.get("firewall") or {}
    if firewall.get("tool"):
        detail = str(firewall.get("detail") or "")[:80]
        text = f"{firewall.get('state') or 'unknown'} ({firewall['tool']}" + (
            f": {detail}" if detail else ""
        ) + ")"
        lines.append(_field("Firewall", text))
    updates = logs.get("updates") or {}
    update_text = updates.get("detail") or (
        "reboot required" if updates.get("reboot_required") else "no details"
    )
    lines.append(_field("Updates", str(update_text)))
    return lines


def _watch_lines(watch: dict) -> list[str]:
    lines = [color("◆ Recent changes", Colors.CYAN, Colors.BOLD)]
    status = str(watch.get("status") or "unavailable")
    if status == "unavailable":
        lines.append(
            _field("Watch", "no sample yet — run `eva host monitor` (the gateway samples every minute)")
        )
        return lines
    active = len(watch.get("active_warnings") or [])
    lines.append(_field("Watch", f"{status}, sampled {watch.get('age_seconds')}s ago, {active} warning(s) active"))
    events = [event for event in watch.get("events") or [] if isinstance(event, dict)]
    if not events:
        lines.append(_field("Changes", "none recorded"))
        return lines
    lines.append(_field("Changes", f"{len(events)} recorded, latest first"))
    for event in reversed(events[-_WATCH_EVENTS_SHOWN:]):
        lines.append(f"    - {event.get('text', '')}")
    return lines


def _render_report(
    identity: dict,
    reading: vitals.HostVitals,
    *,
    deep: dict | None = None,
    logs: dict | None = None,
    watch: dict | None = None,
) -> str:
    lines = [color("◆ Host body", Colors.CYAN, Colors.BOLD)]
    lines.extend(_field(label, value) for label, value in _identity_rows(identity, reading))
    lines.extend(["", color("◆ Vitals", Colors.CYAN, Colors.BOLD)])
    lines.extend(_field(label, value) for label, value in _vitals_rows(reading))
    if deep is not None:
        lines.extend(["", color("◆ Environment", Colors.CYAN, Colors.BOLD)])
        lines.extend(_field(label, value) for label, value in _environment_rows(deep))
    if logs is not None:
        lines.extend(["", *_logs_lines(logs)])
    if watch is not None:
        lines.extend(["", *_watch_lines(watch)])
    lines.extend(["", color("◆ Attention", Colors.CYAN, Colors.BOLD)])
    if reading.warnings:
        lines.extend(f"  {color('!', Colors.YELLOW)} {warning}" for warning in reading.warnings)
    else:
        lines.append(f"  {color('✓', Colors.GREEN)} No host warnings")
    return "\n".join(lines)


def _run_monitor(as_json: bool) -> None:
    result = host_watch.record_sample(include_logs=True)
    if as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    events = [event for event in result.get("events") or [] if isinstance(event, dict)]
    lines = [color("◆ Host watch", Colors.CYAN, Colors.BOLD) + f" — {len(events)} change(s) recorded"]
    if result.get("baseline"):
        lines.append("  Baseline sample recorded (no previous sample to compare).")
    lines.extend(f"  - {event.get('text', '')}" for event in events)
    if not events and not result.get("baseline"):
        lines.append("  No changes since the last sample.")
    lines.extend(f"  {color('!', Colors.YELLOW)} {warning}" for warning in result.get("warnings") or [])
    print("\n".join(lines))


def _with_hardware(reading: vitals.HostVitals, hardware: dict) -> vitals.HostVitals:
    """Include NetBSD envsys in the portable hottest-sensor reading and warnings."""
    temperatures = (hardware.get("environment") or {}).get("temperature_c", {})
    if not temperatures:
        return reading
    hottest = max(temperatures.values())
    if reading.temperature_c is not None and reading.temperature_c >= hottest:
        return reading
    updated = replace(reading, temperature_c=hottest)
    return replace(updated, warnings=vitals.vitals_warnings(updated))


def _run_reboot(args) -> None:
    from hermes_cli import host_reboot
    from hermes_constants import get_hermes_home

    home = get_hermes_home()
    if getattr(args, "allow", False):
        host_reboot.allow(home)
        print("Self-reboot permitted for this profile. Eva can restart this host with: eva host reboot")
        return
    if getattr(args, "revoke", False):
        removed = host_reboot.revoke(home)
        print("Self-reboot permission revoked." if removed else "Self-reboot was not permitted.")
        return
    try:
        result = host_reboot.request(getattr(args, "reason", None) or "", home=home)
    except (PermissionError, ValueError, OSError) as exc:
        raise SystemExit(f"Host reboot refused. {exc}") from None
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Rebooting now: {' '.join(result['command'])}")


def cmd_host(args) -> None:
    """Print the host body report, or JSON when ``--json`` was passed."""
    action = getattr(args, "body_action", None)
    if action != "maintain" and (getattr(args, "task", None) or getattr(args, "sensitivity", None)):
        raise SystemExit("Use --task or --sensitivity with host maintain.")
    if getattr(args, "when_idle", False) and not (action == "maintain" and getattr(args, "task", None) == "gateway"):
        raise SystemExit("Use --when-idle with host maintain --task gateway.")
    if action != "setup" and (getattr(args, "policy", None) or getattr(args, "stage", None) is not None):
        raise SystemExit("Use --policy or --stage with host setup.")
    if action not in ("setup", "maintain") and getattr(args, "apply", False):
        raise SystemExit("Use --apply with host setup or host maintain.")
    if action != "reboot" and (getattr(args, "allow", False) or getattr(args, "revoke", False)
                               or getattr(args, "reason", None)):
        raise SystemExit("Use --allow, --revoke or --reason with host reboot.")
    if action == "reboot":
        _run_reboot(args)
        return
    if action == "monitor":
        if getattr(args, "heal", False) or getattr(args, "inbox", False):
            raise SystemExit("Use --heal or --inbox with host sample or boot.")
        _run_monitor(bool(getattr(args, "json", False)))
        return
    if getattr(args, "body_action", None):
        from hermes_cli.body.runner import dispatch
        dispatch(args)
        return
    if getattr(args, "heal", False) or getattr(args, "inbox", False):
        raise SystemExit("Use --heal or --inbox with host sample or boot.")
    body = None
    paths = _disk_paths()
    if facts.os_family() == "netbsd":
        from hermes_cli.body import runner
        body = runner.snapshot()
    reading = vitals.read_host_vitals(paths)
    if body is not None:
        reading = _with_hardware(reading, body.get("hardware", {}))
    if reading.is_root and root_access_acknowledged(posture_config()):
        reading = vitals.acknowledge_root(reading)
    identity = _identity()
    deep = telemetry.read_telemetry()
    logs = host_watch.collect_logs()
    watch = host_watch.watch_report()
    if getattr(args, "json", False):
        payload = {
            "identity": identity,
            "vitals": vitals.vitals_to_dict(reading),
            "telemetry": deep,
            "logs": logs,
            "watch": watch,
        }
        if body is not None:
            payload["body"] = body
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    print(_render_report(identity, reading, deep=deep, logs=logs, watch=watch))
    if body is not None:
        print("\n".join(runner.render(body)))
