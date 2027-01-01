#!/usr/bin/env python3
"""Daily distillation: propose durable notes from recent sessions and host events.

Reads the last ``--hours`` (default 24) of session messages from ``state.db`` and new lines of
``body/journal.md``, extracts preference/decision signals and notable host events, and appends
candidates to ``memories/archive-inbox.jsonl``. Nothing is written to the archive itself:
a candidate must be reviewed and then stored with ``archive_write`` (the weekly curator lists
pending inbox items). Secret-looking text is rejected, and candidates are de-duplicated
against the archive, the existing inbox and each other.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from hermes_constants import get_hermes_home

MAX_PROPOSALS = 5
MAX_TEXT = 1200
MIN_TEXT = 36
NEAR_DUPE = 0.75

_STOP = frozenset("""
a about above after again against all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has
have having he her here hers him his how i if in into is it its itself me more most my no nor
not of off on once only or other our out over own same she should so some such than that the
their them then there these they this those through to too under until up very was we were what
when where which while who whom why with would you your yours should know want please tell say
ask need help thing things something anything maybe really actually just like get got make
""".split())
_WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{1,}")
_SIGNAL = re.compile(
    r"\b(remember|note that|from now on|always|never|prefer|prefs?|we decided|decided to|"
    r"decision:|lesson:|don'?t forget|keep in mind|make sure|i want you to|use .* instead)\b", re.IGNORECASE)
_STRONG_SIGNAL = re.compile(
    r"\b(we decided|decided to|decision:|lesson:|from now on|note that|remember)\b", re.IGNORECASE)
_JOURNAL_SIGNAL = re.compile(
    r"\b(panic|fsck|journaling|wapbl|incident|crash|savecore|dump|repaired|recovered|"
    r"filesystem|root fs|boot .*no shutdown)\b", re.IGNORECASE)
_JOURNAL_NOISE = re.compile(r"NPF blocked|Accepted logins|Alert |Cleared |Sampling gap|Unavailable sensors", re.IGNORECASE)
_SECRET = re.compile(
    r"(?i)(?:api[_-]?key|secret|password|passwd|pwd|token|access[_-]?key|authorization)\s*[:=]\s*"
    r"['\"]?[A-Za-z0-9_\-./+]{6,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\bsk-[A-Za-z0-9]{16,}|\bghp_[A-Za-z0-9]{20,}|\bxox[baprs]-[A-Za-z0-9-]{10,}"
    r"|\b(?:OR|OPENAI|OPENROUTER|ANTHROPIC|GITHUB)_[A-Z0-9_]*KEY\s*=")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _tokens(text: str) -> frozenset[str]:
    words = (w.strip("._+-") for w in _WORD.findall((text or "").lower()))
    return frozenset(w for w in words if len(w) > 2 and w not in _STOP)


def _similarity(left: frozenset[str], right: frozenset[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _looks_secret(text: str) -> bool:
    return bool(_SECRET.search(text or ""))


def _title_from(text: str) -> str:
    words = " ".join(text.split()).strip(" -:.")
    if len(words) <= 60:
        return words
    return (words[:57].rsplit(" ", 1)[0] + "…") if " " in words[:57] else words[:60]


def _load_archive_texts(home: Path) -> list[tuple[str, frozenset[str]]]:
    db = home / "memories" / "archive.db"
    if not db.exists():
        return []
    try:
        from hermes_cli.sqlite_safe_read import connect_tracked

        con = connect_tracked(f"file:{db}?mode=ro", tracking_path=db, uri=True, timeout=5)
        rows = con.execute("SELECT body FROM entries").fetchall()
        con.close()
        return [(str(body or ""), _tokens(str(body or ""))) for (body,) in rows]
    except sqlite3.Error:
        return []


def _existing_inbox(home: Path) -> list[str]:
    path = home / "memories" / "archive-inbox.jsonl"
    if not path.exists():
        return []
    texts: list[str] = []
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("text"):
            texts.append(str(item["text"]))
    return texts


def _read_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def _session_candidates(home: Path, since: float, state: dict, now: int) -> tuple[list[dict], int]:
    db = home / "state.db"
    proposals: list[dict] = []
    last_id = int(state.get("last_message_id") or 0)
    highest_id = last_id
    if not db.exists():
        return proposals, highest_id
    try:
        from hermes_cli.sqlite_safe_read import connect_tracked

        con = connect_tracked(f"file:{db}?mode=ro", tracking_path=db, uri=True, timeout=5)
        try:
            highest_id = int(con.execute("SELECT COALESCE(MAX(id), 0) FROM messages").fetchone()[0])
            rows = con.execute(
                "SELECT id, session_id, role, content FROM messages WHERE id > ? AND timestamp >= ? "
                "AND role IN ('user', 'assistant') ORDER BY id", (last_id, since)).fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return proposals, highest_id
    for msg_id, session_id, role, content in rows:
        text = str(content or "").strip()
        if not text or text.startswith("{") or text.startswith("[tool"):
            continue
        sentences: list[str] = []
        for raw in _SENTENCE_SPLIT.split(text):
            sentence = " ".join(raw.split())
            if not (MIN_TEXT <= len(sentence) <= 600):
                continue
            signal = _SIGNAL if role == "user" else _STRONG_SIGNAL
            if signal.search(sentence):
                sentences.append(sentence)
        if not sentences:
            continue
        body = " ".join(sentences)[:MAX_TEXT]
        proposals.append({
            "kind": "note", "title": _title_from(sentences[0]), "text": body,
            "tags": "distill pending session", "reason": "session message",
            "source": {"session_id": session_id, "message_id": msg_id, "role": role},
            "proposed_at": now,
        })
    return proposals, highest_id


def _journal_candidates(home: Path, state: dict, now: int) -> tuple[list[dict], int]:
    path = home / "body" / "journal.md"
    if not path.exists():
        return [], int(state.get("journal_lines") or 0)
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    start = int(state.get("journal_lines") or 0)
    if start > len(lines):
        start = 0
    fresh = lines[start:]
    picked = [line.strip() for line in fresh
              if line.lstrip().startswith("- ") and _JOURNAL_SIGNAL.search(line)
              and not _JOURNAL_NOISE.search(line)]
    proposals: list[dict] = []
    if picked:
        day = datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%d")
        body = "\n".join(picked[-8:])[:MAX_TEXT]
        proposals.append({
            "kind": "note", "title": f"Host events {day}", "text": body,
            "tags": "distill pending host", "reason": "body journal",
            "source": {"journal_lines": len(picked)}, "proposed_at": now,
        })
    return proposals, len(lines)


def run(home: Path, hours: float = 24.0, now: int | None = None, dry_run: bool = False) -> dict:
    now = int(now if now is not None else time.time())
    since = now - int(hours * 3600)
    memories = home / "memories"
    state_path = memories / ".distill-state.json"
    state = _read_state(state_path)
    proposals, highest_message = _session_candidates(home, since, state, now)
    journal_props, journal_lines = _journal_candidates(home, state, now)
    proposals.extend(journal_props)

    archive_texts = _load_archive_texts(home)
    inbox_texts = _existing_inbox(home)
    known_sha = {_digest(text) for text in inbox_texts}
    seen_sha: set[str] = set()
    seen_tokens: list[frozenset[str]] = []
    inbox_tokens = [_tokens(text) for text in inbox_texts]

    accepted: list[dict] = []
    skipped = 0
    for item in proposals:
        text = item["text"].strip()
        if len(text) < MIN_TEXT or len(text) > MAX_TEXT:
            skipped += 1
            continue
        if _looks_secret(text):
            skipped += 1
            continue
        sha = _digest(text)
        tokens = _tokens(text)
        if sha in known_sha or sha in seen_sha:
            skipped += 1
            continue
        if any(_similarity(tokens, other) >= NEAR_DUPE for _, other in archive_texts) or \
                any(_similarity(tokens, other) >= NEAR_DUPE for other in inbox_tokens) or \
                any(_similarity(tokens, other) >= NEAR_DUPE for other in seen_tokens):
            skipped += 1
            continue
        seen_sha.add(sha)
        seen_tokens.append(tokens)
        item["id"] = sha[:12]
        item["status"] = "pending"
        accepted.append(item)
        if len(accepted) >= MAX_PROPOSALS:
            break

    if accepted and not dry_run:
        memories.mkdir(parents=True, exist_ok=True)
        inbox = memories / "archive-inbox.jsonl"
        is_new = not inbox.exists()
        with inbox.open("a", encoding="utf-8") as handle:
            for item in accepted:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        if is_new:
            os.chmod(inbox, 0o600)
    if not dry_run:
        _write_state(state_path, {"last_message_id": max(highest_message, int(state.get("last_message_id") or 0)),
                                  "journal_lines": journal_lines})
    return {"at": now, "proposed": accepted, "skipped": skipped,
            "inbox": str(memories / "archive-inbox.jsonl"), "dry_run": dry_run}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Propose memory notes from recent sessions and host events.")
    parser.add_argument("--hermes-home", default=os.environ.get("HERMES_HOME") or str(get_hermes_home()))
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--now", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = run(Path(args.hermes_home), hours=args.hours, now=args.now, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    count = len(result["proposed"])
    if not count:
        print("Distill: nothing new to propose.")
        return 0
    verb = "would queue" if result["dry_run"] else "queued"
    print(f"Distill: {count} proposal(s) {verb} for review → memories/archive-inbox.jsonl "
          f"({result['skipped']} skipped)")
    for item in result["proposed"]:
        print(f"  [{item['id']}] {item['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
