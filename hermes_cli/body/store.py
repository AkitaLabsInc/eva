"""Private, profile-local journal and bounded sample history."""
from __future__ import annotations

import json
import os
import time
from collections import deque
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hermes_constants import mkdir_under_hermes_home
from utils.files import atomic_json_write


def timestamp(at: int) -> str:
    return datetime.fromtimestamp(at, UTC).isoformat(timespec="seconds")


@contextmanager
def exclusive(folder: Path, *, maintenance: bool = False):
    with writer_lock(folder, ".maintenance.lock" if maintenance else ".lock"):
        yield


@contextmanager
def writer_lock(folder: Path, name: str):
    import fcntl

    mkdir_under_hermes_home(folder)
    if folder.is_symlink() or (hasattr(os, "geteuid") and folder.stat().st_uid != os.geteuid()):
        raise PermissionError("Body directory must be owned by the service account")
    folder.chmod(0o700)
    # A slow backup or upgrade must never block sampling. Journal writes are
    # independent append operations and only the sampler lock protects state.
    lock = folder / name
    fd = os.open(lock, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "ab") as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def load(folder: Path) -> dict:
    try:
        raw = (folder / "state.json").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Invalid body state")
    return data


def save(folder: Path, state: dict) -> None:
    atomic_json_write(folder / "state.json", state, mode=0o600, fsync_dir=True, indent=None, allow_nan=False)


def _append(file: Path, text: str) -> None:
    flags = os.O_APPEND | os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW
    fd = os.open(file, flags, 0o600)
    with os.fdopen(fd, "ab") as handle:
        handle.write(text.encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())


def journal(folder: Path, at: int, events: list[str]) -> None:
    if events:
        path = folder / "journal.md"
        header = "" if path.exists() else "# Eva body journal (UTC)\n\n"
        _append(path, header + "".join(f"- {timestamp(at)}  {' '.join(line.split())}\n" for line in events))


def sample(folder: Path, point: dict) -> None:
    day = datetime.fromtimestamp(point["at"], UTC).date()
    path = folder / f"samples-{day}.jsonl"
    _append(path, json.dumps(point, separators=(",", ":"), allow_nan=False) + "\n")
    oldest = str(day - timedelta(days=6))
    for file in folder.glob("samples-????-??-??.jsonl"):
        if file.name[8:18] < oldest:
            file.unlink(missing_ok=True)


def _tail(file: Path, limit: int) -> list[str]:
    try:
        with file.open("rb") as handle:
            start = max(0, handle.seek(0, 2) - 2**20)
            handle.seek(start)
            if start:
                handle.readline()
            return [line.decode(errors="replace").rstrip() for line in deque(handle, maxlen=limit)]
    except FileNotFoundError:
        return []


def sample_freshness(state: dict, *, boot: int | None = None) -> dict:
    """The two-minute monitor can rewrite state during shutdown or autopsy without sampling."""
    last = state.get("last")
    if not isinstance(last, dict) or type(at := last.get("at")) is not int or at <= 0:
        return {"sample_status": "unavailable", "sample_age_seconds": None}
    age = int(time.time()) - at
    if age < 0:
        return {"sample_status": "clock_skew", "sample_age_seconds": None}
    stale = age > 120 or (boot is not None and last.get("boot") != boot)
    return {"sample_status": "stale" if stale else "fresh", "sample_age_seconds": age}


def history(folder: Path, limit: int) -> dict:
    samples = []
    for file in sorted(folder.glob("samples-????-??-??.jsonl"), reverse=True):
        lines = _tail(file, limit - len(samples))
        # A power failure can leave the final append incomplete. Preserve earlier points.
        for line in reversed(lines):
            try:
                samples.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        if len(samples) >= limit:
            break
    state = load(folder)
    return {**sample_freshness(state), "journal": _tail(folder / "journal.md", limit), "samples": samples[::-1],
            "review": state.get("review"),
            "pending_repairs": sorted(state.get("pending_repairs", {})),
            "active": state.get("active", {}), "trends": state.get("trends", {}),
            "learning": state.get("learning", {}), "autopsies": state.get("autopsies", {}), "latest_delivery": state.get("delivery")}
