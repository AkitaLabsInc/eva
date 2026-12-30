"""``eva host`` — read-only report of this machine as Eva's body: identity and live vitals."""

from __future__ import annotations

import json
import os
from dataclasses import replace

from hermes_cli.colors import Colors, color
from hermes_cli.security_audit_startup import posture_config, root_access_acknowledged
from hermes_platform.host import facts, summary, vitals

_GIB = 2**30
_MIB = 2**20
_KIB = 2**10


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
    candidates = [os.path.expanduser("~")]
    try:
        candidates.append(os.getcwd())
    except OSError:
        pass
    return tuple(dict.fromkeys(path for path in candidates if path))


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


def _render_report(identity: dict, reading: vitals.HostVitals) -> str:
    lines = [color("◆ Host body", Colors.CYAN, Colors.BOLD)]
    lines.extend(_field(label, value) for label, value in _identity_rows(identity, reading))
    lines.extend(["", color("◆ Vitals", Colors.CYAN, Colors.BOLD)])
    lines.extend(_field(label, value) for label, value in _vitals_rows(reading))
    lines.extend(["", color("◆ Attention", Colors.CYAN, Colors.BOLD)])
    if reading.warnings:
        lines.extend(f"  {color('!', Colors.YELLOW)} {warning}" for warning in reading.warnings)
    else:
        lines.append(f"  {color('✓', Colors.GREEN)} No host warnings")
    return "\n".join(lines)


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


def cmd_host(args) -> None:
    """Print the host body report, or JSON when ``--json`` was passed."""
    action = getattr(args, "body_action", None)
    if action != "maintain" and (getattr(args, "task", None) or getattr(args, "sensitivity", None)):
        raise SystemExit("Use --task or --sensitivity with host maintain.")
    if action != "setup" and (getattr(args, "policy", None) or getattr(args, "stage", None) is not None):
        raise SystemExit("Use --policy or --stage with host setup.")
    if action not in ("setup", "maintain") and getattr(args, "apply", False):
        raise SystemExit("Use --apply with host setup or host maintain.")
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
    if getattr(args, "json", False):
        payload = {"identity": identity, "vitals": vitals.vitals_to_dict(reading)}
        if body is not None:
            payload["body"] = body
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    print(_render_report(identity, reading))
    if body is not None:
        print("\n".join(runner.render(body)))
