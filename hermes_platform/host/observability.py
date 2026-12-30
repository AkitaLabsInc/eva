"""Bounded, read-only operating-system evidence for host diagnosis.

Every collector degrades to a source status instead of raising: a container without ``systemd``, a
desktop without permission to read ``auth.log`` or a non-Linux host without update markers still
returns whatever evidence is readable. Subprocesses are resolved through
:mod:`hermes_platform.resolver`, run without a shell, and bounded by a timeout and an output cap.

Log text is untrusted data. It is stripped of ANSI escapes and control characters, secrets are
redacted and each line is clipped before it leaves this module. Nothing here executes log content
or changes host state.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from hermes_platform.host import facts
from hermes_platform.host.netbsd import sensors, services
from hermes_platform.resolver.core import locate_command

_COMMAND_TIMEOUT_SECONDS = 5.0
_MAX_OUTPUT_BYTES = 262_144
_MAX_STDERR_CHARS = 200
_MAX_DETAIL_CHARS = 240
_MAX_LINE_CHARS = 240
_MAX_KERNEL_LINES = 200
_MAX_ERROR_LINES = 200
_MAX_AUTH_LINES = 400
_MAX_TAIL_BYTES = 262_144
_MAX_UPDATE_MARKER_BYTES = 8_192
_MAX_WINDOWS_EVENTS = 40
_KNOWN_BIN_DIRS = ("/usr/sbin", "/sbin")

_ANSI_RE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_URL_CREDENTIAL_RE = re.compile(r"(?i)(\b[a-z][a-z0-9+.-]*://[^/\s:@]+:)[^@\s/]+@")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_SECRET_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|authorization|credential|session[_-]?id)\b"
    r"(\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_TOKEN_PREFIX_RE = re.compile(
    r"\b(?:ghp_|gho_|ghu_|ghs_|ghr_|github_pat_|sk-|xox[baprs]-)[A-Za-z0-9_-]{10,}"
)
_ERROR_LINE_RE = re.compile(
    r"(?i)\b(error|failed|failure|fatal|critical|panic|oom|out of memory|segfault|"
    r"segmentation fault|denied|refused|timed out|timeout|corrupt|read-only)\b"
)
_AUTH_LINE_RE = re.compile(
    r"(?i)(?:sshd|ssh\[|failed password|invalid user|authentication failure|pam_|sudo:|"
    r"su:|login\[|failed login|login failed|logon failure|account failed to log on|"
    r"event id:?\s*4625|maximum authentication attempts|break-in attempt|"
    r"session opened for user root)"
)
_PERMISSION_DENIED_MARKERS = (
    "permission denied",
    "operation not permitted",
    "must be root",
    "need to be root",
    "access is denied",
    "insufficient privilege",
    "not authorized",
    "requires elevation",
    "run as root",
)
_UNAVAILABLE_MARKERS = (
    "system has not been booted with systemd",
    "failed to connect to bus",
    "can't connect to system bus",
    "no journal files were found",
)


@dataclass(frozen=True)
class EvidenceSource:
    name: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class FirewallStatus:
    state: str = "unknown"
    tool: str = ""
    detail: str = ""


@dataclass(frozen=True)
class UpdateState:
    reboot_required: bool = False
    reboot_detail: str = ""
    packages_pending: int | None = None
    security_pending: int | None = None
    detail: str = ""


@dataclass(frozen=True)
class HostEvidence:
    sources: tuple[EvidenceSource, ...]
    kernel_lines: tuple[str, ...] = ()
    system_error_lines: tuple[str, ...] = ()
    auth_lines: tuple[str, ...] = ()
    failed_services: tuple[str, ...] = ()
    firewall: FirewallStatus = FirewallStatus()
    updates: UpdateState = UpdateState()


@dataclass(frozen=True)
class _RunResult:
    status: str
    stdout: str = ""
    detail: str = ""


@dataclass(frozen=True)
class _Collected:
    lines: tuple[str, ...]
    source: EvidenceSource


@dataclass(frozen=True)
class _Tail:
    status: str
    text: str = ""
    detail: str = ""


def redact_secrets(text: str) -> str:
    """Replace credential-like values before text is reported or persisted."""
    cleaned = _URL_CREDENTIAL_RE.sub(r"\1<redacted>@", text)
    cleaned = _BEARER_RE.sub("Bearer <redacted>", cleaned)
    cleaned = _SECRET_ASSIGNMENT_RE.sub(r"\1\2<redacted>", cleaned)
    return _TOKEN_PREFIX_RE.sub("<redacted>", cleaned)


def sanitize_log_text(text: str, limit: int = _MAX_LINE_CHARS) -> str:
    """Strip escapes/control characters, redact secrets, collapse whitespace and clip."""
    if limit <= 0:
        return ""
    cleaned = _ANSI_RE.sub(" ", text)
    cleaned = _CONTROL_RE.sub(" ", cleaned)
    cleaned = redact_secrets(cleaned)
    collapsed = " ".join(cleaned.split())
    return collapsed[:limit].rstrip()


def parse_systemctl_failed(text: str) -> tuple[str, ...]:
    """Return unique failed unit names from ``systemctl --failed --no-legend``."""
    units: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("●* ").strip()
        if not line:
            continue
        name = line.split()[0]
        if name == "UNIT" or not re.fullmatch(r"[A-Za-z0-9_.@:\\-]+", name):
            continue
        if name not in units:
            units.append(sanitize_log_text(name, 120))
    return tuple(units)


def parse_launchctl_failed(text: str) -> tuple[str, ...]:
    """Return launchd jobs that exited non-zero from ``launchctl list``."""
    failed: list[str] = []
    for raw in text.splitlines():
        parts = raw.split(None, 2)
        if len(parts) < 3 or parts[0] != "-":
            continue
        try:
            status = int(parts[1])
        except ValueError:
            continue
        if status == 0:
            continue
        label = sanitize_log_text(parts[2], 100)
        if label:
            failed.append(f"{label} (exit {status})")
    return tuple(failed)


def parse_ufw_status(text: str) -> tuple[str, str]:
    """Parse ``ufw status`` into a firewall state and human detail."""
    match = re.search(r"(?im)^\s*Status:\s*(active|inactive)\b", text)
    if match is None:
        return "unknown", ""
    state = match.group(1).lower()
    if state == "inactive":
        return "inactive", "ufw is inactive"
    rules = len(re.findall(r"(?im)^\s*(?:ALLOW|DENY|LIMIT|REJECT)\b", text))
    return "active", f"ufw is active ({rules} rule lines)"


def parse_firewall_cmd_state(text: str) -> tuple[str, str]:
    """Parse ``firewalld --state`` output, including its not-running exit path."""
    lower = text.lower()
    if "not running" in lower:
        return "inactive", "firewalld is not running"
    if re.search(r"\brunning\b", lower):
        return "active", "firewalld is running"
    return "unknown", ""


def parse_nft_ruleset(text: str) -> tuple[str, str]:
    """Interpret an nftables ruleset listing."""
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        return "inactive", "nftables rule set is empty"
    return "active", f"nftables has {len(lines)} rule lines"


def parse_iptables_policy(text: str) -> tuple[str, str]:
    """Interpret ``iptables -S``; a bare permissive policy is reported as inactive."""
    policies = dict(re.findall(r"(?m)^-P\s+(\w+)\s+(ACCEPT|DROP|REJECT)\b", text))
    rules = sum(1 for line in text.splitlines() if line.startswith("-A "))
    policy = policies.get("INPUT", "")
    if rules:
        if policy in ("DROP", "REJECT"):
            return "active", f"iptables INPUT policy {policy} with {rules} rules"
        return "unknown", f"iptables has {rules} rules but INPUT policy is {policy or 'unknown'}"
    if policy in ("DROP", "REJECT"):
        return "active", f"iptables INPUT policy {policy} with no rules"
    if policy == "ACCEPT":
        return "inactive", "iptables INPUT policy ACCEPT with no rules"
    return "unknown", ""


def parse_socketfilterfw_state(text: str) -> tuple[str, str]:
    """Parse macOS application firewall global state."""
    lower = text.lower()
    if "firewall is enabled" in lower:
        return "active", "macOS application firewall is enabled"
    if "firewall is disabled" in lower:
        return "inactive", "macOS application firewall is disabled"
    return "unknown", ""


def parse_powershell_firewall(text: str) -> tuple[str, str]:
    """Parse ``Name=True`` profiles emitted by the Windows firewall query."""
    profiles: list[tuple[str, bool]] = []
    for line in text.splitlines():
        name, separator, raw_value = line.partition("=")
        value = raw_value.strip().lower()
        if not separator or value not in ("true", "false"):
            continue
        profiles.append((sanitize_log_text(name, 40) or "profile", value == "true"))
    if not profiles:
        return "unknown", ""
    disabled = [name for name, enabled in profiles if not enabled]
    if disabled:
        return "inactive", "Windows firewall disabled for: " + ", ".join(disabled)
    return "active", "Windows firewall enabled for: " + ", ".join(name for name, _ in profiles)


def parse_pfctl_info(text: str) -> tuple[str, str]:
    """Parse ``pfctl -s info`` status on BSD."""
    match = re.search(r"(?im)^\s*Status:\s*(Enabled|Disabled)\b", text)
    if match is None:
        return "unknown", ""
    if match.group(1).lower() == "enabled":
        return "active", "pf is enabled"
    return "inactive", "pf is disabled"


def parse_updates_available(text: str) -> tuple[int | None, int | None]:
    """Return ``(packages_pending, security_pending)`` from update-notifier's marker."""
    packages = re.search(r"(?i)(\d+)\s+packages?\s+can\s+be\s+updated", text)
    security = re.search(r"(?i)(\d+)\s+(?:updates?\s+are\s+)?security\s+updates?", text)
    return (
        int(packages.group(1)) if packages else None,
        int(security.group(1)) if security else None,
    )


def _looks_permission_denied(text: str) -> bool:
    lower = text.lower()
    return any(marker in lower for marker in _PERMISSION_DENIED_MARKERS)


def _looks_unavailable(text: str) -> bool:
    lower = text.lower()
    return any(marker in lower for marker in _UNAVAILABLE_MARKERS)


def _run_command(
    name: str,
    args: tuple[str, ...],
    *,
    timeout: float = _COMMAND_TIMEOUT_SECONDS,
    known_dirs: tuple[str, ...] = _KNOWN_BIN_DIRS,
) -> _RunResult:
    resolution = locate_command(name, known_dirs=known_dirs)
    command = resolution.command
    if not command:
        return _RunResult("unavailable", detail=f"{name} not found")
    argv = [*command, *args]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            check=False,
            creationflags=creationflags,
        )
    except subprocess.TimeoutExpired:
        return _RunResult("timeout", detail=f"{name} timed out after {timeout:g}s")
    except (OSError, ValueError) as exc:
        return _RunResult("error", detail=sanitize_log_text(str(exc), 160))
    stdout_bytes = completed.stdout or b""
    truncated = len(stdout_bytes) > _MAX_OUTPUT_BYTES
    stdout = stdout_bytes[:_MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
    stderr = sanitize_log_text((completed.stderr or b"")[-8192:].decode("utf-8", errors="replace"), _MAX_STDERR_CHARS)
    if completed.returncode == 0:
        return _RunResult("ok", stdout=stdout, detail="output truncated" if truncated else "")
    if _looks_permission_denied(stderr):
        return _RunResult("permission_denied", stdout=stdout, detail=stderr or f"{name}: permission denied")
    if _looks_unavailable(stderr):
        return _RunResult("unavailable", stdout=stdout, detail=stderr or f"{name}: service unavailable")
    detail = stderr or f"{name} exited with status {completed.returncode}"
    return _RunResult("error", stdout=stdout, detail=detail)


def _tail_file(paths: tuple[str, ...], *, max_lines: int, max_bytes: int = _MAX_TAIL_BYTES) -> _Tail:
    permission_detail = ""
    error_detail = ""
    for raw in paths:
        path = Path(raw)
        try:
            is_file = path.is_file()
        except OSError as exc:
            error_detail = error_detail or f"{raw}: {sanitize_log_text(str(exc), 80)}"
            continue
        if not is_file:
            continue
        try:
            with path.open("rb") as handle:
                size = handle.seek(0, os.SEEK_END)
                start = max(0, size - max_bytes)
                handle.seek(start)
                data = handle.read(max_bytes)
        except PermissionError:
            permission_detail = permission_detail or f"{raw}: permission denied"
            continue
        except OSError as exc:
            error_detail = error_detail or f"{raw}: {sanitize_log_text(str(exc), 80)}"
            continue
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if start > 0 and lines:
            lines = lines[1:]
        kept = [sanitize_log_text(line) for line in lines[-max_lines:]]
        return _Tail("ok", "\n".join(line for line in kept if line), raw)
    if permission_detail:
        return _Tail("permission_denied", detail=permission_detail)
    if error_detail:
        return _Tail("error", detail=error_detail)
    return _Tail("unavailable", detail=f"no readable file at {', '.join(paths)}")


def _read_small_file(path: str, limit: int = _MAX_UPDATE_MARKER_BYTES) -> tuple[str, str]:
    try:
        with open(path, "rb") as handle:
            data = handle.read(limit)
    except FileNotFoundError:
        return "missing", ""
    except PermissionError:
        return "permission_denied", ""
    except OSError as exc:
        return "error", sanitize_log_text(str(exc), 100)
    return "ok", data.decode("utf-8", errors="replace")


def _sanitized_lines(text: str, max_lines: int) -> tuple[str, ...]:
    lines = [sanitize_log_text(line) for line in text.splitlines()]
    return tuple(line for line in lines if line)[-max_lines:]


def _filtered_lines(text: str, pattern: re.Pattern[str], max_lines: int) -> tuple[str, ...]:
    lines = [sanitize_log_text(line) for line in text.splitlines()]
    matched = [line for line in lines if line and pattern.search(line)]
    return tuple(matched[-max_lines:])


def _compact_windows_events(text: str, max_events: int = _MAX_WINDOWS_EVENTS) -> tuple[str, ...]:
    blocks = re.split(r"(?m)^(?=Event\[\d+\]:)", text)
    events: list[str] = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if lines:
            events.append(sanitize_log_text(" | ".join(lines)))
    if not events:
        return _sanitized_lines(text, max_events)
    return tuple(events[-max_events:])


def _journal_since(hours: float) -> str:
    seconds = max(1, round(hours * 3600))
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h ago"
    if seconds % 60 == 0:
        return f"{seconds // 60}min ago"
    return f"{seconds}s ago"


def _combine_failures(attempts: list[tuple[str, str, str]]) -> tuple[str, str]:
    statuses = [status for _, status, _ in attempts]
    if "permission_denied" in statuses:
        status = "permission_denied"
    elif "timeout" in statuses:
        status = "timeout"
    elif "error" in statuses:
        status = "error"
    else:
        status = "unavailable"
    parts = []
    for label, attempt_status, detail in attempts:
        parts.append(f"{label}: {detail or attempt_status}")
    return status, sanitize_log_text("; ".join(parts), _MAX_DETAIL_CHARS)


def _attempt_from_run(label: str, run: _RunResult) -> tuple[str, str, str]:
    return label, run.status, run.detail or run.status


def _attempt_from_tail(label: str, tail: _Tail) -> tuple[str, str, str]:
    return label, tail.status, tail.detail or tail.status


def _collect_kernel_linux(since_hours: float, timeout: float) -> _Collected:
    since = _journal_since(since_hours)
    journal = _run_command(
        "journalctl",
        ("-k", "--since", since, "-n", str(_MAX_KERNEL_LINES), "--no-pager", "--output=short-iso"),
        timeout=timeout,
    )
    if journal.status == "ok":
        return _Collected(_sanitized_lines(journal.stdout, _MAX_KERNEL_LINES), EvidenceSource("kernel", "ok", "journalctl -k"))
    dmesg = _run_command("dmesg", (), timeout=timeout)
    if dmesg.status == "ok":
        return _Collected(_sanitized_lines(dmesg.stdout, _MAX_KERNEL_LINES), EvidenceSource("kernel", "ok", "dmesg"))
    tail = _tail_file(("/var/log/kern.log", "/var/log/messages"), max_lines=1500)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_KERNEL_LINES)
        return _Collected(lines, EvidenceSource("kernel", "ok", tail.detail))
    attempts = [
        _attempt_from_run("journalctl -k", journal),
        _attempt_from_run("dmesg", dmesg),
        _attempt_from_tail("/var/log/kern.log", tail),
    ]
    status, detail = _combine_failures(attempts)
    return _Collected((), EvidenceSource("kernel", status, detail))


def _collect_kernel_darwin(since_hours: float, timeout: float) -> _Collected:
    dmesg = _run_command("dmesg", (), timeout=timeout, known_dirs=("/usr/sbin", "/sbin"))
    if dmesg.status == "ok":
        return _Collected(_sanitized_lines(dmesg.stdout, _MAX_KERNEL_LINES), EvidenceSource("kernel", "ok", "dmesg"))
    log_show = _run_command(
        "log",
        (
            "show",
            "--last",
            _log_show_window(since_hours),
            "--predicate",
            'senderImagePath CONTAINS "kernel"',
            "--style",
            "compact",
            "-n",
            str(_MAX_KERNEL_LINES),
        ),
        timeout=timeout + 1.0,
        known_dirs=(),
    )
    if log_show.status == "ok":
        return _Collected(_sanitized_lines(log_show.stdout, _MAX_KERNEL_LINES), EvidenceSource("kernel", "ok", "unified log"))
    status, detail = _combine_failures(
        [_attempt_from_run("dmesg", dmesg), _attempt_from_run("log show", log_show)]
    )
    return _Collected((), EvidenceSource("kernel", status, detail))


def _collect_kernel_bsd(since_hours: float, timeout: float) -> _Collected:
    del since_hours
    dmesg = _run_command("dmesg", (), timeout=timeout)
    if dmesg.status == "ok":
        return _Collected(_sanitized_lines(dmesg.stdout, _MAX_KERNEL_LINES), EvidenceSource("kernel", "ok", "dmesg"))
    tail = _tail_file(("/var/log/messages", "/var/log/kern.log"), max_lines=1500)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_KERNEL_LINES)
        return _Collected(lines, EvidenceSource("kernel", "ok", tail.detail))
    status, detail = _combine_failures(
        [_attempt_from_run("dmesg", dmesg), _attempt_from_tail("/var/log/messages", tail)]
    )
    return _Collected((), EvidenceSource("kernel", status, detail))


def _collect_kernel(since_hours: float, timeout: float) -> _Collected:
    family = facts.os_family()
    if family == "win32":
        return _Collected(
            (),
            EvidenceSource(
                "kernel",
                "unavailable",
                "Windows shows driver and kernel errors in the System event log, not a kernel ring buffer",
            ),
        )
    if family == "linux":
        return _collect_kernel_linux(since_hours, timeout)
    if family == "darwin":
        return _collect_kernel_darwin(since_hours, timeout)
    if facts.is_bsd():
        return _collect_kernel_bsd(since_hours, timeout)
    tail = _tail_file(("/var/log/kern.log", "/var/log/messages"), max_lines=1500)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_KERNEL_LINES)
        return _Collected(lines, EvidenceSource("kernel", "ok", tail.detail))
    return _Collected((), EvidenceSource("kernel", tail.status, tail.detail))


def _log_show_window(hours: float) -> str:
    seconds = max(1, round(hours * 3600))
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h"
    if seconds % 60 == 0:
        return f"{seconds // 60}m"
    return f"{seconds}s"


def _collect_errors_linux(since_hours: float, timeout: float) -> _Collected:
    journal = _run_command(
        "journalctl",
        (
            "-p",
            "err",
            "--since",
            _journal_since(since_hours),
            "-n",
            str(_MAX_ERROR_LINES),
            "--no-pager",
            "--output=short-iso",
        ),
        timeout=timeout,
    )
    if journal.status == "ok":
        return _Collected(
            _sanitized_lines(journal.stdout, _MAX_ERROR_LINES),
            EvidenceSource("system", "ok", "journalctl -p err"),
        )
    tail = _tail_file(("/var/log/syslog", "/var/log/messages"), max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_ERROR_LINES)
        return _Collected(lines, EvidenceSource("system", "ok", tail.detail))
    status, detail = _combine_failures(
        [_attempt_from_run("journalctl -p err", journal), _attempt_from_tail("/var/log/syslog", tail)]
    )
    return _Collected((), EvidenceSource("system", status, detail))


def _collect_errors_darwin(since_hours: float, timeout: float) -> _Collected:
    tail = _tail_file(("/var/log/system.log",), max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_ERROR_LINES)
        if lines:
            return _Collected(lines, EvidenceSource("system", "ok", tail.detail))
    log_show = _run_command(
        "log",
        (
            "show",
            "--last",
            _log_show_window(since_hours),
            "--predicate",
            "messageType == error OR messageType == fault",
            "--style",
            "compact",
            "-n",
            str(_MAX_ERROR_LINES),
        ),
        timeout=timeout + 1.0,
        known_dirs=(),
    )
    if log_show.status == "ok":
        return _Collected(_sanitized_lines(log_show.stdout, _MAX_ERROR_LINES), EvidenceSource("system", "ok", "unified log"))
    if tail.status == "ok":
        return _Collected((), EvidenceSource("system", "ok", tail.detail))
    status, detail = _combine_failures(
        [_attempt_from_tail("/var/log/system.log", tail), _attempt_from_run("log show", log_show)]
    )
    return _Collected((), EvidenceSource("system", status, detail))


def _collect_errors_windows(since_hours: float, timeout: float) -> _Collected:
    window_ms = max(1, round(since_hours * 3_600_000))
    query = f"*[System[(Level=1 or Level=2) and TimeCreated[timediff(@SystemTime) <= {window_ms}]]]"
    run = _run_command(
        "wevtutil",
        ("qe", "System", f"/q:{query}", "/f:text", "/c:50", "/rd:true"),
        timeout=timeout,
        known_dirs=(),
    )
    if run.status == "ok":
        return _Collected(_compact_windows_events(run.stdout), EvidenceSource("system", "ok", "System event log"))
    return _Collected((), EvidenceSource("system", run.status, run.detail or run.status))


def _collect_errors_bsd(since_hours: float, timeout: float) -> _Collected:
    del since_hours, timeout
    tail = _tail_file(("/var/log/messages", "/var/log/syslog"), max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_ERROR_LINES)
        return _Collected(lines, EvidenceSource("system", "ok", tail.detail))
    return _Collected((), EvidenceSource("system", tail.status, tail.detail))


def _collect_system_errors(since_hours: float, timeout: float) -> _Collected:
    family = facts.os_family()
    if family == "linux":
        return _collect_errors_linux(since_hours, timeout)
    if family == "darwin":
        return _collect_errors_darwin(since_hours, timeout)
    if family == "win32":
        return _collect_errors_windows(since_hours, timeout)
    if facts.is_bsd():
        return _collect_errors_bsd(since_hours, timeout)
    tail = _tail_file(("/var/log/syslog", "/var/log/messages"), max_lines=2000)
    if tail.status == "ok":
        return _Collected(
            _filtered_lines(tail.text, _ERROR_LINE_RE, _MAX_ERROR_LINES),
            EvidenceSource("system", "ok", tail.detail),
        )
    return _Collected((), EvidenceSource("system", tail.status, tail.detail))


def _collect_services_linux(timeout: float) -> _Collected:
    run = _run_command("systemctl", ("--failed", "--no-legend", "--no-pager"), timeout=timeout)
    if run.status != "ok":
        return _Collected(
            (),
            EvidenceSource("services", run.status, run.detail or f"systemctl: {run.status}"),
        )
    return _Collected(parse_systemctl_failed(run.stdout), EvidenceSource("services", "ok", "systemctl --failed"))


def _collect_services_darwin(timeout: float) -> _Collected:
    run = _run_command("launchctl", ("list",), timeout=timeout, known_dirs=("/bin", "/usr/bin"))
    if run.status != "ok":
        return _Collected(
            (),
            EvidenceSource("services", run.status, run.detail or f"launchctl: {run.status}"),
        )
    return _Collected(parse_launchctl_failed(run.stdout), EvidenceSource("services", "ok", "launchctl list"))


def _run_powershell(command: str, timeout: float) -> _RunResult:
    args = ("-NoProfile", "-NonInteractive", "-Command", command)
    for executable in ("powershell", "pwsh"):
        run = _run_command(executable, args, timeout=timeout, known_dirs=())
        if run.status != "unavailable" or "not found" not in run.detail:
            return run
    return _RunResult("unavailable", detail="powershell not found")


def _collect_services_windows(timeout: float) -> _Collected:
    command = (
        "Get-CimInstance Win32_Service -Filter \"StartMode='Auto' AND State='Stopped'\" "
        "| ForEach-Object { $_.Name }"
    )
    run = _run_powershell(command, timeout + 2.0)
    if run.status != "ok":
        return _Collected((), EvidenceSource("services", run.status, run.detail or run.status))
    names = []
    for line in run.stdout.splitlines():
        name = sanitize_log_text(line, 100)
        if name and re.fullmatch(r"[A-Za-z0-9_.\\-]+", name):
            names.append(name)
    return _Collected(tuple(names), EvidenceSource("services", "ok", "stopped automatic services"))


def _collect_services(timeout: float) -> _Collected:
    family = facts.os_family()
    if family == "netbsd":
        rows = services.inventory()
        failed = tuple(name for name, row in rows.items()
                       if row["enabled"] and row["status"] in ("down", "no-worker", "stale-pid"))
        unknown = any(row["enabled"] is None or row["status"] == "unknown" for row in rows.values())
        status = "unavailable" if not rows or unknown else "ok"
        return _Collected(failed, EvidenceSource("services", status, "Eva rc.d supervisors and workers only"))
    if family == "linux":
        return _collect_services_linux(timeout)
    if family == "darwin":
        return _collect_services_darwin(timeout)
    if family == "win32":
        return _collect_services_windows(timeout)
    return _Collected(
        (),
        EvidenceSource("services", "unavailable", "failed-service inspection is not supported on this platform"),
    )


def _auth_from_journal(since_hours: float, timeout: float) -> _Collected:
    run = _run_command(
        "journalctl",
        (
            "--since",
            _journal_since(since_hours),
            "-n",
            "2000",
            "--no-pager",
            "--output=short-iso",
        ),
        timeout=timeout,
    )
    if run.status == "ok":
        lines = _filtered_lines(run.stdout, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        return _Collected(lines, EvidenceSource("auth", "ok", "journalctl (auth-filtered)"))
    return _Collected((), EvidenceSource("auth", run.status, run.detail or run.status))


def _collect_auth_linux(since_hours: float, timeout: float) -> _Collected:
    tail = _tail_file(("/var/log/auth.log", "/var/log/secure"), max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        return _Collected(lines, EvidenceSource("auth", "ok", tail.detail))
    journal = _auth_from_journal(since_hours, timeout)
    if journal.source.status == "ok":
        return journal
    fallback = _tail_file(("/var/log/syslog", "/var/log/messages"), max_lines=2000)
    if fallback.status == "ok":
        lines = _filtered_lines(fallback.text, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        return _Collected(lines, EvidenceSource("auth", "ok", fallback.detail))
    attempts = [
        _attempt_from_tail("/var/log/auth.log", tail),
        ("journalctl", journal.source.status, journal.source.detail),
        _attempt_from_tail("/var/log/syslog", fallback),
    ]
    status, detail = _combine_failures(attempts)
    return _Collected((), EvidenceSource("auth", status, detail))


def _collect_auth_darwin(since_hours: float, timeout: float) -> _Collected:
    tail = _tail_file(("/var/log/system.log",), max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        if lines:
            return _Collected(lines, EvidenceSource("auth", "ok", tail.detail))
    log_show = _run_command(
        "log",
        (
            "show",
            "--last",
            _log_show_window(since_hours),
            "--predicate",
            'process == "sshd" OR process == "sudo" OR process == "login"',
            "--style",
            "compact",
            "-n",
            "200",
        ),
        timeout=timeout + 1.0,
        known_dirs=(),
    )
    if log_show.status == "ok":
        lines = _filtered_lines(log_show.stdout, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        return _Collected(lines, EvidenceSource("auth", "ok", "unified log"))
    if tail.status == "ok":
        return _Collected((), EvidenceSource("auth", "ok", tail.detail))
    status, detail = _combine_failures(
        [_attempt_from_tail("/var/log/system.log", tail), _attempt_from_run("log show", log_show)]
    )
    return _Collected((), EvidenceSource("auth", status, detail))


def _collect_auth_windows(since_hours: float, timeout: float) -> _Collected:
    window_ms = max(1, round(since_hours * 3_600_000))
    query = f"*[System[(EventID=4625) and TimeCreated[timediff(@SystemTime) <= {window_ms}]]]"
    run = _run_command(
        "wevtutil",
        ("qe", "Security", f"/q:{query}", "/f:text", "/c:200", "/rd:true"),
        timeout=timeout,
        known_dirs=(),
    )
    if run.status == "ok":
        return _Collected(
            _compact_windows_events(run.stdout, max_events=200),
            EvidenceSource("auth", "ok", "Security event log (failed logons)"),
        )
    return _Collected((), EvidenceSource("auth", run.status, run.detail or run.status))


def _collect_auth_bsd(since_hours: float, timeout: float) -> _Collected:
    del since_hours, timeout
    paths = ("/var/log/authlog",) if facts.os_family() == "netbsd" else ("/var/log/auth.log", "/var/log/messages")
    tail = _tail_file(paths, max_lines=2000)
    if tail.status == "ok":
        lines = _filtered_lines(tail.text, _AUTH_LINE_RE, _MAX_AUTH_LINES)
        return _Collected(lines, EvidenceSource("auth", "ok", tail.detail))
    return _Collected((), EvidenceSource("auth", tail.status, tail.detail))


def _collect_auth(since_hours: float, timeout: float) -> _Collected:
    family = facts.os_family()
    if family == "linux":
        return _collect_auth_linux(since_hours, timeout)
    if family == "darwin":
        return _collect_auth_darwin(since_hours, timeout)
    if family == "win32":
        return _collect_auth_windows(since_hours, timeout)
    if facts.is_bsd():
        return _collect_auth_bsd(since_hours, timeout)
    paths = ("/var/log/authlog",) if facts.os_family() == "netbsd" else ("/var/log/auth.log", "/var/log/messages")
    tail = _tail_file(paths, max_lines=2000)
    if tail.status == "ok":
        return _Collected(
            _filtered_lines(tail.text, _AUTH_LINE_RE, _MAX_AUTH_LINES),
            EvidenceSource("auth", "ok", tail.detail),
        )
    return _Collected((), EvidenceSource("auth", tail.status, tail.detail))


def _firewall_result(state: str, tool: str, detail: str, source: EvidenceSource) -> tuple[FirewallStatus, EvidenceSource]:
    return FirewallStatus(state, tool, detail), source


def _firewall_ufw(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    run = _run_command("ufw", ("status",), timeout=timeout)
    if run.status != "ok":
        return FirewallStatus(tool="ufw", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or f"ufw: {run.status}"
        )
    state, detail = parse_ufw_status(run.stdout)
    if state == "unknown":
        return FirewallStatus(tool="ufw", detail="ufw status output was not recognized"), EvidenceSource(
            "firewall", "error", "ufw status output was not recognized"
        )
    return _firewall_result(state, "ufw", detail, EvidenceSource("firewall", "ok", detail))


def _firewall_cmd(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    run = _run_command("firewall-cmd", ("--state",), timeout=timeout)
    combined = f"{run.stdout}\n{run.detail}"
    state, detail = parse_firewall_cmd_state(combined)
    if state in ("active", "inactive"):
        return _firewall_result(state, "firewalld", detail, EvidenceSource("firewall", "ok", detail))
    if run.status == "ok":
        message = "firewall-cmd state output was not recognized"
        return FirewallStatus(tool="firewalld", detail=message), EvidenceSource("firewall", "error", message)
    detail_out = run.detail or f"firewall-cmd: {run.status}"
    return FirewallStatus(tool="firewalld", detail=detail_out), EvidenceSource("firewall", run.status, detail_out)


def _firewall_nft(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    run = _run_command("nft", ("list", "ruleset"), timeout=timeout)
    if run.status != "ok":
        return FirewallStatus(tool="nftables", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or f"nft: {run.status}"
        )
    state, detail = parse_nft_ruleset(run.stdout)
    return _firewall_result(state, "nftables", detail, EvidenceSource("firewall", "ok", detail))


def _firewall_iptables(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    run = _run_command("iptables", ("-S",), timeout=timeout)
    if run.status != "ok":
        return FirewallStatus(tool="iptables", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or f"iptables: {run.status}"
        )
    state, detail = parse_iptables_policy(run.stdout)
    if state == "unknown":
        return FirewallStatus(tool="iptables", detail=detail), EvidenceSource(
            "firewall", "ok", detail or "iptables state is inconclusive"
        )
    return _firewall_result(state, "iptables", detail, EvidenceSource("firewall", "ok", detail))


def _collect_firewall_linux(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    candidates = (
        ("ufw", _firewall_ufw),
        ("firewall-cmd", _firewall_cmd),
        ("nft", _firewall_nft),
        ("iptables", _firewall_iptables),
    )
    unknowns: list[tuple[FirewallStatus, EvidenceSource]] = []
    for executable, collector in candidates:
        if not locate_command(executable, known_dirs=_KNOWN_BIN_DIRS).command:
            continue
        status, source = collector(timeout)
        if status.state in ("active", "inactive"):
            return status, source
        unknowns.append((status, source))
    if unknowns:
        first_status, first_source = unknowns[0]
        detail = first_source.detail or first_status.detail or first_source.status
        return FirewallStatus("unknown", first_status.tool, detail), EvidenceSource(
            "firewall", first_source.status, detail
        )
    detail = "no supported firewall tool found (ufw, firewalld, nftables, iptables)"
    return FirewallStatus(detail=detail), EvidenceSource("firewall", "unavailable", detail)


def _collect_firewall_darwin(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    run = _run_command(
        "/usr/libexec/ApplicationFirewall/socketfilterfw",
        ("--getglobalstate",),
        timeout=timeout,
        known_dirs=(),
    )
    if run.status != "ok":
        return FirewallStatus(tool="socketfilterfw", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or f"socketfilterfw: {run.status}"
        )
    state, detail = parse_socketfilterfw_state(run.stdout)
    if state == "unknown":
        return FirewallStatus(tool="socketfilterfw", detail="firewall state output was not recognized"), EvidenceSource(
            "firewall", "error", "firewall state output was not recognized"
        )
    return _firewall_result(state, "socketfilterfw", detail, EvidenceSource("firewall", "ok", detail))


def _collect_firewall_windows(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    command = "Get-NetFirewallProfile | ForEach-Object { $_.Name + '=' + $_.Enabled }"
    run = _run_powershell(command, timeout + 2.0)
    if run.status != "ok":
        return FirewallStatus(tool="windows-firewall", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or run.status
        )
    state, detail = parse_powershell_firewall(run.stdout)
    if state == "unknown":
        return FirewallStatus(tool="windows-firewall", detail="firewall profile output was not recognized"), EvidenceSource(
            "firewall", "error", "firewall profile output was not recognized"
        )
    return _firewall_result(state, "windows-firewall", detail, EvidenceSource("firewall", "ok", detail))


def _collect_firewall_bsd(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    if facts.os_family() == "netbsd":
        result = _run_command("npfctl", ("show",), timeout=timeout, known_dirs=("/sbin",))
        state = sensors.filtering(result.stdout) if result.status == "ok" else "unknown"
        status = result.status if result.status != "ok" or state != "unknown" else "error"
        detail = f"NPF filtering {state}"
        return _firewall_result(state, "npf", detail, EvidenceSource("firewall", status, detail))
    run = _run_command("pfctl", ("-s", "info"), timeout=timeout, known_dirs=("/sbin", "/usr/sbin"))
    if run.status != "ok":
        return FirewallStatus(tool="pf", detail=run.detail), EvidenceSource(
            "firewall", run.status, run.detail or f"pfctl: {run.status}"
        )
    state, detail = parse_pfctl_info(run.stdout)
    if state == "unknown":
        return FirewallStatus(tool="pf", detail="pf status output was not recognized"), EvidenceSource(
            "firewall", "error", "pf status output was not recognized"
        )
    return _firewall_result(state, "pf", detail, EvidenceSource("firewall", "ok", detail))


def _collect_firewall(timeout: float) -> tuple[FirewallStatus, EvidenceSource]:
    family = facts.os_family()
    if family == "linux":
        return _collect_firewall_linux(timeout)
    if family == "darwin":
        return _collect_firewall_darwin(timeout)
    if family == "win32":
        return _collect_firewall_windows(timeout)
    if facts.is_bsd():
        return _collect_firewall_bsd(timeout)
    detail = f"firewall inspection is not supported on {family}"
    return FirewallStatus(detail=detail), EvidenceSource("firewall", "unavailable", detail)


def _reboot_marker() -> tuple[bool, str]:
    for raw in ("/run/reboot-required", "/var/run/reboot-required"):
        status, text = _read_small_file(raw)
        if status == "ok":
            packages = sanitize_log_text(text, 120)
            detail = f"reboot marker {raw}" + (f" (packages: {packages})" if packages else "")
            return True, detail
        if status == "permission_denied":
            return True, f"reboot marker {raw} exists but is unreadable"
    return False, ""


def _update_notifier_marker() -> tuple[int | None, int | None, str]:
    path = "/var/lib/update-notifier/updates-available"
    status, text = _read_small_file(path)
    if status == "ok":
        packages, security = parse_updates_available(text)
        return packages, security, f"update-notifier marker {path}"
    if status == "permission_denied":
        return None, None, f"{path}: permission denied"
    if status == "error":
        return None, None, f"{path}: {text or 'read error'}"
    return None, None, "no update-notifier marker"


def _collect_updates() -> tuple[UpdateState, EvidenceSource]:
    family = facts.os_family()
    if family != "linux":
        detail = f"OS package update markers are not inspected on {family}"
        return UpdateState(detail=detail), EvidenceSource("updates", "unavailable", detail)
    reboot, reboot_detail = _reboot_marker()
    packages, security, marker_detail = _update_notifier_marker()
    if marker_detail.endswith("permission denied"):
        state = UpdateState(reboot, reboot_detail, packages, security, marker_detail)
        return state, EvidenceSource("updates", "permission_denied", marker_detail)
    if marker_detail.startswith("/var/lib/update-notifier/updates-available:"):
        state = UpdateState(reboot, reboot_detail, packages, security, marker_detail)
        return state, EvidenceSource("updates", "error", marker_detail)
    pieces = [piece for piece in (reboot_detail, marker_detail) if piece]
    state = UpdateState(reboot, reboot_detail, packages, security, "; ".join(pieces))
    return state, EvidenceSource("updates", "ok", "; ".join(pieces))


def collect_host_evidence(
    *,
    since_hours: float = 24.0,
    timeout: float = _COMMAND_TIMEOUT_SECONDS,
) -> HostEvidence:
    """Collect bounded host logs, service state, firewall state and update markers."""
    hours = max(1 / 3600, min(float(since_hours), 24 * 90))
    kernel = _collect_kernel(hours, timeout)
    errors = _collect_system_errors(hours, timeout)
    services = _collect_services(timeout)
    auth = _collect_auth(hours, timeout)
    firewall, firewall_source = _collect_firewall(timeout)
    updates, updates_source = _collect_updates()
    sources = (
        kernel.source,
        errors.source,
        services.source,
        auth.source,
        firewall_source,
        updates_source,
    )
    return HostEvidence(
        sources=sources,
        kernel_lines=kernel.lines,
        system_error_lines=errors.lines,
        auth_lines=auth.lines,
        failed_services=services.lines,
        firewall=firewall,
        updates=updates,
    )
