"""``eva diagnose`` — bounded host-log triage, security signals and an opt-in incident ledger.

The command is read-only unless ``--remember`` or ``--resolve`` is passed. Untrusted log text is
always treated as data: output is bounded, control characters and credential-like values are
sanitized, and no log line is ever executed or turned into a command automatically.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from collections import Counter
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from hermes_cli import logs as eva_logs
from hermes_cli import update_awareness
from hermes_cli.colors import Colors, color
from hermes_cli.host_cmd import format_bytes
from hermes_cli.security_advisories import AdvisoryHit, detect_compromised, get_acked_ids
from hermes_cli.security_audit_startup import run_security_audit
from hermes_constants import display_hermes_home, get_hermes_home, mkdir_under_hermes_home
from hermes_platform.host import facts, vitals
from hermes_platform.host.observability import (
    EvidenceSource,
    FirewallStatus,
    HostEvidence,
    UpdateState,
    collect_host_evidence,
    sanitize_log_text,
)

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {"info": 0, "warning": 1, "high": 2, "critical": 3}
ACTIONABLE_SEVERITIES = frozenset({"warning", "high", "critical"})

_MAX_EVIDENCE = 3
_MAX_EVIDENCE_CHARS = 240
_MAX_FIELD_CHARS = 320
_MAX_SERVICES = 12
_MAX_SERVICE_NAME = 120
_MAX_LEDGER_FINGERPRINT = 160
_MAX_NOTE_CHARS = 300
_MAX_LOG_TAIL_BYTES = 256 * 1024
_MAX_LOG_TAIL_LINES = 2000
_LEDGER_MAX_READ_BYTES = 1024 * 1024
_LEDGER_MAX_LINES = 3000
_LEDGER_LOCK_TIMEOUT = 5.0
_GIB = 2**30
_MIB = 2**20

_ERROR_LEVEL_RE = re.compile(r"\b(?:ERROR|CRITICAL)\b")
_UPDATE_FAILURE_RE = re.compile(
    r"(?:\bERROR\b|\bTraceback \(most recent call last\)|\bUpdate failed\b|✗)", re.IGNORECASE
)
_SYSTEMD_FAILED_UNIT_RE = re.compile(r"Failed to start (?P<unit>[A-Za-z0-9_.@:-]+)")
_SYSTEMD_UNIT_FAILED_RE = re.compile(r"(?P<unit>[A-Za-z0-9_.@:-]+\.service): Failed")
_UNIT_UNSAFE_RE = re.compile(r"[^A-Za-z0-9_.@:-]+")


@dataclass(frozen=True)
class Finding:
    """One deterministic diagnosis finding. ``fingerprint`` is stable across scans."""

    fingerprint: str
    severity: str
    area: str
    title: str
    detail: str
    evidence: tuple[str, ...] = ()
    suggestion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "fingerprint": self.fingerprint,
            "severity": self.severity,
            "area": self.area,
            "title": self.title,
            "detail": self.detail,
            "evidence": list(self.evidence),
            "suggestion": self.suggestion,
        }


@dataclass(frozen=True)
class Diagnosis:
    """One bounded diagnostic snapshot of this host."""

    hostname: str
    since: str
    generated_at: str
    findings: tuple[Finding, ...]
    sources: tuple[EvidenceSource, ...]
    firewall: FirewallStatus
    updates: UpdateState
    vitals: vitals.HostVitals
    eva_update: dict[str, Any] | None = None

    @property
    def exit_code(self) -> int:
        return 1 if any(f.severity in ACTIONABLE_SEVERITIES for f in self.findings) else 0


@dataclass(frozen=True)
class Incident:
    """Aggregated view of one fingerprint in the profile ledger."""

    fingerprint: str
    status: str
    host: str
    first_seen: str
    last_seen: str
    observations: int
    severity: str
    area: str
    title: str
    detail: str
    suggestion: str
    resolved_at: str | None = None
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "fingerprint": self.fingerprint,
            "status": self.status,
            "host": self.host,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "observations": self.observations,
            "severity": self.severity,
            "area": self.area,
            "title": self.title,
            "detail": self.detail,
            "suggestion": self.suggestion,
            "resolved_at": self.resolved_at,
            "note": self.note,
        }


@dataclass(frozen=True)
class _SignalRule:
    fingerprint: str
    severity: str
    area: str
    title: str
    pattern: re.Pattern[str]
    suggestion: str


_SIGNAL_RULES: tuple[_SignalRule, ...] = (
    _SignalRule(
        "kernel:oom",
        "high",
        "memory",
        "Out-of-memory killer activity",
        re.compile(
            r"Out of memory: Killed process|oom-kill:|invoked oom-killer|"
            r"Memory cgroup out of memory|oom_reaper",
            re.IGNORECASE,
        ),
        "Identify what was killed and why (journalctl -k, eva host); reduce memory use or add "
        "memory/swap only with approval; inspect runaway processes before killing them.",
    ),
    _SignalRule(
        "storage:read-only-filesystem",
        "critical",
        "storage",
        "Filesystem remounted read-only",
        re.compile(
            r"Remounting filesystem read-only|remounted read-only|Read-only file system",
            re.IGNORECASE,
        ),
        "Stop writes to the affected filesystem, inspect dmesg for the underlying I/O error and "
        "preserve data before repair; repair only with operator approval.",
    ),
    _SignalRule(
        "kernel:filesystem-error",
        "critical",
        "storage",
        "Filesystem error detected",
        re.compile(
            r"EXT4-fs error|EXT4-fs \(.*\): error|XFS .*(?:error|corrupt)|"
            r"BTRFS (?:error|.*corrupt)|corruption detected|Metadata corruption",
            re.IGNORECASE,
        ),
        "Back up affected data and run filesystem checks (fsck) only on an unmounted or read-only "
        "volume after operator approval.",
    ),
    _SignalRule(
        "kernel:io-error",
        "high",
        "storage",
        "Disk or storage I/O errors",
        re.compile(
            r"I/O error|Buffer I/O error|blk_update_request.*error|critical medium error|"
            r"SATA link .*(?:failed|down)|ata\d+(?:\.\d+)?:.*(?:failed|error)|"
            r"nvme.*(?:error|failed)",
            re.IGNORECASE,
        ),
        "Check disk health (smartctl with approval), cabling/NVMe and backups; avoid heavy writes "
        "until the fault is understood.",
    ),
    _SignalRule(
        "kernel:hardware-error",
        "high",
        "hardware",
        "Hardware or PCIe error",
        re.compile(
            r"Machine check|MCE:|Hardware Error|EDAC.*(?:error|uncorrected)|"
            r"PCIe Bus Error|AER:.*error",
            re.IGNORECASE,
        ),
        "Record the error, check hardware temperatures/connections and vendor diagnostics; "
        "hardware faults may need repair.",
    ),
    _SignalRule(
        "kernel:thermal",
        "high",
        "thermal",
        "Thermal throttling or over-temperature",
        re.compile(
            r"thermal.*critical|temperature above threshold|thermal throttling|"
            r"over temperature|over-temperature",
            re.IGNORECASE,
        ),
        "Reduce load, check cooling and vents, and verify fans/sensors; avoid sustained heavy work "
        "until temperatures normalize.",
    ),
    _SignalRule(
        "kernel:kernel-fault",
        "high",
        "kernel",
        "Kernel fault or hang",
        re.compile(
            r"Kernel panic|Oops:|BUG: soft lockup|watchdog: BUG|hung_task|RIP: \d{4}:",
            re.IGNORECASE,
        ),
        "Capture the crash lines and check recent kernel/driver changes; plan a reboot or kernel "
        "rollback with operator approval.",
    ),
    _SignalRule(
        "kernel:gpu-error",
        "warning",
        "hardware",
        "GPU or driver error",
        re.compile(
            r"NVRM: Xid|amdgpu.*(?:error|failed)|i915.*GPU HANG|drm.*(?:error|failed)",
            re.IGNORECASE,
        ),
        "Update or roll back the GPU driver only with approval; note the workload and recent "
        "driver changes.",
    ),
    _SignalRule(
        "kernel:link-down",
        "warning",
        "network",
        "Network link down",
        re.compile(
            r"Link is Down|NIC Link is Down|Link down|carrier lost",
            re.IGNORECASE,
        ),
        "Check cable/Wi-Fi/interface (ip link, NetworkManager logs) and confirm connectivity before "
        "relying on remote access.",
    ),
    _SignalRule(
        "system:no-space",
        "high",
        "storage",
        "No space left on device",
        re.compile(r"No space left on device|Disk quota exceeded", re.IGNORECASE),
        "Free space safely or expand storage; check logs and large files with approval before "
        "deleting anything.",
    ),
    _SignalRule(
        "system:process-crash",
        "warning",
        "services",
        "Process crash or segfault observed",
        re.compile(
            r"segfault at|general protection fault|traps:|core dumped|Aborted \(core dumped\)",
            re.IGNORECASE,
        ),
        "Identify the crashing process in the same log lines, capture the stack trace and reproduce "
        "safely; update/rollback only with approval.",
    ),
    _SignalRule(
        "security:break-in-attempt",
        "high",
        "security",
        "Possible break-in attempt reported",
        re.compile(r"Possible break-in attempt|BREAK-IN ATTEMPT", re.IGNORECASE),
        "Preserve the logs, identify the source and targeted service, and review authentication and "
        "firewall posture before making network-access changes; escalate if compromise is suspected.",
    ),
)

_ROOT_DETAIL = (
    "Running with root privileges (effective UID 0): local commands can alter the whole host and "
    "a prompt-injection or exposed endpoint becomes full host compromise."
)
_ROOT_SUGGESTION = (
    "Run Eva as an unprivileged user (or in a sandboxed/container backend with a non-root user) "
    "unless root is deliberately required and scoped."
)


@dataclass(frozen=True)
class _PostureRule:
    needle: str
    fingerprint: str
    severity: str
    area: str
    title: str
    suggestion: str


_POSTURE_RULES: tuple[_PostureRule, ...] = (
    _PostureRule(
        "Running as ROOT",
        "host:root",
        "warning",
        "security",
        "Running with root privileges",
        _ROOT_SUGGESTION,
    ),
    _PostureRule(
        "NO API_SERVER_KEY",
        "security:api-server-no-auth",
        "critical",
        "security",
        "Network API server has no authentication",
        "Set a strong API_SERVER_KEY or bind the API server to localhost only; an unauthenticated "
        "network endpoint can dispatch terminal-capable work.",
    ),
    _PostureRule(
        "SSH password authentication is ENABLED",
        "security:ssh-password-auth",
        "warning",
        "security",
        "SSH password authentication is enabled",
        "Prefer key-only authentication (PasswordAuthentication no) with a tested key login before "
        "reloading sshd; apply changes only with operator approval.",
    ),
    _PostureRule(
        "persistent volume mount",
        "ops:ephemeral-data",
        "warning",
        "storage",
        "Container data dir is not persistent",
        "Mount a host volume over the HERMES_HOME data directory so sessions, memory and skills "
        "survive container restarts.",
    ),
)

_POSTURE_FALLBACK_SUGGESTION = (
    "Review the security audit warning and fix it with operator approval; do not weaken protections "
    "to silence it."
)

# Authentication failure shapes across OpenSSH/PAM on Linux/macOS/BSD and Windows 4625 text.
_AUTH_FAILED_PASSWORD_RE = re.compile(
    r"Failed password for (?:invalid user )?(?P<user>\S+) from (?P<ip>[0-9A-Fa-f:.]+)",
    re.IGNORECASE,
)
_AUTH_INVALID_USER_RE = re.compile(
    r"Invalid user (?P<user>\S*) from (?P<ip>[0-9A-Fa-f:.]+)", re.IGNORECASE
)
_AUTH_PAM_FAILURE_RE = re.compile(
    r"authentication failure;.*?\buser=(?P<user>\S+)", re.IGNORECASE
)
_AUTH_PAM_RHOST_RE = re.compile(r"\brhost=(?P<ip>[0-9A-Fa-f:.]+)", re.IGNORECASE)
_AUTH_WINDOWS_IP_RE = re.compile(r"Source Network Address:\s*(?P<ip>[^|\s]+)", re.IGNORECASE)
_AUTH_WINDOWS_ACCOUNT_RE = re.compile(r"Account Name:\s*(?P<user>[^|]+)", re.IGNORECASE)
_AUTH_REPEAT_RE = re.compile(r"message repeated (?P<count>\d+) times: \[(?P<body>.*)\]", re.IGNORECASE)


@dataclass(frozen=True)
class _AuthEvent:
    ip: str | None
    user: str | None
    weight: int
    line: str


def _clean(text: Any, limit: int = _MAX_FIELD_CHARS) -> str:
    return sanitize_log_text("" if text is None else str(text), limit)


def _clean_evidence(lines: Iterable[str], limit: int = _MAX_EVIDENCE) -> tuple[str, ...]:
    out: list[str] = []
    for line in lines:
        cleaned = _clean(line, _MAX_EVIDENCE_CHARS)
        if cleaned and cleaned not in out:
            out.append(cleaned)
        if len(out) >= limit:
            break
    return tuple(out)


def _severity_rank(severity: str) -> int:
    return SEVERITY_ORDER.get(severity, 0)


def _merge_two(first: Finding, second: Finding) -> Finding:
    base, other = (
        (first, second)
        if _severity_rank(first.severity) >= _severity_rank(second.severity)
        else (second, first)
    )
    evidence = tuple(dict.fromkeys((*first.evidence, *second.evidence)))[:_MAX_EVIDENCE]
    detail = base.detail if len(base.detail) >= len(other.detail) else other.detail
    return Finding(
        base.fingerprint,
        base.severity,
        base.area,
        base.title,
        detail,
        evidence,
        base.suggestion or other.suggestion,
    )


def _merge_findings(findings: Iterable[Finding]) -> tuple[Finding, ...]:
    merged: dict[str, Finding] = {}
    for finding in findings:
        existing = merged.get(finding.fingerprint)
        merged[finding.fingerprint] = finding if existing is None else _merge_two(existing, finding)
    return tuple(
        sorted(
            merged.values(),
            key=lambda f: (-_severity_rank(f.severity), f.fingerprint),
        )
    )


def _memory_severity(percent: float | None) -> str | None:
    if percent is None or percent < vitals.MEMORY_PRESSURE_PERCENT:
        return None
    if percent >= 98.0:
        return "critical"
    if percent >= 95.0:
        return "high"
    return "warning"


def _disk_severity(disk: vitals.DiskReading) -> str | None:
    percent = disk.percent_used
    free = disk.free_bytes
    if (percent is not None and percent >= 98.0) or (
        free is not None and free < 128 * _MIB
    ):
        return "critical"
    if (percent is not None and percent >= 95.0) or (
        free is not None and free < 512 * _MIB
    ):
        return "high"
    if (percent is not None and percent >= vitals.DISK_PRESSURE_PERCENT) or (
        free is not None and free < vitals.LOW_DISK_FREE_BYTES
    ):
        return "warning"
    return None


def _disk_detail(disk: vitals.DiskReading) -> str:
    parts: list[str] = []
    if disk.percent_used is not None:
        parts.append(f"{disk.percent_used:.1f}% used")
    if disk.free_bytes is not None and disk.total_bytes is not None:
        parts.append(
            f"{format_bytes(disk.free_bytes)} free of {format_bytes(disk.total_bytes)}"
        )
    elif disk.free_bytes is not None:
        parts.append(f"{format_bytes(disk.free_bytes)} free")
    return f"Disk {disk.path}: {', '.join(parts) or 'usage unavailable'}."


def _vitals_disk_findings(reading: vitals.HostVitals) -> list[Finding]:
    out: list[Finding] = []
    for disk in reading.disks:
        severity = _disk_severity(disk)
        if severity is None:
            continue
        label = "critical" if severity == "critical" else severity
        title = f"Disk space {label} on {disk.path}"
        out.append(
            Finding(
                f"disk:{_clean(disk.path, 160)}",
                severity,
                "storage",
                _clean(title, 200),
                _clean(_disk_detail(disk), _MAX_FIELD_CHARS),
                suggestion=(
                    "Free space safely or expand storage; inspect large files/logs and clean "
                    "only with approval. Avoid deleting data you did not verify."
                ),
            )
        )
    return out


def _vitals_power_findings(reading: vitals.HostVitals) -> list[Finding]:
    out: list[Finding] = []
    battery = reading.battery
    if (
        battery.available
        and battery.percent is not None
        and battery.percent <= vitals.LOW_BATTERY_PERCENT
        and battery.plugged is not True
    ):
        severity = "critical" if battery.percent <= 5 else "warning"
        out.append(
            Finding(
                "host:battery-low",
                severity,
                "power",
                "Battery is low and not charging",
                f"Battery is at {battery.percent}% and not charging.",
                suggestion="Plug in power or gracefully suspend/save work before the host shuts down.",
            )
        )
    temp = reading.temperature_c
    if temp is not None and temp >= vitals.HOT_TEMPERATURE_C:
        severity = "critical" if temp >= 95.0 else "warning"
        out.append(
            Finding(
                "host:thermal",
                severity,
                "thermal",
                "Host temperature is high",
                f"Temperature sensor reports {temp:.1f} C.",
                suggestion=(
                    "Reduce load, check cooling and vents, and verify fans/sensors; avoid sustained "
                    "heavy work until temperatures normalize."
                ),
            )
        )
    return out


def findings_from_vitals(reading: vitals.HostVitals) -> tuple[Finding, ...]:
    """Deterministic findings from one host vitals reading."""
    out: list[Finding] = []
    if reading.is_root:
        out.append(
            Finding(
                "host:root",
                "warning",
                "security",
                "Running with root privileges",
                _clean(_ROOT_DETAIL),
                suggestion=_ROOT_SUGGESTION,
            )
        )
    memory_ratio = reading.memory.percent_used
    memory_severity = _memory_severity(memory_ratio)
    if memory_severity is not None and memory_ratio is not None:
        out.append(
            Finding(
                "host:memory-pressure",
                memory_severity,
                "memory",
                "High memory pressure",
                f"Memory use is {memory_ratio:.1f}%.",
                suggestion=(
                    "Identify the largest processes and memory growth (eva host, ps/top) before "
                    "freeing caches, swapping or killing anything; act only with approval."
                ),
            )
        )
    load = reading.load_average
    if load and reading.cpu_count and reading.cpu_count > 0:
        per_core = load[0] / reading.cpu_count
        if per_core >= vitals.LOAD_PER_CORE_LIMIT:
            out.append(
                Finding(
                    "host:high-load",
                    "warning",
                    "performance",
                    "High CPU load",
                    f"1-minute load is {load[0]:.2f} across {reading.cpu_count} cores "
                    f"({per_core:.2f} per core).",
                    suggestion=(
                        "Find the processes driving the queue before changing anything; never kill "
                        "processes on a shared host without confirmation."
                    ),
                )
            )
    out.extend(_vitals_disk_findings(reading))
    out.extend(_vitals_power_findings(reading))
    return _merge_findings(out)


def classify_log_lines(lines: Iterable[str]) -> tuple[Finding, ...]:
    """Classify bounded kernel/system error lines with deterministic signal rules."""
    unique = [line for line in dict.fromkeys(lines) if line]
    if not unique:
        return ()
    matched: dict[str, tuple[_SignalRule, list[str]]] = {}
    for raw in unique:
        cleaned = _clean(raw, _MAX_EVIDENCE_CHARS)
        if not cleaned:
            continue
        for rule in _SIGNAL_RULES:
            if rule.pattern.search(cleaned):
                entry = matched.get(rule.fingerprint)
                if entry is None:
                    matched[rule.fingerprint] = (rule, [cleaned])
                else:
                    entry[1].append(cleaned)
    findings = []
    for rule, hits in matched.values():
        findings.append(
            Finding(
                rule.fingerprint,
                rule.severity,
                rule.area,
                rule.title,
                f"{len(hits)} matching log line(s) in collected system logs.",
                _clean_evidence(hits),
                rule.suggestion,
            )
        )
    return _merge_findings(findings)


def _normalise_unit_name(name: str) -> str:
    cleaned = _clean(name, _MAX_SERVICE_NAME).strip()
    safe = _UNIT_UNSAFE_RE.sub("_", cleaned)
    return safe[:_MAX_SERVICE_NAME] or "unknown-service"


def _service_names(evidence: HostEvidence) -> list[str]:
    names: list[str] = []
    for raw in evidence.failed_services:
        name = _normalise_unit_name(raw)
        if name not in names:
            names.append(name)
    for line in evidence.system_error_lines:
        cleaned = _clean(line, _MAX_EVIDENCE_CHARS)
        for pattern in (_SYSTEMD_FAILED_UNIT_RE, _SYSTEMD_UNIT_FAILED_RE):
            for match in pattern.finditer(cleaned):
                name = _normalise_unit_name(match.group("unit"))
                if name not in names:
                    names.append(name)
    return names


def findings_from_services(evidence: HostEvidence) -> tuple[Finding, ...]:
    """One finding per failed service (bounded), plus an overflow summary."""
    names = _service_names(evidence)
    if not names:
        return ()
    out: list[Finding] = []
    for name in names[:_MAX_SERVICES]:
        matching = [line for line in evidence.system_error_lines if name in line]
        out.append(
            Finding(
                f"service:{name}",
                "high",
                "services",
                f"Service failed: {name}",
                "The service manager or system logs report this unit as failed.",
                _clean_evidence(matching),
                (
                    f"Inspect with 'systemctl status {name}' and 'journalctl -u {name}'; restart or "
                    "repair only with operator approval after confirming the unit name."
                    if facts.os_family() == "linux"
                    else "Inspect the service's status and logs on this OS; restart or repair only "
                    "with operator approval."
                ),
            )
        )
    overflow = names[_MAX_SERVICES:]
    if overflow:
        out.append(
            Finding(
                "service:failed-overflow",
                "high",
                "services",
                f"{len(overflow)} additional failed services",
                f"Failed units beyond the first {_MAX_SERVICES}: {', '.join(overflow[:20])}",
                suggestion="Inspect all failed units together and repair the shared cause first.",
            )
        )
    return _merge_findings(out)


def _normalise_auth_value(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().strip(".,;:\"'()[]")
    if not cleaned or cleaned == "-":
        return None
    return _clean(cleaned, 80)


def _windows_auth_identity(text: str) -> tuple[str | None, str | None] | None:
    lowered = text.lower()
    if "failed to log on" not in lowered and "event id: 4625" not in lowered:
        return None
    ips = [_normalise_auth_value(m.group("ip")) for m in _AUTH_WINDOWS_IP_RE.finditer(text)]
    users = [
        _normalise_auth_value(m.group("user"))
        for m in _AUTH_WINDOWS_ACCOUNT_RE.finditer(text)
    ]
    ip = next((item for item in ips if item), None)
    user = next((item for item in reversed(users) if item), None)
    return ip, user


def _auth_identity(text: str) -> tuple[str | None, str | None] | None:
    windows = _windows_auth_identity(text)
    if windows is not None:
        return windows
    for pattern in (_AUTH_FAILED_PASSWORD_RE, _AUTH_INVALID_USER_RE):
        match = pattern.search(text)
        if match:
            return (
                _normalise_auth_value(match.group("ip")),
                _normalise_auth_value(match.group("user")),
            )
    pam = _AUTH_PAM_FAILURE_RE.search(text)
    if pam:
        rhost = _AUTH_PAM_RHOST_RE.search(text)
        return (
            _normalise_auth_value(rhost.group("ip")) if rhost else None,
            _normalise_auth_value(pam.group("user")),
        )
    return None


def _parse_auth_events(lines: Iterable[str]) -> list[_AuthEvent]:
    events: list[_AuthEvent] = []
    for raw in lines:
        cleaned = _clean(raw, _MAX_EVIDENCE_CHARS)
        if not cleaned:
            continue
        text = cleaned
        weight = 1
        repeat = _AUTH_REPEAT_RE.search(text)
        if repeat:
            weight = max(1, min(int(repeat.group("count")), 100_000))
            text = repeat.group("body")
        identity = _auth_identity(text) or _auth_identity(cleaned)
        if identity is None:
            continue
        ip, user = identity
        events.append(_AuthEvent(ip, user, weight, cleaned))
    return events


def classify_auth_lines(lines: Iterable[str]) -> tuple[Finding, ...]:
    """Aggregate failed authentication attempts from auth logs into one security finding."""
    events = _parse_auth_events(lines)
    if not events:
        return ()
    total = sum(event.weight for event in events)
    source_counts: Counter[str] = Counter()
    user_counts: Counter[str] = Counter()
    for event in events:
        source_counts[event.ip or "unknown source"] += event.weight
        user_counts[event.user or "unknown user"] += event.weight
    max_source = max(source_counts.values(), default=0)
    if max_source >= 20 or total >= 100:
        severity = "critical"
    elif max_source >= 5 or total >= 20:
        severity = "high"
    else:
        severity = "warning"
    title = (
        "Possible brute-force authentication attack"
        if severity in ("high", "critical")
        else "Authentication failures observed"
    )
    top_sources = ", ".join(f"{src} ({count})" for src, count in source_counts.most_common(3))
    targeted = ", ".join(f"{user} ({count})" for user, count in user_counts.most_common(3))
    detail = (
        f"{total} failed authentication event(s) across {len(source_counts)} source(s) "
        "in collected auth logs."
    )
    if top_sources:
        detail += f" Top sources: {top_sources}."
    if targeted:
        detail += f" Targeted users: {targeted}."
    return (
        Finding(
            "auth:failed-logins",
            severity,
            "security",
            title,
            _clean(detail),
            _clean_evidence(event.line for event in events),
            "Review authentication logs, block active sources at the firewall if attempts are ongoing, "
            "confirm SSH uses key-only authentication and preserve logs; rotate credentials if "
            "compromise is suspected. Apply firewall/SSH changes only with operator approval.",
        ),
    )


def _posture_finding(warning: str) -> Finding:
    for rule in _POSTURE_RULES:
        if rule.needle in warning:
            return Finding(
                rule.fingerprint,
                rule.severity,
                rule.area,
                rule.title,
                _clean(warning),
                suggestion=rule.suggestion,
            )
    return Finding(
        "security:posture",
        "warning",
        "security",
        "Security posture warning",
        _clean(warning),
        suggestion=_POSTURE_FALLBACK_SUGGESTION,
    )


def findings_from_security_posture(warnings: Iterable[str]) -> tuple[Finding, ...]:
    return _merge_findings(_posture_finding(warning) for warning in warnings if warning)


def findings_from_advisories(
    hits: Iterable[AdvisoryHit] = (),
    acked_ids: Iterable[str] = (),
) -> tuple[Finding, ...]:
    """Findings from compromised-package advisory hits; acknowledged hits stay visible as info."""
    acked = {str(item).strip() for item in acked_ids}
    severity_map = {"critical": "critical", "high": "high", "medium": "warning", "low": "info"}
    out: list[Finding] = []
    for hit in hits:
        advisory = hit.advisory
        acknowledged = advisory.id in acked
        severity = "info" if acknowledged else severity_map.get(advisory.severity, "warning")
        detail = (
            f"Installed {hit.package}=={hit.installed_version} matches advisory "
            f"{advisory.id} ({advisory.severity})."
        )
        if acknowledged:
            detail += " Operator acknowledged this advisory."
        remediation = "; ".join(
            step.format(hermes_home=display_hermes_home()) for step in advisory.remediation
        )
        out.append(
            Finding(
                f"security:advisory:{advisory.id}:{hit.package}",
                severity,
                "security",
                _clean(advisory.title, 200),
                _clean(detail),
                (_clean(f"{hit.package}=={hit.installed_version}", 160),),
                _clean(remediation, 600),
            )
        )
    return _merge_findings(out)


def findings_from_firewall(firewall: FirewallStatus) -> tuple[Finding, ...]:
    if firewall.state != "inactive":
        return ()
    tool = firewall.tool or "host firewall"
    detail = f"{tool} reports the host firewall is inactive."
    if firewall.detail:
        detail += f" {firewall.detail}"
    return (
        Finding(
            "security:firewall-inactive",
            "warning",
            "security",
            "Host firewall is inactive",
            _clean(detail),
            suggestion=(
                f"Confirm whether a network/cloud firewall or container policy covers this host; if "
                f"not, enable {tool} with least-privilege rules after operator approval."
            ),
        ),
    )


def findings_from_updates(updates: UpdateState) -> tuple[Finding, ...]:
    out: list[Finding] = []
    packages = updates.packages_pending or 0
    security = updates.security_pending or 0
    if security > 0:
        out.append(
            Finding(
                "updates:security-patches",
                "high",
                "updates",
                "Security updates pending",
                _clean(
                    f"{security} security update(s) pending"
                    + (f" ({packages} total package update(s))." if packages else ".")
                ),
                suggestion=(
                    "Apply OS security updates through the system package manager with operator "
                    "approval; prefer staged updates and reboot if required."
                ),
            )
        )
    elif packages > 0:
        out.append(
            Finding(
                "updates:os-packages",
                "warning",
                "updates",
                "OS package updates pending",
                _clean(f"{packages} package update(s) pending."),
                suggestion=(
                    "Review and apply OS package updates through the system package manager with "
                    "operator approval, then verify key services."
                ),
            )
        )
    if updates.reboot_required:
        detail = updates.reboot_detail or "A reboot is required to finish applying updates."
        out.append(
            Finding(
                "updates:reboot-required",
                "warning",
                "updates",
                "Reboot required for updates",
                _clean(detail),
                suggestion=(
                    "Schedule a reboot at a safe time after saving work and warning connected users; "
                    "verify services after reboot."
                ),
            )
        )
    return _merge_findings(out)


def _awareness_short_sha(value: Any) -> str:
    cleaned = _clean(value, 80)
    return cleaned[:8] if cleaned else "unknown"


def _awareness_branch(status: dict[str, Any]) -> str:
    branch = _clean(status.get("branch") or status.get("current_branch") or "default", 120)
    return branch or "default"


def _awareness_apply_suggestion(apply_state: Any, dirty: bool) -> str:
    if dirty or apply_state == "dirty-tree":
        return (
            "Commit or stash local changes, then run 'eva update' (or let the gateway apply "
            "it once the checkout is clean)."
        )
    if apply_state == "disabled":
        return (
            "Run 'eva update' to install it, or set updates.auto_apply: true to let the "
            "gateway apply updates automatically."
        )
    if apply_state in ("spawned", "already-spawning", "update-in-progress"):
        return "Wait for the update to finish, then verify with 'eva update --check'."
    if apply_state == "unavailable":
        return "Run 'eva update' manually from the install checkout."
    return "Run 'eva update' to install it, or let the gateway apply it automatically."


def _awareness_available_finding(status: dict[str, Any]) -> Finding:
    branch = _awareness_branch(status)
    behind = status.get("behind")
    count = f"{behind} commit(s)" if isinstance(behind, int) else "new commits"
    apply_state = status.get("apply")
    dirty = status.get("dirty") is True
    detail = (
        f"Eva is {count} behind origin/{branch} "
        f"({_awareness_short_sha(status.get('current_sha'))} -> "
        f"{_awareness_short_sha(status.get('target_sha'))})."
    )
    notes = {
        "dirty-tree": " Local changes in the checkout prevent automatic apply.",
        "disabled": " Automatic apply is disabled (updates.auto_apply=false).",
        "update-in-progress": " An update is already in progress.",
        "spawned": " A self-update was started; the gateway restarts when it completes.",
        "already-spawning": " Another profile or process is already applying this update.",
        "unavailable": " The updater command could not be resolved.",
    }
    if apply_state in notes:
        detail += notes[apply_state]
    elif dirty:
        detail += " Local changes in the checkout prevent automatic apply."
    spawned = apply_state in ("spawned", "already-spawning", "update-in-progress")
    commits = status.get("commits")
    evidence = _clean_evidence(commits if isinstance(commits, list) else ())
    return Finding(
        "eva:update-available",
        "info" if spawned else "warning",
        "eva",
        "Eva update available from GitHub",
        _clean(detail),
        evidence,
        _awareness_apply_suggestion(apply_state, dirty),
    )


def findings_from_eva_update_awareness(
    awareness: dict[str, Any] | None,
) -> tuple[Finding, ...]:
    """Findings from Eva's cached GitHub self-update status (never performs network I/O)."""
    if not isinstance(awareness, dict):
        return ()
    out: list[Finding] = []
    error = _clean(awareness.get("error"))
    if error:
        message = _clean(awareness.get("message") or error)
        out.append(
            Finding(
                "eva:update-check-failed",
                "warning",
                "eva",
                "Eva update check failed",
                _clean(f"The last GitHub self-update check failed: {message}"),
                suggestion=(
                    "Check network access to GitHub and run 'eva update --check'; inspect "
                    "'eva logs' for details."
                ),
            )
        )
    held = _clean(awareness.get("held"), 120)
    if held:
        out.append(
            Finding(
                "eva:update-held",
                "warning",
                "eva",
                "Eva update held",
                _clean(f"Automatic self-update is holding the available release: {held}."),
                suggestion=(
                    "Run 'eva update' to review the release notice and decide whether to proceed."
                ),
            )
        )
    elif awareness.get("update_available") is True and not error:
        out.append(_awareness_available_finding(awareness))
    apply_state = awareness.get("apply")
    apply_error = _clean(awareness.get("apply_error"))
    if apply_error or apply_state == "spawn-failed":
        detail = apply_error or "The detached self-update process could not be started."
        evidence = ()
        output_path = _clean(awareness.get("output_path"), _MAX_EVIDENCE_CHARS)
        if output_path:
            evidence = (output_path,)
        out.append(
            Finding(
                "eva:self-update-failed",
                "high",
                "eva",
                "Eva self-update failed to start",
                _clean(f"Automatic self-update failed: {detail}"),
                evidence,
                "Inspect 'eva logs update' and run 'eva update' manually after resolving the cause.",
            )
        )
    return _merge_findings(out)


def _eva_update_summary(awareness: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(awareness, dict):
        return None
    behind = awareness.get("behind")
    commits = awareness.get("commits")
    summary: dict[str, Any] = {
        "checked_at": _clean(awareness.get("checked_at"), 80) or None,
        "supported": awareness.get("supported") is True,
        "update_available": awareness.get("update_available") is True,
        "behind": behind if isinstance(behind, int) and behind >= 0 else None,
        "current_sha": _clean(awareness.get("current_sha"), 80) or None,
        "target_sha": _clean(awareness.get("target_sha"), 80) or None,
        "branch": _clean(awareness.get("branch"), 120) or None,
        "dirty": awareness.get("dirty") is True,
        "held": _clean(awareness.get("held"), 120) or None,
        "apply": _clean(awareness.get("apply"), 80) or None,
        "apply_error": _clean(awareness.get("apply_error")),
        "error": _clean(awareness.get("error")),
        "message": _clean(awareness.get("message")),
        "commits": list(_clean_evidence(commits if isinstance(commits, list) else ())),
    }
    output_path = _clean(awareness.get("output_path"), _MAX_EVIDENCE_CHARS)
    if output_path:
        summary["output_path"] = output_path
    return summary


def findings_from_eva_logs(
    error_lines: Iterable[str] = (),
    update_lines: Iterable[str] = (),
    *,
    since_label: str = "window",
) -> tuple[Finding, ...]:
    """Findings from Eva's own errors.log and update.log (already time-filtered by the caller)."""
    out: list[Finding] = []
    errors = [line for line in error_lines if _ERROR_LEVEL_RE.search(line)]
    if errors:
        severity = "high" if len(errors) >= 50 else "warning"
        out.append(
            Finding(
                "eva:errors",
                severity,
                "eva",
                "Eva logged errors recently",
                _clean(
                    f"{len(errors)} ERROR/CRITICAL line(s) in Eva's errors log during the last "
                    f"{since_label}."
                ),
                _clean_evidence(errors[-_MAX_EVIDENCE:]),
                "Inspect with 'eva logs errors --since <window>' and run 'eva doctor'; fix the root "
                "cause before retrying failed work.",
            )
        )
    update_failures = [line for line in update_lines if _UPDATE_FAILURE_RE.search(line)]
    if update_failures:
        out.append(
            Finding(
                "eva:update-failure",
                "warning",
                "eva",
                "Eva update log contains failures",
                _clean(
                    f"{len(update_failures)} failure marker(s) in Eva's update log during the last "
                    f"{since_label}."
                ),
                _clean_evidence(update_failures[-_MAX_EVIDENCE:]),
                "Inspect 'eva logs update' and rerun 'eva update' after resolving the cause; include "
                "the last error when reporting it.",
            )
        )
    return _merge_findings(out)


def findings_from_evidence(
    evidence: HostEvidence,
    *,
    security_warnings: Iterable[str] = (),
    advisory_hits: Iterable[AdvisoryHit] = (),
    acked_ids: Iterable[str] = (),
    eva_errors: Iterable[str] = (),
    eva_update: Iterable[str] = (),
    eva_update_awareness: dict[str, Any] | None = None,
    since_label: str = "window",
) -> tuple[Finding, ...]:
    """All findings derivable from one HostEvidence snapshot and supplied detector results."""
    return _merge_findings(
        (
            *classify_log_lines((*evidence.kernel_lines, *evidence.system_error_lines)),
            *findings_from_services(evidence),
            *classify_auth_lines(evidence.auth_lines),
            *findings_from_security_posture(security_warnings),
            *findings_from_advisories(advisory_hits, acked_ids),
            *findings_from_firewall(evidence.firewall),
            *findings_from_updates(evidence.updates),
            *findings_from_eva_logs(eva_errors, eva_update, since_label=since_label),
            *findings_from_eva_update_awareness(eva_update_awareness),
        )
    )


def _parse_since(since_str: str) -> float | None:
    match = re.match(r"^(\d+)\s*([smhd])$", str(since_str).strip().lower())
    if not match:
        return None
    amount = int(match.group(1))
    if amount <= 0:
        return None
    hours = {"s": 1 / 3600, "m": 1 / 60, "h": 1, "d": 24}[match.group(2)]
    return amount * hours


def _disk_paths() -> tuple[str, ...]:
    candidates = [os.path.expanduser("~")]
    with suppress(OSError):
        candidates.append(os.getcwd())
    return tuple(dict.fromkeys(path for path in candidates if path))


def _tail_log(path: Path | None, name: str) -> tuple[EvidenceSource, tuple[str, ...]]:
    if path is None:
        return EvidenceSource(name, "unavailable", "log path is not defined"), ()
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            start = max(0, size - _MAX_LOG_TAIL_BYTES)
            handle.seek(start)
            data = handle.read(_MAX_LOG_TAIL_BYTES)
    except FileNotFoundError:
        return EvidenceSource(name, "missing", str(path)), ()
    except PermissionError:
        return EvidenceSource(name, "permission_denied", str(path)), ()
    except OSError as exc:
        logger.debug("Could not read %s: %s", path, exc, exc_info=True)
        return EvidenceSource(name, "error", _clean(exc, _MAX_EVIDENCE_CHARS)), ()
    lines = data.decode("utf-8", errors="replace").splitlines()
    if start > 0 and lines:
        lines = lines[1:]
    lines = lines[-_MAX_LOG_TAIL_LINES:]
    return EvidenceSource(name, "ok", f"{path.name}: {len(lines)} tail line(s)"), tuple(lines)


def _filter_log_window(lines: Sequence[str], since_dt: datetime) -> tuple[str, ...]:
    line_filter = eva_logs._LineFilter(since=since_dt)
    return tuple(line for line in lines if line_filter(line))


def _safe_advisory_hits() -> tuple[AdvisoryHit, ...]:
    try:
        return tuple(detect_compromised())
    except Exception:
        logger.warning("Could not check security advisories", exc_info=True)
        return ()


def _safe_acked_ids() -> frozenset[str]:
    try:
        return frozenset(get_acked_ids())
    except Exception:
        logger.warning("Could not load advisory acknowledgements", exc_info=True)
        return frozenset()


def _security_warnings() -> tuple[str, ...]:
    config = None
    try:
        from hermes_cli.config import load_config

        loaded = load_config()
        config = loaded if isinstance(loaded, dict) else None
    except Exception:
        logger.debug("Could not load config for diagnosis posture audit", exc_info=True)
    return tuple(run_security_audit(hermes_home=Path(get_hermes_home()), config=config))


def collect_diagnosis(since_str: str = "24h") -> Diagnosis:
    """Collect bounded evidence and produce deterministic findings for one snapshot."""
    hours = _parse_since(since_str)
    if hours is None:
        raise ValueError(f"Invalid --since value: {since_str!r}")
    cutoff = eva_logs._parse_since(since_str)
    if cutoff is None:
        raise ValueError(f"Invalid --since value: {since_str!r}")
    evidence = collect_host_evidence(since_hours=hours)
    reading = vitals.read_host_vitals(_disk_paths())
    error_source, raw_errors = _tail_log(eva_logs.log_file_path("errors"), "eva-errors")
    update_source, raw_update = _tail_log(eva_logs.log_file_path("update"), "eva-update")
    errors_window = _filter_log_window(raw_errors, cutoff)
    update_window = _filter_log_window(raw_update, cutoff)
    awareness = update_awareness.read_status()
    findings = _merge_findings(
        (
            *findings_from_vitals(reading),
            *findings_from_evidence(
                evidence,
                security_warnings=_security_warnings(),
                advisory_hits=_safe_advisory_hits(),
                acked_ids=_safe_acked_ids(),
                eva_errors=errors_window,
                eva_update=update_window,
                eva_update_awareness=awareness,
                since_label=since_str.strip(),
            ),
        )
    )
    sources = (*evidence.sources, error_source, update_source)
    return Diagnosis(
        hostname=reading.hostname or facts.machine_name() or "unknown",
        since=str(since_str).strip(),
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        findings=findings,
        sources=sources,
        firewall=evidence.firewall,
        updates=evidence.updates,
        vitals=reading,
        eva_update=_eva_update_summary(awareness),
    )


def _severity_counts(findings: Iterable[Finding]) -> dict[str, int]:
    counts = {severity: 0 for severity in SEVERITY_ORDER}
    for finding in findings:
        if finding.severity in counts:
            counts[finding.severity] += 1
    return counts


def diagnosis_to_dict(diagnosis: Diagnosis) -> dict[str, Any]:
    counts = _severity_counts(diagnosis.findings)
    payload = {
        "hostname": diagnosis.hostname,
        "generated_at": diagnosis.generated_at,
        "since": diagnosis.since,
        "status": "attention" if diagnosis.exit_code else "ok",
        "summary": counts,
        "findings": [finding.to_dict() for finding in diagnosis.findings],
        "sources": [
            {"name": source.name, "status": source.status, "detail": source.detail}
            for source in diagnosis.sources
        ],
        "firewall": {
            "state": diagnosis.firewall.state,
            "tool": diagnosis.firewall.tool,
            "detail": diagnosis.firewall.detail,
        },
        "updates": {
            "reboot_required": diagnosis.updates.reboot_required,
            "reboot_detail": diagnosis.updates.reboot_detail,
            "packages_pending": diagnosis.updates.packages_pending,
            "security_pending": diagnosis.updates.security_pending,
            "detail": diagnosis.updates.detail,
        },
        "vitals": vitals.vitals_to_dict(diagnosis.vitals),
    }
    if diagnosis.eva_update is not None:
        payload["eva_update"] = diagnosis.eva_update
    return payload


def _severity_style(severity: str) -> tuple[str, Any]:
    if severity == "critical":
        return "✗", Colors.RED
    if severity == "high":
        return "!", Colors.RED
    if severity == "warning":
        return "!", Colors.YELLOW
    return "·", Colors.CYAN


def _render_finding(finding: Finding) -> list[str]:
    marker, shade = _severity_style(finding.severity)
    lines = [
        f"  {color(marker, shade)} {color(finding.severity.upper(), shade, Colors.BOLD)} "
        f"{finding.fingerprint} — {finding.title}"
    ]
    if finding.detail:
        lines.append(f"      {finding.detail}")
    if finding.evidence:
        lines.append("      Evidence:")
        lines.extend(f"        - {item}" for item in finding.evidence)
    if finding.suggestion:
        lines.append(f"      Fix: {finding.suggestion}")
    return lines


def _render_sources(sources: Sequence[EvidenceSource]) -> list[str]:
    lines = [color("◆ Evidence sources", Colors.CYAN, Colors.BOLD)]
    if not sources:
        lines.append("  No evidence sources were attempted.")
        return lines
    for source in sources:
        detail = _clean(source.detail, _MAX_EVIDENCE_CHARS)
        suffix = f" — {detail}" if detail else ""
        lines.append(f"  {source.name:<14} {source.status}{suffix}")
    return lines


def render_report(diagnosis: Diagnosis, *, ledger_info: dict[str, Any] | None = None) -> str:
    """Human-readable diagnosis report."""
    counts = _severity_counts(diagnosis.findings)
    lines = [color("◆ Diagnosis", Colors.CYAN, Colors.BOLD)]
    lines.append(f"  Host             {diagnosis.hostname}")
    lines.append(f"  Window           {diagnosis.since}")
    lines.append(
        "  Summary          "
        + "  ".join(f"{name}: {counts[name]}" for name in ("critical", "high", "warning", "info"))
    )
    lines.append("")
    if diagnosis.findings:
        for finding in diagnosis.findings:
            lines.extend(_render_finding(finding))
    else:
        lines.append(
            f"  {color('✓', Colors.GREEN)} No issues detected across collected host evidence"
        )
    lines.extend(["", *_render_sources(diagnosis.sources)])
    if ledger_info is not None:
        lines.extend(["", color("◆ Diagnosis ledger", Colors.CYAN, Colors.BOLD)])
        if ledger_info.get("error"):
            lines.append(f"  ! Could not update ledger: {ledger_info['error']}")
        else:
            lines.append(
                f"  Recorded {ledger_info.get('recorded', 0)} finding(s) in this profile's ledger."
            )
        not_observed = ledger_info.get("not_observed") or []
        if not_observed:
            lines.append("  Still open from earlier scans but not observed now:")
            lines.extend(f"    - {fingerprint}" for fingerprint in not_observed)
            lines.append("    Confirm and mark resolved with: eva diagnose --resolve <fingerprint>")
    return "\n".join(lines)


def ledger_file_path() -> Path:
    return Path(get_hermes_home()) / "state" / "diagnose-ledger.jsonl"


@contextmanager
def _ledger_lock(path: Path):
    from hermes_cli.auth import _file_lock

    lock_path = path.with_name(f"{path.name}.lock")
    with _file_lock(
        lock_path,
        threading.local(),
        _LEDGER_LOCK_TIMEOUT,
        f"Timed out waiting for diagnosis ledger lock ({path})",
    ):
        yield path


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_record(line: str) -> dict[str, Any] | None:
    try:
        record = json.loads(line)
    except ValueError:
        return None
    if not isinstance(record, dict):
        return None
    if record.get("event") not in ("observed", "resolved"):
        return None
    fingerprint = record.get("fingerprint")
    if not isinstance(fingerprint, str) or not fingerprint.strip():
        return None
    return record


def read_ledger(path: Path | None = None) -> list[dict[str, Any]]:
    """Read a bounded tail of the profile ledger; malformed lines are skipped."""
    target = path or ledger_file_path()
    try:
        with target.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            start = max(0, size - _LEDGER_MAX_READ_BYTES)
            handle.seek(start)
            data = handle.read(_LEDGER_MAX_READ_BYTES)
    except FileNotFoundError:
        return []
    except OSError as exc:
        logger.debug("Could not read diagnosis ledger %s: %s", target, exc, exc_info=True)
        return []
    lines = data.decode("utf-8", errors="replace").splitlines()
    if start > 0 and lines:
        lines = lines[1:]
    if len(lines) > _LEDGER_MAX_LINES:
        lines = lines[-_LEDGER_MAX_LINES:]
    records: list[dict[str, Any]] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        record = _parse_record(stripped)
        if record is not None:
            records.append(record)
    return records


def _record_text(record: dict[str, Any], key: str, limit: int) -> str:
    value = record.get(key, "")
    return _clean(value if isinstance(value, str) else "", limit)


def _observed_record(finding: Finding, at: str, hostname: str) -> dict[str, str]:
    severity = finding.severity if finding.severity in SEVERITY_ORDER else "warning"
    return {
        "event": "observed",
        "at": at,
        "host": _clean(hostname, 80),
        "fingerprint": _clean(finding.fingerprint, _MAX_LEDGER_FINGERPRINT),
        "severity": severity,
        "area": _clean(finding.area, 60),
        "title": _clean(finding.title, 200),
        "detail": _clean(finding.detail, 240),
        "suggestion": _clean(finding.suggestion, 300),
    }


def _resolved_record(fingerprint: str, at: str, hostname: str, note: str) -> dict[str, str]:
    return {
        "event": "resolved",
        "at": at,
        "host": _clean(hostname, 80),
        "fingerprint": _clean(fingerprint, _MAX_LEDGER_FINGERPRINT),
        "note": _clean(note, _MAX_NOTE_CHARS),
    }


def _append_ledger_records(records: Sequence[dict[str, str]]) -> None:
    if not records:
        return
    path = ledger_file_path()
    mkdir_under_hermes_home(path.parent)
    payload = "".join(
        json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        for record in records
    )
    with _ledger_lock(path):
        with path.open("a", encoding="utf-8") as handle:
            handle.write(payload)
        with suppress(OSError):
            os.chmod(path, 0o600)


def record_findings(findings: Iterable[Finding], *, hostname: str) -> int:
    """Append one observed record per finding; returns the number appended."""
    items = list(findings)
    if not items:
        return 0
    at = _now_iso()
    records = [_observed_record(finding, at, hostname) for finding in items]
    _append_ledger_records(records)
    return len(records)


def summarize_incidents(records: Iterable[dict[str, Any]]) -> tuple[Incident, ...]:
    """Aggregate observed/resolved ledger records into per-fingerprint incidents."""
    states: dict[str, dict[str, Any]] = {}
    for record in records:
        event = record.get("event")
        fingerprint = _record_text(record, "fingerprint", _MAX_LEDGER_FINGERPRINT).strip()
        if not fingerprint or event not in ("observed", "resolved"):
            continue
        at = _record_text(record, "at", 64)
        host = _record_text(record, "host", 80)
        state = states.get(fingerprint)
        if event == "observed":
            if state is None:
                state = {
                    "fingerprint": fingerprint,
                    "status": "open",
                    "host": host,
                    "first_seen": at,
                    "last_seen": at,
                    "observations": 0,
                    "severity": "warning",
                    "area": "unknown",
                    "title": fingerprint,
                    "detail": "",
                    "suggestion": "",
                    "resolved_at": None,
                    "note": "",
                }
                states[fingerprint] = state
            state["host"] = host or state["host"]
            state["last_seen"] = at
            state["observations"] += 1
            state["status"] = "open"
            state["resolved_at"] = None
            state["note"] = ""
            severity = _record_text(record, "severity", 20)
            state["severity"] = severity if severity in SEVERITY_ORDER else "warning"
            state["area"] = _record_text(record, "area", 60) or "unknown"
            state["title"] = _record_text(record, "title", 200) or fingerprint
            state["detail"] = _record_text(record, "detail", 240)
            state["suggestion"] = _record_text(record, "suggestion", 300)
            continue
        if state is None:
            state = {
                "fingerprint": fingerprint,
                "status": "resolved",
                "host": host,
                "first_seen": at,
                "last_seen": at,
                "observations": 0,
                "severity": "info",
                "area": "unknown",
                "title": fingerprint,
                "detail": "",
                "suggestion": "",
                "resolved_at": at,
                "note": "",
            }
            states[fingerprint] = state
        state["status"] = "resolved"
        state["resolved_at"] = at
        state["note"] = _record_text(record, "note", _MAX_NOTE_CHARS)
        state["host"] = host or state["host"]
    incidents = [Incident(**state) for state in states.values()]
    open_items = sorted(
        (item for item in incidents if item.status == "open"),
        key=lambda item: item.last_seen,
        reverse=True,
    )
    resolved_items = sorted(
        (item for item in incidents if item.status != "open"),
        key=lambda item: item.last_seen,
        reverse=True,
    )
    return tuple((*open_items, *resolved_items))


def incident_history(limit: int = 20) -> tuple[Incident, ...]:
    return summarize_incidents(read_ledger())[:limit]


def resolve_incident(
    fingerprint: str, note: str = "", *, hostname: str | None = None
) -> dict[str, str] | None:
    """Append a resolution record when *fingerprint* exists in this profile's ledger."""
    clean_fp = _clean(fingerprint, _MAX_LEDGER_FINGERPRINT).strip()
    if not clean_fp:
        return None
    incidents = {item.fingerprint: item for item in summarize_incidents(read_ledger())}
    if clean_fp not in incidents:
        return None
    at = _now_iso()
    host = hostname if hostname is not None else facts.machine_name()
    record = _resolved_record(clean_fp, at, host, note)
    _append_ledger_records([record])
    return {
        "fingerprint": record["fingerprint"],
        "at": record["at"],
        "note": record["note"],
    }


def render_history(incidents: Sequence[Incident], *, limit: int) -> str:
    lines = [color("◆ Diagnosis history", Colors.CYAN, Colors.BOLD)]
    if not incidents:
        lines.append("  No diagnosis incidents recorded in this profile.")
        return "\n".join(lines)
    for incident in incidents:
        if incident.status == "open":
            marker, shade = _severity_style(incident.severity)
        else:
            marker, shade = "✓", Colors.GREEN
        lines.append(
            f"  {color(marker, shade)} [{incident.status}] {incident.severity.upper()} "
            f"{incident.fingerprint} — {incident.title}"
        )
        lines.append(
            f"      seen {incident.observations}x · first {incident.first_seen} · "
            f"last {incident.last_seen}"
        )
        if incident.status == "resolved":
            suffix = f" · {incident.note}" if incident.note else ""
            lines.append(f"      resolved {incident.resolved_at}{suffix}")
        if incident.detail:
            lines.append(f"      {incident.detail}")
    if len(incidents) >= limit:
        lines.append(f"  Showing up to {limit} incident(s); use --limit for more.")
    return "\n".join(lines)


def history_to_dict(incidents: Sequence[Incident], *, limit: int) -> dict[str, Any]:
    return {
        "generated_at": _now_iso(),
        "hostname": facts.machine_name() or "unknown",
        "limit": limit,
        "incidents": [incident.to_dict() for incident in incidents],
    }


def _cmd_history(args) -> int:
    limit = getattr(args, "limit", 20)
    if not isinstance(limit, int) or limit <= 0:
        print(color("--limit must be a positive integer", Colors.RED), file=sys.stderr)
        return 2
    incidents = incident_history(limit)
    if getattr(args, "json", False):
        print(json.dumps(history_to_dict(incidents, limit=limit), indent=2, sort_keys=True))
    else:
        print(render_history(incidents, limit=limit))
    return 0


def _cmd_resolve(args) -> int:
    fingerprint = str(args.resolve).strip()
    note = getattr(args, "note", "") or ""
    try:
        result = resolve_incident(fingerprint, note, hostname=facts.machine_name())
    except (OSError, TimeoutError) as exc:
        print(
            color(f"Could not update diagnosis ledger: {_clean(exc, 200)}", Colors.RED),
            file=sys.stderr,
        )
        return 1
    if result is None:
        print(
            color(f"Unknown diagnosis fingerprint: {fingerprint}", Colors.RED),
            file=sys.stderr,
        )
        return 2
    if getattr(args, "json", False):
        print(json.dumps({"resolved": result}, indent=2, sort_keys=True))
    else:
        suffix = f" — {result['note']}" if result["note"] else ""
        print(f"{color('✓', Colors.GREEN)} Resolved {result['fingerprint']}{suffix}")
    return 0


def cmd_diagnose(args) -> int:
    """Run ``eva diagnose``: read-only by default, optional ledger writes."""
    history = bool(getattr(args, "history", False))
    remember = bool(getattr(args, "remember", False))
    resolve = getattr(args, "resolve", None)
    note = getattr(args, "note", None)
    if history:
        if remember or resolve is not None or note:
            print(
                color("--history cannot be combined with --remember/--resolve/--note", Colors.RED),
                file=sys.stderr,
            )
            return 2
        return _cmd_history(args)
    if resolve is not None:
        if remember:
            print(color("--resolve cannot be combined with --remember", Colors.RED), file=sys.stderr)
            return 2
        if not str(resolve).strip():
            print(color("--resolve requires a fingerprint", Colors.RED), file=sys.stderr)
            return 2
        return _cmd_resolve(args)
    if note:
        print(color("--note requires --resolve", Colors.RED), file=sys.stderr)
        return 2
    since = getattr(args, "since", "24h") or "24h"
    if _parse_since(since) is None:
        print(
            color(
                f"Invalid --since value {since!r}; use examples like 30m, 1h or 2d",
                Colors.RED,
            ),
            file=sys.stderr,
        )
        return 2
    diagnosis = collect_diagnosis(since)
    ledger_info: dict[str, Any] | None = None
    exit_code = diagnosis.exit_code
    if remember:
        try:
            existing = summarize_incidents(read_ledger())
            current = {finding.fingerprint for finding in diagnosis.findings}
            not_observed = sorted(
                item.fingerprint
                for item in existing
                if item.status == "open" and item.fingerprint not in current
            )
            recorded = record_findings(diagnosis.findings, hostname=diagnosis.hostname)
            ledger_info = {"recorded": recorded, "not_observed": not_observed}
        except (OSError, TimeoutError) as exc:
            ledger_info = {
                "recorded": 0,
                "not_observed": [],
                "error": _clean(exc, 200),
            }
            exit_code = exit_code or 1
    if getattr(args, "json", False):
        payload = diagnosis_to_dict(diagnosis)
        if ledger_info is not None:
            payload["ledger"] = ledger_info
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(render_report(diagnosis, ledger_info=ledger_info))
    return exit_code
