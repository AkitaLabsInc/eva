"""Count new events across ticks. Only fixed labels, numeric deltas and cursors leave the reader."""
from __future__ import annotations

import gzip
import os
import hashlib
import re
import struct
import zlib
from collections import Counter
from pathlib import Path

from hermes_platform.host.netbsd.sensors import command

_AUTH = re.compile(r"failed (?:password|publickey|login)|authentication (?:failure|error)|login failed|invalid user", re.IGNORECASE)
_KERNEL = re.compile(r"\b(?:panic:|fatal (?:page fault|trap)|I/O error|device timeout|read-only file system|"
                     r"out of memory|uncorrectable|watchdog timeout|filesystem full|disk error)", re.IGNORECASE)
_LIMIT = 262144


def _tail(path: Path) -> str | None:
    try:
        with path.open("rb") as f:
            f.seek(max(0, f.seek(0, 2) - _LIMIT))
            return f.read(_LIMIT).decode(errors="replace")
    except OSError:
        return None


def _failures(raw: bytes) -> int:
    return sum(bool(_AUTH.search(line)) for line in raw.decode(errors="replace").splitlines())


def _rotated(path: Path, position: int) -> tuple[int, bool]:
    # newsyslog compresses authlog.0. Never decompress an unbounded predecessor.
    try:
        with gzip.open(str(path) + ".0.gz", "rb") as f:
            previous = f.read(4 * _LIMIT + 1)
        if position <= len(previous) <= 4 * _LIMIT:
            return _failures(previous[position:]), False
    except (OSError, EOFError, zlib.error):
        pass
    return 0, True


def auth_window(path: Path, cursor: dict) -> tuple[int | None, bool]:
    try:
        with path.open("rb") as f:
            inode, size = os.fstat(f.fileno()).st_ino, f.seek(0, 2)
            old = cursor.get("auth")
            offset = old[1] if old and old[0] == inode and old[1] <= size else 0
            extra, gap = _rotated(path, old[1]) if old and old[0] != inode else (0, False)
            start = max(offset, size - _LIMIT)
            f.seek(start)
            raw = f.read(size - start)
            cursor["auth"] = [inode, f.tell()]
    except OSError:
        return None, False
    return (_failures(raw) + extra if old else 0), gap or (bool(old) and start > offset)


def kernel_window(output: str | None, cursor: dict) -> int | None:
    if output is None:
        return None
    keys = [hashlib.blake2s(line.encode(), digest_size=12).hexdigest()
            for line in output.splitlines() if _KERNEL.search(line)][-256:]
    old = cursor.get("kernel")
    cursor["kernel"] = keys
    return sum((Counter(keys) - Counter(old)).values()) if old is not None else 0


def _pcap(cursor: dict, path: Path = Path("/var/log/npflog0.pcap")) -> dict | None:
    # npfd also logs passed traffic. Count classic pcap records without decoding
    # or persisting packet contents. Only NPF itself supplies the block count.
    try:
        with path.open("rb") as handle:
            info = os.fstat(handle.fileno())
            old = cursor.get("pcap")
            rotated = bool(old and (old[0] != info.st_ino or info.st_size < old[1]))
            offset = old[2] if old and not rotated else 24
            stats = capture_records(handle, offset, info.st_size)
            if not stats:
                return None
            cursor["pcap"] = [info.st_ino, info.st_size, stats.pop("offset")]
            return {"bytes": info.st_size, "rotated": rotated, "modified": int(info.st_mtime),
                    "new_bytes": info.st_size - old[1] if old and not rotated else None, **stats}
    except OSError:
        return None


def capture_records(handle, offset: int, size: int) -> dict | None:
    header = handle.read(24)
    if len(header) < 24:
        return None
    endian = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">"}.get(header[:4])
    if not endian:
        return None
    snap = struct.unpack_from(endian + "I", header, 16)[0]
    count, total = 0, 0
    while count < 16384 and offset + 16 <= size:
        handle.seek(offset)
        record = handle.read(16)
        if len(record) != 16:
            break
        captured, length = struct.unpack_from(endian + "II", record, 8)
        if captured > min(snap, length):
            return None
        if offset + 16 + captured > size:
            break
        count += 1
        total += length
        offset += 16 + captured
    return {"offset": offset, "records_counted": count, "wire_bytes_counted": total,
            "unprocessed_bytes": max(0, size - offset)}


def signals(cursor: dict) -> dict:
    auth, gap = auth_window(Path("/var/log/authlog"), cursor)
    return {"auth_failures": auth, "auth_gap": gap, "npflog": _pcap(cursor),
            "kernel_errors": kernel_window(command("/sbin/dmesg"), cursor)}


def boot_check() -> dict:
    rc = _tail(Path("/var/run/rc.log")) or ""
    devices = {}
    for device, message in re.findall(r"(?im)^/dev/([\w.-]+): (.*)$", rc):
        text = message.lower()
        for key, state in (("not checking", "check skipped"), ("unexpected", "unexpected inconsistency"),
                           ("clean", "clean reported"), ("modified", "modified"), ("failed", "failed")):
            if key in text:
                devices[device] = state
                break
    last = command("/usr/bin/last", "-3", "reboot", "shutdown") or ""
    events = re.findall(r"(?m)^(reboot|shutdown)\s", last)
    cause = boot_reason(rc, events)
    return {"reason": cause, "fsck": devices, "savecore": "no dump" if "no core dump" in rc else "check archive",
            "dump_on_panic": (command("/sbin/sysctl", "-n", "kern.dump_on_panic") or "").strip() or None,
            "sparse_dump": (command("/sbin/sysctl", "-n", "machdep.sparse_dump") or "").strip() or None}


def boot_reason(rc: str, events: list[str]) -> str:
    if re.search(r"(?im)^.*savecore(?:\[\d+\])?: (?:reboot after panic|writing (?:compressed )?core)", rc):
        return "panic or kernel dump"
    if events[:2] == ["reboot", "shutdown"]:
        return "clean shutdown recorded"
    if events[:2] == ["reboot", "reboot"]:
        return "no shutdown record"
    return "unknown"
