"""Offline NetBSD crash summaries. Keep matching dump pairs intact and never publish their contents."""
from __future__ import annotations

import gzip
import re
import shutil
import stat
import tempfile
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

from hermes_platform.host.netbsd.sensors import command

ARCHIVE = Path("/srv/crash")
_RESERVE = 1024**3
_GDB_FRAME = re.compile(r"^#\d+\s+(?:0x[\da-fA-F]+\s+in\s+)?([a-zA-Z_][\w.]{0,79})\s*\(")
_DDB_FRAME = re.compile(r"\(\) at netbsd:([a-zA-Z_][\w.]{0,79})\+")


@dataclass(frozen=True)
class Pair:
    core: Path
    kernel: Path
    stamp: str
    saved: int


def frames(text: str) -> list[str]:
    stack = []
    for line in text.splitlines():
        if match := _GDB_FRAME.match(line) or _DDB_FRAME.search(line):
            stack.append(match[1])
    return stack[:24]


def past_panics(directory: Path) -> list[str]:
    """Bounded reconstruction from local syslog, even when an old dump has gone missing."""
    found = []
    for file in (directory / "messages", *(directory / f"messages.{n}.gz" for n in range(4))):
        try:
            opener = gzip.open if file.suffix == ".gz" else open
            with opener(file, "rb") as stream:
                text = stream.read(2**20).decode(errors="replace")
        except (OSError, EOFError, zlib.error):
            continue
        for panic in re.finditer(r"(?m)^([A-Z][a-z]{2} [ \d]\d \d\d:\d\d:\d\d) [^\n]*savecore: reboot after panic", text):
            trace = text[max(0, panic.start() - 65536):panic.start()]
            trace = trace.rsplit("savecore: no core dump", 1)[-1]
            stack = frames(trace.rsplit("Begin traceback", 1)[-1]) if "Begin traceback" in trace else []
            found.append(f"Historical panic reported by savecore at {panic[1]} (syslog time). "
                         f"Log frames: {' → '.join(stack) or 'unavailable'}. Cause unconfirmed.")
    return found[:4]


def _safe(path: Path) -> bool:
    info = path.lstat()
    return stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022


def pairs(directory: Path) -> tuple[list[Pair], list[str]]:
    ready, incomplete = [], []
    for path in directory.glob("netbsd.*.core*"):
        match = re.fullmatch(r"(netbsd\.\d{1,10})\.core(\.gz)?", path.name)
        if not match:
            continue
        kernel = directory / (match[1] + (match[2] or ""))
        if not kernel.exists() or not _safe(path) or not _safe(kernel):
            incomplete.append(path.name)
            continue
        core_stat, kernel_stat = path.stat(), kernel.stat()
        stamp = f"{path.name}:{core_stat.st_mtime_ns}:{kernel_stat.st_mtime_ns}"
        ready.append(Pair(path, kernel, stamp, int(core_stat.st_mtime)))
    return sorted(ready, key=lambda item: item.saved, reverse=True), sorted(incomplete)


def _unpack(source: Path, output: Path) -> Path:
    if source.suffix != ".gz":
        return source
    started = time.monotonic()
    with gzip.open(source, "rb") as stream, output.open("xb") as dest:
        while chunk := stream.read(2**20):
            if time.monotonic() - started > 180 or shutil.disk_usage(output.parent).free < _RESERVE + len(chunk):
                raise OSError("insufficient space or time")
            dest.write(chunk)
    return output


def analyse(pair: Pair) -> dict:
    """Only consume files discovered by pairs() under a private, root-controlled directory."""
    try:
        with tempfile.TemporaryDirectory(prefix=".eva-", dir=pair.core.parent) as scratch:
            kernel = _unpack(pair.kernel, Path(scratch) / "kernel")
            core = _unpack(pair.core, Path(scratch) / "core")
            # An empty environment disables debuginfod servers. Do not source init files, print
            # arguments or auto-load scripts from the kernel. Discard all but bounded frame names.
            result = command("/usr/bin/gdb", "-q", "-nx", "-batch", "-iex", "set auto-load off",
                             "-iex", "set debuginfod enabled off", "-ex", "set print frame-arguments none",
                             "-ex", f"target kvm {core}", "-ex", "bt 24", str(kernel), timeout=60)
            stack = frames(result or "")
            if stack:
                return {"method": "gdb/kvm", "frames": stack}
            stack = frames(command("/sbin/dmesg", "-M", str(core), "-N", str(kernel), timeout=20) or "")
            return {"method": "saved dmesg" if stack else "no frames available", "frames": stack}
    except (OSError, EOFError, zlib.error):
        return {"method": "deferred (space, time or damaged archive)", "frames": []}


def _private_archive(directory: Path) -> bool:
    info = directory.lstat()
    return stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o077


def examine(state: dict, *, retry: bool = False, directory: Path = ARCHIVE) -> list[str]:
    try:
        if not _private_archive(directory):
            return ["Crash archive is not private and root-owned. Inspection skipped."]
        ready, incomplete = pairs(directory)
    except OSError:
        return ["Crash archive unavailable."]
    events = []
    if state.get("incomplete", []) != incomplete:
        events.append("Incomplete or unsafe dump pair: " + ", ".join(incomplete[:4]) if incomplete else "Dump pairs complete.")
    state["incomplete"] = incomplete
    receipts = state.setdefault("autopsies", {})
    for pair in ready:
        if pair.stamp in receipts and (not retry or receipts[pair.stamp]["frames"]):
            continue
        report = analyse(pair)
        receipts[pair.stamp] = report
        events.append(f"Saved crash {pair.core.name} and {pair.kernel.name}. {report['method']}. "
                      f"Frames: {' → '.join(report['frames']) or 'unavailable'}. Cause unconfirmed.")
        break  # bound each scheduled run to a single dump
    return events
