"""Feedback store: append-only JSONL of the user's verdicts on answers, plus review helpers.

One line per verdict: when, which way, the user's reason, excerpts of what was asked and
answered, and which session/model produced it. ``summarize`` is what the scheduled review
reads, so the review sees *why* an answer missed in the user's own words, not just that it did.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Optional

from hermes_constants import get_hermes_home

VERDICTS = ("up", "down")
EXCERPT_LIMIT = 400
_FILE_NAME = "feedback.jsonl"


def feedback_path() -> Path:
    return get_hermes_home() / _FILE_NAME


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            block["text"] for block in content if isinstance(block, dict) and isinstance(block.get("text"), str)
        )
    return ""


def _redacted_excerpt(text: str, limit: int) -> str:
    from agent.redact import redact_sensitive_text

    redacted = redact_sensitive_text(text, force=True)
    return redacted if len(redacted) <= limit else redacted[: limit - 1] + "…"


def last_message_excerpt(messages: Iterable[Any] | None, role: str, limit: int = EXCERPT_LIMIT) -> str:
    """The newest message from ``role``, whitespace-collapsed, secrets redacted, capped at ``limit``."""
    for msg in reversed(list(messages or ())):
        if not isinstance(msg, dict) or msg.get("role") != role:
            continue
        text = " ".join(_message_text(msg.get("content")).split())
        if text:
            return _redacted_excerpt(text, limit)
    return ""


def record(
    verdict: str,
    *,
    note: str = "",
    asked: str = "",
    answer: str = "",
    session_id: str = "",
    platform: str = "",
    model: str = "",
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}, got {verdict!r}")
    entry = {
        "ts": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "verdict": verdict,
        "note": note.strip(),
        "asked": asked,
        "answer": answer,
        "session_id": session_id,
        "platform": platform,
        "model": model,
    }
    path = feedback_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def load(limit: Optional[int] = None) -> list[dict[str, Any]]:
    path = feedback_path()
    if not path.exists():
        return []
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:  # a torn line from a crash must not hide the other verdicts
            continue
        if isinstance(entry, dict) and entry.get("verdict") in VERDICTS:
            entries.append(entry)
    return entries[-limit:] if limit else entries


def _entry_time(entry: dict[str, Any]) -> Optional[datetime]:
    try:
        stamp = datetime.fromisoformat(str(entry.get("ts", "")))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)


@dataclass(frozen=True)
class Summary:
    days: int
    up: int
    down: int
    notes: tuple[dict[str, Any], ...]
    models: tuple[tuple[str, int, int], ...]

    @property
    def total(self) -> int:
        return self.up + self.down


def summarize(days: int = 30, now: Optional[datetime] = None) -> Summary:
    end = now or datetime.now(UTC)
    cutoff = end - timedelta(days=days)
    entries = [e for e in load() if (t := _entry_time(e)) is not None and cutoff <= t <= end]
    up = sum(1 for e in entries if e["verdict"] == "up")
    down = len(entries) - up
    per_model: dict[str, list[int]] = {}
    for entry in entries:
        tally = per_model.setdefault(str(entry.get("model") or "unknown"), [0, 0])
        tally[0 if entry["verdict"] == "up" else 1] += 1
    return Summary(
        days=days,
        up=up,
        down=down,
        notes=tuple(e for e in entries if e.get("note")),
        models=tuple((name, tally[0], tally[1]) for name, tally in sorted(per_model.items())),
    )


_EVENTS = {
    "Boot ": "boots", "Alert ": "alerts", "Cleared ": "cleared", "Recovery ": "recovery_attempts",
    "Installed ": "install_events", "Removed ": "removal_events", "Saved crash ": "crash_reports",
    "Configuration added:": "config_changes", "Configuration changed:": "config_changes",
    "Configuration removed:": "config_changes",
    "Historical panic ": "historical_panic_records", "Incomplete or unsafe dump ": "incomplete_dumps",
    "eva_dashboard ": "service_observations", "eva_gateway_": "service_observations",
    "eva_model ": "service_observations", "pulse ": "service_observations",
}


def _journal_counts(end: datetime) -> tuple[dict[str, int], str]:
    """Only send known event categories. Journal lines may contain arbitrary host data."""
    journal = get_hermes_home() / "body" / "journal.md"
    cutoff = end - timedelta(days=7)
    counts: Counter[str] = Counter()
    try:
        with journal.open("rb") as handle:
            offset = max(0, handle.seek(0, 2) - 2**20)
            handle.seek(offset)
            if offset:
                handle.readline()
            for line in handle:
                stamp, _, detail = line.decode(errors="replace").removeprefix("- ").partition("  ")
                when = _entry_time({"ts": stamp})
                if when is not None and cutoff <= when <= end:
                    for prefix, label in _EVENTS.items():
                        if detail.startswith(prefix):
                            counts[label] += 1
                            break
    except FileNotFoundError:
        return {}, "absent"
    return dict(counts), "limited to last MiB" if offset else "available"


def weekly_review(now: Optional[datetime] = None) -> dict[str, Any]:
    """Bound the model input. Never forward conversation excerpts or raw journal lines."""
    end = now or datetime.now(UTC)
    summary = summarize(7, end)
    events, journal = _journal_counts(end)
    notes = [{"verdict": row["verdict"], "note": _redacted_excerpt(" ".join(str(row["note"]).split()), 240)}
             for row in summary.notes[-20:]]
    return {"wakeAgent": bool(summary.total or events), "days": 7, "through": end.isoformat(),
            "feedback": {"up": summary.up, "down": summary.down}, "notes": notes,
            "journal": journal, "events": events}


def _tally(up: int, down: int) -> str:
    return f"{up} 👍 / {down} 👎"


def format_list(entries: list[dict[str, Any]]) -> str:
    lines = []
    for entry in entries:
        glyph = "👍" if entry["verdict"] == "up" else "👎"
        detail = entry.get("note") or entry.get("asked") or ""
        when = str(entry.get("ts", ""))[:16].replace("T", " ")
        lines.append(f"{when}  {glyph}  {detail}".rstrip())
    return "\n".join(lines)


def format_summary(summary: Summary) -> str:
    header = f"Feedback, last {summary.days} day(s): {_tally(summary.up, summary.down)}"
    if not summary.total:
        return header + "\nNo verdicts yet — after an answer: `/feedback up [why]` or `/feedback down [why]`."
    lines = [header]
    if summary.notes:
        lines.append("")
        lines.append("Notes from the user:")
        for entry in summary.notes:
            glyph = "👍" if entry["verdict"] == "up" else "👎"
            lines.append(f"  {str(entry.get('ts', ''))[:10]} {glyph} {entry['note']}")
    if len(summary.models) > 1:
        lines.append("")
        lines.append("By model: " + "; ".join(f"{name} ({_tally(u, d)})" for name, u, d in summary.models))
    return "\n".join(lines)
