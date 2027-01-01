"""The always-on self-check: one standing note per run, so a new session starts informed.

``eva host selfcheck`` gathers what the monitor noticed — the body journal, the daily review,
the service inventory, the log counters and the readiness probes — and writes
``body/selfcheck.md``: the note a later session reads first to learn what happened while
nobody was talking to Eva. It does not act; it only reads and writes the note (plus the
JSON form for scripts).
"""

from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from hermes_cli import rcd
from hermes_cli.body import readiness, review, store
from hermes_constants import get_hermes_home
from hermes_platform.host.netbsd import appliance
from utils.files import atomic_write_text

WINDOW = 86400
NOTE = "selfcheck.md"
_LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\+00:00\s+(.*)$")
_RECENT = 8


def _journal_lines(folder: Path, now: int) -> tuple[int, list[str]]:
    """(event count in the window, the last few event lines) — (-1, []) without a journal."""
    try:
        raw = (folder / "journal.md").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return -1, []
    count, recent = 0, []
    for line in raw:
        match = _LINE.match(line)
        if not match:
            continue
        try:
            at = int(datetime.fromisoformat(match[1]).replace(tzinfo=UTC).timestamp())
        except ValueError:
            continue
        if now - WINDOW < at <= now:
            count += 1
            recent.append(f"{match[1][11:16]} {match[2]}")
    return count, recent[-_RECENT:]


def gather(folder: Path, now: int | None = None) -> dict:
    """Everything the note is made of (also the ``--json`` output)."""
    from hermes_cli.body import runner

    now = int(time.time()) if now is None else now
    state = store.load(folder)
    body = runner.snapshot()
    home = get_hermes_home()
    rows = body["services"]
    measurements = runner._probes(rows)
    ready = readiness.report(body, rcd.service(home).name, measurements["probes"],
                             appliance.inspect(home, rows))
    count, recent = _journal_lines(folder, now)
    logs = {name: review._counts(folder.parent / "logs" / name, now)
            for name in ("gateway.log", "errors.log")}
    down = sorted(name for name, row in rows.items()
                  if row.get("enabled") is True and row.get("status") != "running")
    active = {key: entry for key, entry in state.get("active", {}).items()}
    return {
        "at": now,
        "ready": ready["ready"],
        "checks": ready["checks"],
        "attention": ready["attention"],
        "unavailable": ready["unavailable"],
        "sample_age_seconds": ready["sample_age_seconds"],
        "active": active,
        "down": down,
        "disabled": sorted(name for name, row in rows.items() if row.get("enabled") is False),
        "services": {name: row.get("status") for name, row in sorted(rows.items())},
        "last": state.get("last") or {},
        "watch": body.get("watch") or {},
        "journal": {"events": count, "recent": recent},
        "logs": logs,
        "review": {k: (state.get("review") or {}).get(k)
                   for k in ("at", "workers", "attention", "alerts", "pending_repairs")},
        "trends": state.get("trends", {}),
    }


def verdict(note: dict) -> str:
    return "attention needed" if (not note["ready"] or note["active"] or note["down"]) else "all clear"


def render(note: dict) -> list[str]:
    last = note.get("last") or {}
    watch = note.get("watch") or {}
    lines = [f"# EvaOS self-check · {store.timestamp(note['at'])}", "",
             f"Verdict: **{verdict(note)}**", ""]
    lines.append("## Now")
    if last:
        disks = last.get("disks") or {}
        disk = ", ".join(f"{path} {value:g}%" for path, value in sorted(disks.items())) or "n/a"
        lines.append(f"- memory {last.get('memory_pct', '?')}% · load {last.get('load_per_cpu', '?')} "
                     f"per CPU · {disk}")
    if watch:
        lines.append(f"- live watch: {watch.get('status', 'unknown')}"
                     + (f", last reading {watch.get('age_seconds')}s ago" if watch.get("age_seconds") is not None else ""))
    running = sum(1 for status in note["services"].values() if status == "running")
    lines.append(f"- services: {running} running · stopped: {', '.join(note['down']) or 'none'}"
                 f" · disabled: {', '.join(note.get('disabled', [])) or 'none'}")
    if note["active"]:
        lines.append("- active alerts: " + "; ".join(
            f"{key} since {store.timestamp(entry.get('since', 0))}" for key, entry in note["active"].items()))
    else:
        lines.append("- active alerts: none")

    if note["attention"] or note.get("unavailable"):
        lines += ["", "## Readiness"]
        if note.get("sample_age_seconds") is not None:
            lines.append(f"- last sample: {note['sample_age_seconds']}s ago")
        for key, check in note["checks"].items():
            if check["status"] != "ok":
                lines.append(f"- {key} ({check['status']}) · {check['advice']}")

    lines += ["", "## Last 24h"]
    journal = note["journal"]
    if journal["events"] < 0:
        lines.append("- journal: unavailable")
    else:
        lines.append(f"- journal: {journal['events']} events")
    for name, log in note["logs"].items():
        detail = "unavailable" if log is None else f"{log['errors']} errors, {log['warnings']} warnings"
        lines.append(f"- {name}: {detail}")
    rev = note.get("review") or {}
    if rev.get("at"):
        attention = ", ".join(rev.get("attention") or []) or "none flagged"
        lines.append(f"- daily review ({store.timestamp(rev['at'])}): {rev.get('workers')} services checked, "
                     f"attention: {attention}")
    else:
        lines.append("- daily review: not written yet")
    if journal["recent"]:
        lines += ["", "## Recent journal", *[f"- {line}" for line in journal["recent"]]]
    return lines


def write(folder: Path, now: int | None = None) -> dict:
    """Gather and atomically rewrite the note. Returns the note it wrote."""
    note = gather(folder, now)
    text = "\n".join(render(note)) + "\n"
    folder.mkdir(parents=True, exist_ok=True)
    atomic_write_text(folder / NOTE, text, mode=0o600)
    return note


def refresh_if_stale(folder: Path, boot: int | None) -> bool:
    """Rewrite a note left over from a previous boot so a new session never reads stale news."""
    if boot is None:
        return False
    try:
        if (folder / NOTE).stat().st_mtime >= boot:
            return False
    except OSError:
        pass
    write(folder)
    return True


def run(as_json: bool = False) -> dict:
    note = write(get_hermes_home() / "body")
    if as_json:
        print(json.dumps(note, indent=2, sort_keys=True))
    else:
        print("\n".join(render(note)))
    return note
