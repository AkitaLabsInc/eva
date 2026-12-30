"""One local review per UTC day. Only measured aggregates can propose a follow-up."""
from __future__ import annotations

import json
import os
import re
import stat
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from statistics import median

from hermes_cli.body import store
from utils.files import atomic_write_text

# Minimum meaningful growth across comparable days. These are proposals, never shell input.
_POLICY = {
    "memory": (8, "percentage points", "Compare the largest resident processes in eva host history --json."),
    "load": (.25, "per CPU", "Compare CPU leaders and service timings in eva host history --json."),
    "root": (3, "percentage points", "Inspect root filesystem usage with eva host before removing files."),
    "srv": (3, "percentage points", "Preview recoverable space with eva host maintain --task clean."),
    "webapp": (150, "ms", "Check the web app listener and gateway with eva host check."),
    "dashboard": (150, "ms", "Check the dashboard listener with eva host check."),
}
_LOG = re.compile(r"^(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d)(?:[.,]\d+)?\s+\[?(WARNING|ERROR|CRITICAL)\b")
_JOURNAL = re.compile(r"^- (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\+00:00  (Alert |Cleared |Recovery |Sampling gap |Live alert )")
_EVENTS = {"Alert ": "alerts", "Live alert ": "live_alerts", "Cleared ": "cleared",
           "Recovery ": "repair_events", "Sampling gap ": "gaps"}


def _tail(path: Path, limit: int) -> tuple[bytes, bool] | None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                return None
            truncated = info.st_size > limit
            if truncated:
                stream.seek(info.st_size - limit)
            data = stream.read(limit)
    except OSError:
        return None
    return (data.partition(b"\n")[2] if truncated else data), truncated


def _counts(path: Path, now: int, *, journal: bool = False) -> dict | None:
    source = _tail(path, 1 << 20)
    if source is None:
        return None
    raw, partial = source
    counts = dict.fromkeys(_EVENTS.values() if journal else ("warnings", "errors"), 0)
    pattern = _JOURNAL if journal else _LOG
    for line in raw.splitlines():
        if not (match := pattern.match(line[:110].decode(errors="replace"))):
            continue
        try:
            at = datetime.fromisoformat(match[1]).replace(tzinfo=UTC).timestamp()
        except ValueError:
            continue
        if now - 86400 < at <= now:
            key = _EVENTS[match[2]] if journal else ("warnings" if match[2] == "WARNING" else "errors")
            counts[key] += 1
    return {**counts, "truncated": partial}


def _values(row: dict) -> dict:
    disks = row.get("disks")
    values = {"load": row.get("load_per_cpu"), "memory": row.get("memory_pct")}
    if isinstance(disks, dict):
        values.update(root=disks.get("/"), srv=disks.get("/srv"))
    probes, timing = row.get("probes"), row.get("probe_ms")
    if isinstance(probes, dict) and isinstance(timing, dict):
        for name in ("webapp", "dashboard"):
            if probes.get(name) is True:
                values[name] = timing.get(name)
    return values


def _day(folder: Path, start: int, boot: int) -> dict:
    day = store.timestamp(start)[:10]
    source = _tail(folder / f"samples-{day}.jsonl", 8 << 20)
    result = {"date": day, "samples": 0, "medians": {}, "truncated": False, "invalid": 0}
    if source is None:
        return result
    raw, result["truncated"] = source
    slots = {}
    for line in raw.splitlines():
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            result["invalid"] += 1
            continue
        if not isinstance(row, dict) or type(at := row.get("at")) is not int or not start <= at < start + 86400:
            result["invalid"] += 1
            continue
        if row.get("boot") == boot:
            slots[(at - start) // 120] = _values(row)
    result["samples"] = len(slots)
    result["medians"] = _medians(slots)
    return result


def _medians(slots: dict) -> dict:
    # Count each two-minute interval once, and give each well observed hour equal weight.
    result = {}
    for key in _POLICY:
        hours = defaultdict(list)
        ceiling = 1_000_000 if key in ("load", "webapp", "dashboard") else 100
        for slot, values in slots.items():
            value = values.get(key)
            if type(value) in (int, float) and 0 <= value <= ceiling:
                hours[slot // 30].append(value)
        measured = [median(samples) for samples in hours.values() if len(samples) >= 15]
        if len(measured) >= 12:
            result[key] = round(median(measured), 3)
    return result


def _decisions(days: list[dict], prior: dict) -> dict:
    result = {}
    for key, (minimum, unit, proposal) in _POLICY.items():
        values = []
        for day in days:
            if key not in day["medians"]:
                values = []
            else:
                values.append(day["medians"][key])
        if len(values) < 3:
            continue
        # A single step, even a large one, is not sustained drift.
        for index in range(len(values) - 2):
            recent = values[index:]
            growth = recent[-1] - recent[0]
            steps = [b - a for a, b in pairwise(recent)]
            if growth >= minimum and min(steps) >= 0 and sum(step >= minimum / 8 for step in steps) >= 2:
                result[key] = {"days": len(recent), "change": round(growth, 3), "unit": unit,
                               "from": recent[0], "to": recent[-1], "proposal": proposal,
                               "status": "continuing" if key in prior else "new"}
                break
    return result


def _sweep(point: dict) -> tuple[int, list[str]]:
    attention = set()
    workers = 0
    for name, row in point["services"].items():
        if row.get("enabled") is False:
            continue
        workers += 1
        if row.get("enabled") is not True or row.get("status") != "running":
            attention.add("gateway" if name.startswith("eva_gateway_") else name)
        if name == "pulse" and point.get("pulse") is None:
            attention.add("pulse")
    probes = point.get("probes", {})
    for key in ("dashboard", "webapp"):
        if key in probes and probes[key] is not True:
            attention.add(key)
    if point.get("webapp_required") and "webapp" not in probes:
        attention.add("webapp")
    return workers, sorted(attention)


def _build(folder: Path, state: dict, point: dict) -> dict:
    now = point["at"]
    today = datetime.fromtimestamp(now, UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    days = [_day(folder, int((today - timedelta(days=n)).timestamp()), point["boot"]) for n in range(7, 0, -1)]
    previous = state.get("review", {})
    prior = previous.get("decisions", {}) if previous.get("boot") == point["boot"] else {}
    workers, attention = _sweep(point)
    return {"at": now, "boot": point["boot"], "days": days, "workers": workers, "attention": attention,
            "alerts": len(state.get("active", {})), "pending_repairs": len(state.get("pending_repairs", {})),
            "decisions": _decisions(days, prior), "journal": _counts(folder / "journal.md", now, journal=True),
            "logs": {name: _counts(folder.parent / "logs" / name, now) for name in ("gateway.log", "errors.log")}}


def _decision_text(key: str, decision: dict) -> str:
    return (f"{decision['status'].capitalize()} {key} drift over {decision['days']} days. "
            f"Up {decision['change']:g} {decision['unit']}. {decision['proposal']}")


def render(report: dict) -> list[str]:
    if not report:
        return ["No daily review yet. The next scheduled EvaOS sample will write one."]
    covered = sum(bool(day["medians"]) for day in report["days"])
    attention = ", ".join(report["attention"]) or "none flagged"
    lines = [f"EvaOS daily review · {store.timestamp(report['at'])}",
             f"Checked {report['workers']} services. Needs attention · {attention}.",
             f"{report['alerts']} open alerts and {report['pending_repairs']} pending verifications.",
             f"{covered} of 7 completed UTC days have usable readings on this boot."]
    journal = report["journal"]
    if journal is None:
        lines.append("Body journal unavailable.")
    else:
        lines.append(f"Journal over 24h · {journal['alerts']} alerts, {journal['live_alerts']} live alerts, "
                     f"{journal['repair_events']} repair events and {journal['gaps']} gaps."
                     + (" Partial log." if journal["truncated"] else ""))
    for name, log in report["logs"].items():
        detail = "unavailable" if log is None else f"{log['errors']} errors and {log['warnings']} warnings"
        lines.append(f"{name} over 24h · {detail}." + (" Partial log." if log and log["truncated"] else ""))
    if report["decisions"]:
        lines.extend(_decision_text(key, item) for key, item in report["decisions"].items())
    else:
        lines.append("No trend proposal. At least three comparable consecutive days are required.")
    lines.append("Use eva host check and eva host history for current evidence.")
    return lines


def update(folder: Path, state: dict, point: dict) -> tuple[list[str], list[str]]:
    now = point["at"]
    previous = state.get("review", {}).get("at")
    if previous is not None and previous // 86400 >= now // 86400:
        return [], []
    report = _build(folder, state, point)
    lines = render(report)
    atomic_write_text(folder / "review.md", "# " + "\n\n".join(lines) + "\n", mode=0o600)
    state["review"] = report
    notices = [_decision_text(key, item) for key, item in report["decisions"].items() if item["status"] == "new"]
    return [f"Daily review. {lines[1]} {lines[3]} See eva host review.", *notices], notices
