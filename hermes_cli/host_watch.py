"""Continuous host awareness: sample this machine's vitals, record live changes, tell Eva.

A watch sample is the compact shape of one ``vitals`` reading (warnings, memory, swap, load,
temperature, battery, per-path disk use, interface up/down, process count) plus the boot time.
Comparing a sample with the one before it yields deterministic change events — a warning opening
or clearing, a reboot, a memory or disk or temperature jump, a battery drop or plug change, an
interface going down or coming up — and, when the live log evidence is refreshed, a newly failed
service or a growing error log window.

State lives per profile at ``get_hermes_home()/host/watch.json`` (private, atomic replace, a file
lock for read-modify-write). The gateway housekeeping thread records a sample each minute (the
watcher is due-gated by ``DEFAULT_MIN_INTERVAL`` so a fast test loop samples once); ``eva host
monitor`` records one on demand (for cron on hosts without the gateway). ``turn_note`` turns the
events a chat session has not seen yet into a one-shot note that rides the next user message —
the system prompt stays byte-stable.
"""

from __future__ import annotations

import json
import logging
import os
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Iterator

from hermes_constants import get_hermes_home, mkdir_under_hermes_home
from hermes_platform.host import facts, telemetry, vitals
from utils.files import atomic_json_write

logger = logging.getLogger(__name__)

DEFAULT_MIN_INTERVAL = 55.0  # seconds: the gateway housekeeping tick is 60s
STALE_SECONDS = 300
MAX_EVENTS = 100
MAX_NOTIFIED_SESSIONS = 64
RECENT_WINDOW_SECONDS = 86400
LOGS_WINDOW_HOURS = 1.0
LOGS_LINES = 20

_MEMORY_DELTA_PP = 10.0
_DISK_DELTA_PP = 5.0
_TEMPERATURE_DELTA_C = 10.0
_BATTERY_DELTA_PP = 10

_NO_ENTRIES = "-- No entries --"


def watch_path() -> Path:
    return get_hermes_home() / "host" / "watch.json"


def default_disk_paths() -> tuple[str, ...]:
    """Filesystems to watch: the home and current directories, deduplicated."""
    candidates = [os.path.expanduser("~")]
    try:
        candidates.append(os.getcwd())
    except OSError:
        pass
    return tuple(dict.fromkeys(path for path in candidates if path))


@contextmanager
def _exclusive() -> Iterator[None]:
    """Serialize state read-modify-write across threads and processes."""
    path = watch_path()
    mkdir_under_hermes_home(path.parent)
    fd = os.open(path.with_name(path.name + ".lock"), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _load_state() -> dict[str, Any]:
    try:
        data = json.loads(watch_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_state() -> dict[str, Any]:
    """The stored watch state, or ``{}`` when no sample was recorded yet."""
    return _load_state()


def _save_state(state: dict[str, Any]) -> None:
    path = watch_path()
    mkdir_under_hermes_home(path.parent)
    atomic_json_write(path, state, indent=None, mode=0o600, fsync_dir=True, allow_nan=False)


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _delta(before: Any, after: Any) -> tuple[float, float, float] | None:
    first, second = _num(before), _num(after)
    if first is None or second is None:
        return None
    return first, second, second - first


def _interface_states() -> dict[str, bool]:
    network = telemetry.network_interfaces()
    interfaces = network.get("interfaces") or {}
    states: dict[str, bool] = {}
    for name, row in interfaces.items():
        if isinstance(row, dict) and isinstance(row.get("isup"), bool):
            states[str(name)] = row["isup"]
    return states


def _sample_from_reading(
    reading: vitals.HostVitals, boot: float | None, interfaces: dict[str, bool]
) -> dict[str, Any]:
    load_per_core = None
    if reading.load_average is not None and reading.cpu_count:
        load_per_core = round(reading.load_average[0] / reading.cpu_count, 2)
    return {
        "boot_time": boot,
        "cpu_percent": vitals._rounded(reading.cpu_percent),
        "load_average": (
            [vitals._rounded(value, 2) for value in reading.load_average]
            if reading.load_average
            else None
        ),
        "load_per_core": load_per_core,
        "memory_percent": vitals._rounded(reading.memory.percent_used),
        "swap_percent": vitals._rounded(reading.memory.swap_percent_used),
        "temperature_c": vitals._rounded(reading.temperature_c),
        "battery_percent": reading.battery.percent if reading.battery.available else None,
        "battery_plugged": reading.battery.plugged if reading.battery.available else None,
        "disks": {
            facts.one_line(disk.path, 200): {
                "percent_used": vitals._rounded(disk.percent_used),
                "free_bytes": disk.free_bytes,
            }
            for disk in reading.disks
        },
        "interfaces": interfaces or None,
        "processes": reading.processes,
        "warnings": [str(warning) for warning in reading.warnings],
    }


def _diff_warnings(previous: dict, current: dict, emit) -> None:
    before = {str(item) for item in previous.get("warnings") or [] if item}
    after = {str(item) for item in current.get("warnings") or [] if item}
    for text in sorted(after - before):
        emit("warning", f"Warning opened: {text}")
    for text in sorted(before - after):
        emit("warning", f"Warning cleared: {text}")


def _diff_reboot(previous: dict, current: dict, emit) -> None:
    change = _delta(previous.get("boot_time"), current.get("boot_time"))
    if change is None or abs(change[2]) <= 5.0:
        return
    stamp = datetime.fromtimestamp(change[1], UTC).isoformat(timespec="seconds")
    emit("reboot", f"Host rebooted (boot time {stamp}).")


def _diff_numbers(previous: dict, current: dict, emit) -> None:
    memory = _delta(previous.get("memory_percent"), current.get("memory_percent"))
    if memory is not None and abs(memory[2]) >= _MEMORY_DELTA_PP:
        emit("memory", f"Memory use {memory[0]:.0f}% -> {memory[1]:.0f}% ({memory[2]:+.0f} pp).")
    swap = _delta(previous.get("swap_percent"), current.get("swap_percent"))
    if swap is not None and abs(swap[2]) >= _MEMORY_DELTA_PP:
        emit("memory", f"Swap use {swap[0]:.0f}% -> {swap[1]:.0f}% ({swap[2]:+.0f} pp).")
    temperature = _delta(previous.get("temperature_c"), current.get("temperature_c"))
    if temperature is not None and abs(temperature[2]) >= _TEMPERATURE_DELTA_C:
        emit(
            "temperature",
            f"Temperature {temperature[0]:.0f} C -> {temperature[1]:.0f} C ({temperature[2]:+.0f} C).",
        )


def _diff_disks(previous: dict, current: dict, emit) -> None:
    before = _mapping(previous.get("disks"))
    after = _mapping(current.get("disks"))
    for path in sorted(set(before) & set(after)):
        change = _delta(
            _mapping(before.get(path)).get("percent_used"),
            _mapping(after.get(path)).get("percent_used"),
        )
        if change is None or abs(change[2]) < _DISK_DELTA_PP:
            continue
        emit("disk", f"Disk {path}: {change[0]:.0f}% -> {change[1]:.0f}% ({change[2]:+.0f} pp).")


def _diff_battery(previous: dict, current: dict, emit) -> None:
    change = _delta(previous.get("battery_percent"), current.get("battery_percent"))
    if change is not None and abs(change[2]) >= _BATTERY_DELTA_PP:
        emit("battery", f"Battery {change[0]:.0f}% -> {change[1]:.0f}% ({change[2]:+.0f} pp).")
    before, after = previous.get("battery_plugged"), current.get("battery_plugged")
    if isinstance(before, bool) and isinstance(after, bool) and before != after:
        emit(
            "battery",
            "Battery: plugged in." if after else "Battery: running on battery power.",
        )


def _diff_interfaces(previous: dict, current: dict, emit) -> None:
    before = previous.get("interfaces")
    after = current.get("interfaces")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return
    for name in sorted(set(before) | set(after)):
        was, now = before.get(name), after.get(name)
        if was is False and now is True:
            emit("network", f"Interface {name} came up.")
        elif was is True and now is False:
            emit("network", f"Interface {name} went down.")


def diff_samples(previous: dict, current: dict, *, at: int) -> list[dict[str, Any]]:
    """Deterministic change events from one watch sample to the next."""
    events: list[dict[str, Any]] = []

    def emit(kind: str, text: str) -> None:
        events.append({"at": at, "kind": kind, "text": text})

    _diff_warnings(previous, current, emit)
    _diff_reboot(previous, current, emit)
    _diff_numbers(previous, current, emit)
    _diff_disks(previous, current, emit)
    _diff_battery(previous, current, emit)
    _diff_interfaces(previous, current, emit)
    return events


def _clean_lines(lines: Iterable[str]) -> list[str]:
    return [line for line in lines if line and line.strip() != _NO_ENTRIES]


def collect_logs(since_hours: float = LOGS_WINDOW_HOURS, limit: int = LOGS_LINES) -> dict[str, Any]:
    """Bounded, sanitized live log evidence: kernel, system errors, auth, failed services, firewall, updates."""
    from hermes_platform.host import observability

    evidence = observability.collect_host_evidence(since_hours=since_hours)
    kernel = _clean_lines(evidence.kernel_lines)
    errors = _clean_lines(evidence.system_error_lines)
    auth = _clean_lines(evidence.auth_lines)
    return {
        "window_hours": round(float(since_hours), 2),
        "sources": [
            {"name": source.name, "status": source.status, "detail": source.detail}
            for source in evidence.sources
        ],
        "counts": {
            "kernel": len(kernel),
            "errors": len(errors),
            "auth": len(auth),
            "failed_services": len(evidence.failed_services),
        },
        "kernel_lines": kernel[-limit:],
        "error_lines": errors[-limit:],
        "auth_lines": auth[-limit:],
        "failed_services": list(evidence.failed_services),
        "firewall": {
            "state": evidence.firewall.state,
            "tool": evidence.firewall.tool,
            "detail": evidence.firewall.detail,
        },
        "updates": {
            "reboot_required": evidence.updates.reboot_required,
            "reboot_detail": evidence.updates.reboot_detail,
            "packages_pending": evidence.updates.packages_pending,
            "security_pending": evidence.updates.security_pending,
            "detail": evidence.updates.detail,
        },
    }


def _logs_digest(logs: dict[str, Any], at: int) -> dict[str, Any]:
    counts = logs.get("counts") or {}
    return {
        "at": at,
        "window_hours": logs.get("window_hours"),
        "kernel_count": counts.get("kernel"),
        "error_count": counts.get("errors"),
        "auth_count": counts.get("auth"),
        "failed_services": list(logs.get("failed_services") or []),
    }


def diff_logs(previous: dict | None, current: dict, *, at: int) -> list[dict[str, Any]]:
    """Change events between two log digests: services that failed or recovered, growing windows."""
    if previous is None:
        return []
    events: list[dict[str, Any]] = []

    def emit(kind: str, text: str) -> None:
        events.append({"at": at, "kind": kind, "text": text})

    before = set(previous.get("failed_services") or [])
    after = set(current.get("failed_services") or [])
    for name in sorted(after - before):
        emit("services", f"Service failed: {name}.")
    for name in sorted(before - after):
        emit("services", f"Service recovered: {name}.")
    hours = current.get("window_hours")
    for key, label in (("error_count", "System error log"), ("kernel_count", "Kernel log")):
        was, now = previous.get(key), current.get(key)
        if isinstance(was, int) and isinstance(now, int) and now > was:
            emit("logs", f"{label}: {was} -> {now} line(s) in the last {hours}h (+{now - was}).")
    return events


def record_sample(
    *,
    now: float | None = None,
    include_logs: bool = False,
    min_interval: float = 0.0,
    disk_paths: Iterable[str] | None = None,
    log_window_hours: float = LOGS_WINDOW_HOURS,
) -> dict[str, Any]:
    """Sample the host, diff it against the last stored sample, record change events and persist.

    ``min_interval`` skips the sample when the last one is younger than it (the gateway chore runs
    every minute); ``include_logs`` also refreshes the bounded live log evidence and diffs it.
    """
    stamp = int(time.time() if now is None else now)
    paths = default_disk_paths() if disk_paths is None else tuple(dict.fromkeys(p for p in disk_paths if p))
    with _exclusive():
        state = _load_state()
        last = _num(state.get("at"))
        if min_interval and last is not None and 0 <= stamp - last < min_interval:
            return {
                "at": int(last), "skipped": True, "baseline": False, "events": [],
                "warnings": list(state.get("active_warnings") or []),
                "sample": state.get("sample") if isinstance(state.get("sample"), dict) else {},
                "logs": None,
            }
        reading = vitals.read_host_vitals(paths)
        sample = _sample_from_reading(reading, telemetry.boot_time(), _interface_states())
        previous = state.get("sample") if isinstance(state.get("sample"), dict) else {}
        events = diff_samples(previous, sample, at=stamp) if previous else []
        logs = None
        if include_logs:
            try:
                logs = collect_logs(log_window_hours)
            except Exception:
                logger.warning("Host watch logs unavailable", exc_info=True)
            if logs is not None:
                digest = _logs_digest(logs, stamp)
                stored_logs = state.get("logs") if isinstance(state.get("logs"), dict) else None
                events.extend(diff_logs(stored_logs, digest, at=stamp))
                state["logs"] = digest
        history = [item for item in state.get("events") or [] if isinstance(item, dict)]
        history.extend(events)
        state.update(
            {
                "version": 1,
                "at": stamp,
                "sample": sample,
                "active_warnings": sample["warnings"],
                "events": history[-MAX_EVENTS:],
            }
        )
        _save_state(state)
    return {
        "at": stamp, "skipped": False, "baseline": not previous, "events": events,
        "warnings": sample["warnings"], "sample": sample, "logs": logs,
    }


def gateway_chore() -> None:
    """Gateway housekeeping hook: one due-gated watch sample for the profile in scope."""
    record_sample(min_interval=DEFAULT_MIN_INTERVAL)


def watch_report(limit: int = 20) -> dict[str, Any]:
    """The last recorded sample's freshness and its most recent change events."""
    state = _load_state()
    at = _num(state.get("at"))
    if at is None:
        return {
            "status": "unavailable", "at": None, "age_seconds": None,
            "active_warnings": [], "events": [], "logs": None,
        }
    age = int(max(0.0, time.time() - at))
    events = [item for item in state.get("events") or [] if isinstance(item, dict)]
    raw_logs = state.get("logs")
    return {
        "status": "fresh" if age <= STALE_SECONDS else "stale",
        "at": int(at),
        "age_seconds": age,
        "active_warnings": [str(item) for item in state.get("active_warnings") or []],
        "events": events[-limit:],
        "logs": raw_logs if isinstance(raw_logs, dict) else None,
    }


def turn_note(session_key: str, *, limit: int = 6, now: float | None = None) -> str:
    """One-shot note for a turn: host changes this session has not been told about yet.

    The session's watermark is stored in the watch state, so a change is announced once per
    session; a session with no watermark yet learns about the last day's changes.
    """
    if not session_key or not watch_path().exists():
        return ""
    current = time.time() if now is None else float(now)
    with _exclusive():
        state = _load_state()
        events = [
            item for item in state.get("events") or []
            if isinstance(item, dict) and isinstance(item.get("text"), str)
            and isinstance(item.get("at"), (int, float))
        ]
        if not events:
            return ""
        notified = _mapping(state.get("notified"))
        seen_at = _num(notified.get(session_key))
        if seen_at is None:
            seen_at = float(current) - RECENT_WINDOW_SECONDS
        fresh = [item for item in events if item["at"] > seen_at]
        if not fresh:
            return ""
        updated = {str(key): value for key, value in notified.items()}
        updated[session_key] = int(max(float(item["at"]) for item in events))
        if len(updated) > MAX_NOTIFIED_SESSIONS:
            ordered = sorted(updated.items(), key=lambda pair: _num(pair[1]) or 0.0)
            updated = dict(ordered[-MAX_NOTIFIED_SESSIONS:])
        state["notified"] = updated
        _save_state(state)
    shown = fresh[-limit:]
    lines = [
        f"[Host notice — {len(fresh)} host change(s); run `eva host` or `eva host --json` "
        "for current vitals, sensors and logs]"
    ]
    lines.extend(f"- {item['text']}" for item in shown)
    if len(fresh) > len(shown):
        lines.append(f"- (+{len(fresh) - len(shown)} earlier change(s) — see `eva host --json`)")
    return "\n".join(lines)
