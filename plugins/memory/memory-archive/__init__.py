"""Archive memory: durable notes stored outside the prompt, recalled on demand.

Built-in memory (MEMORY.md / USER.md) is a fixed size that every request pays for. This
provider adds a third tier — a local SQLite FTS5 table under the profile's ``memories/``
directory. ``archive_write`` saves long-tail notes (decisions, lessons, references);
``archive_search`` reads them back; ``prefetch`` surfaces the best few lines for the
current user message so recall happens without the note living in the system prompt.

Everything is local: no network, no external service, no credentials.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from hermes_sdk import Plugin
from hermes_sdk.memory import RecallStatus
from hermes_sdk.providers import MemoryProvider

MAX_ENTRY_CHARS = 8000
MAX_TITLE_CHARS = 120
MAX_TAGS_CHARS = 200
MAX_GET_CHARS = 4000
PREFETCH_HITS = 3
PREFETCH_CHARS = 700
DEFAULT_SEARCH_LIMIT = 5
MAX_SEARCH_LIMIT = 20
NEAR_DUPE = 0.75
RECENT_USED_BOOST = 0.4
USE_BOOST = 0.05
RECENT_DAYS = 7

_STOP = frozenset("""
a about above after again against all am an and any are aren't as at be because been before
being below between both but by can cannot could didn't do does doesn't doing don't down during
each few for from further had hadn't has hasn't have haven't having he her here hers herself
him himself his how i if in into is isn't it its itself let's me more most mustn't my myself
no nor not of off on once only or other ought our ours ourselves out over own same shan't she
should shouldn't so some such than that the their theirs them themselves then there these they
this those through to too under until up very was wasn't we were weren't what when where which
while who whom why with won't would wouldn't you your yours yourself yourselves ok okay yes no
hey hello hi thanks thank please sure yeah yep nope right now just like get got make want
need see look using use used within when what which who how why will shall may might should would could want please tell say ask help thing things something anything maybe really actually
""".split())

_WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{1,}")


def _terms(text: str, limit: int = 12) -> list[str]:
    words: list[str] = []
    for word in _WORD.findall((text or "").lower()):
        word = word.strip("._+-")
        if len(word) < 3 or word in _STOP or word in words:
            continue
        words.append(word[:64])
        if len(words) >= limit:
            break
    return words


def _fts_query(text: str) -> str:
    terms = _terms(text)
    return " OR ".join(f'"{term}"' for term in terms)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _tokens(text: str) -> frozenset[str]:
    words = (word.strip("._+-") for word in _WORD.findall((text or "").lower()))
    return frozenset(word for word in words if len(word) > 2 and word not in _STOP)


def _similarity(left: frozenset[str], right: frozenset[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


class ArchiveMemory(MemoryProvider):
    """Third memory tier: local archive recalled by keyword on every turn."""

    name = "memory-archive"

    def __init__(self) -> None:
        self._db: Path | None = None
        self._lock = threading.Lock()
        self._last: RecallStatus | None = None

    # -- lifecycle ---------------------------------------------------------

    def is_available(self) -> bool:
        return True

    def initialize(self, session_id: str, **kwargs) -> None:
        home = kwargs.get("hermes_home")
        if not home:
            raise ValueError("archive memory needs hermes_home")
        self._db = Path(home) / "memories" / "archive.db"
        self._db.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, self._connect() as con:
            con.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS entries USING fts5("
                "title, body, tags, sha UNINDEXED, created_at UNINDEXED, last_used UNINDEXED, "
                "uses UNINDEXED, tokenize='porter unicode61')")
            con.execute("CREATE TABLE IF NOT EXISTS slots (slot TEXT PRIMARY KEY, note INTEGER NOT NULL)")

    def _connect(self) -> sqlite3.Connection:
        if self._db is None:
            raise RuntimeError("archive memory is not initialized")
        return sqlite3.connect(str(self._db), timeout=5)

    def system_prompt_block(self) -> str:
        return ("Archive memory: a local full-text store of longer notes outside the prompt. "
                "Use archive_write for durable facts that do not fit the pinned memory, and "
                "archive_search to look them up.")

    def shutdown(self) -> None:
        self._last = None

    # -- recall ------------------------------------------------------------

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        hits = self._search(query, limit=PREFETCH_HITS)
        if not isinstance(hits, list) or not hits:
            self._last = None
            return ""
        lines = ["Archive memory (local notes recalled for this turn):"]
        size = len(lines[0])
        for hit in hits:
            title = hit["title"] or "note"
            line = f"- [{hit['id']}] {title}: {hit['snippet']}"
            if size + len(line) + 1 > PREFETCH_CHARS:
                break
            lines.append(line)
            size += len(line) + 1
        lines.append("Call archive_search for more.")
        self._last = RecallStatus(provider_label="Archive", count=len(lines) - 2)
        return "\n".join(lines)

    def recall_status(self) -> RecallStatus | None:
        return self._last

    # -- tools -------------------------------------------------------------

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "archive_write",
                "description": ("Save a durable note in the local archive memory (outside the prompt "
                                "budget). Use for long-tail facts, decisions, references and lessons "
                                "that should be recallable later."),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "The note body."},
                        "title": {"type": "string", "description": "Short title (optional)."},
                        "tags": {"type": "string", "description": "Space-separated tags (optional)."},
                        "slot": {"type": "string", "description": "Stable slot key (e.g. host.root_fs.journaled). Writing the same slot replaces that note in place."},
                    },
                    "required": ["text"],
                },
            },
            {
                "name": "archive_search",
                "description": "Search the local archive memory (SQLite FTS5) and return matching notes.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search text."},
                        "limit": {"type": "integer", "description": "Max hits (default 5)."},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "archive_get",
                "description": "Read one archive memory note in full by its id (from prefetch or search).",
                "parameters": {
                    "type": "object",
                    "properties": {"id": {"type": "integer", "description": "Note id."}},
                    "required": ["id"],
                },
            },
        ]

    def handle_tool_call(self, tool_name: str, args: dict[str, Any], **kwargs) -> str:
        if tool_name == "archive_write":
            return json.dumps(self._write(args))
        if tool_name == "archive_search":
            return json.dumps(self._search(json.dumps(args), raw=True))
        if tool_name == "archive_get":
            return json.dumps(self._get(args))
        return json.dumps({"error": f"unknown tool {tool_name}"})

    def _get(self, args: dict[str, Any]) -> dict[str, Any]:
        raw_id = args.get("id")
        if isinstance(raw_id, bool) or not isinstance(raw_id, (int, str)):
            return {"error": "id must be an integer"}
        try:
            note_id = int(raw_id)
        except ValueError:
            return {"error": "id must be an integer"}
        with self._lock, self._connect() as con:
            row = con.execute(
                "SELECT rowid, title, body, tags, created_at, last_used, uses FROM entries WHERE rowid = ?",
                (note_id,)).fetchone()
            if row is None:
                return {"error": "no such note"}
            con.execute("UPDATE entries SET last_used = ?, uses = uses + 1 WHERE rowid = ?",
                        (int(time.time()), note_id))
        body = row[2]
        with self._lock, self._connect() as con:
            slot_row = con.execute("SELECT slot FROM slots WHERE note = ? ORDER BY slot LIMIT 1", (note_id,)).fetchone()
        out = {"id": row[0], "title": row[1], "tags": row[3], "created_at": row[4],
               "uses": row[6] + 1, "body": body[:MAX_GET_CHARS],
               "truncated": len(body) > MAX_GET_CHARS}
        if slot_row:
            out["slot"] = slot_row[0]
        return out

    def _write(self, args: dict[str, Any]) -> dict[str, Any]:
        text = str(args.get("text") or "").strip()
        if not text:
            return {"error": "text is required"}
        if len(text) > MAX_ENTRY_CHARS:
            return {"error": f"text is longer than {MAX_ENTRY_CHARS} chars"}
        title = str(args.get("title") or "").strip()[:MAX_TITLE_CHARS]
        tags = str(args.get("tags") or "").strip()[:MAX_TAGS_CHARS]
        slot = str(args.get("slot") or "").strip().lower()[:120]
        if slot and not re.fullmatch(r"[a-z0-9_.:\-]+", slot):
            return {"error": "slot must be lowercase letters, digits, dots, dashes or underscores"}
        sha = _digest(text)
        new_tokens = _tokens(text)
        with self._lock, self._connect() as con:
            if slot:
                held = con.execute("SELECT note FROM slots WHERE slot = ?", (slot,)).fetchone()
                if held:
                    con.execute(
                        "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, last_used = ?, "
                        "uses = uses + 1 WHERE rowid = ?",
                        (title, text, tags, sha, int(time.time()), held[0]))
                    return {"ok": True, "id": held[0], "replaced": True}
            existing = con.execute("SELECT rowid FROM entries WHERE sha = ? LIMIT 1", (sha,)).fetchone()
            if existing:
                if slot:
                    con.execute("INSERT OR REPLACE INTO slots (slot, note) VALUES (?, ?)", (slot, existing[0]))
                return {"ok": True, "id": existing[0], "duplicate": True}
            # Near-duplicate collapse: look at FTS candidates for the new text and merge when the
            # token sets mostly agree, so repeated lessons do not pile up as separate notes.
            fts = _fts_query(text)
            if fts and new_tokens:
                try:
                    rows = con.execute(
                        "SELECT rowid, title, body, tags FROM entries WHERE entries MATCH ? "
                        "ORDER BY rank LIMIT 8", (fts,)).fetchall()
                except sqlite3.Error:
                    rows = []
                for rowid, old_title, old_body, old_tags in rows:
                    if _similarity(_tokens(old_body), new_tokens) >= NEAR_DUPE:
                        merged_tags = " ".join(dict.fromkeys(f"{old_tags} {tags}".split()))[:MAX_TAGS_CHARS]
                        merged_body = text if len(text) > len(old_body) else old_body
                        con.execute(
                            "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, uses = uses + 1 "
                            "WHERE rowid = ?",
                            (old_title or title, merged_body, merged_tags, _digest(merged_body), rowid))
                        if slot:
                            con.execute("INSERT OR REPLACE INTO slots (slot, note) VALUES (?, ?)", (slot, rowid))
                        return {"ok": True, "id": rowid, "merged": True}
            now = int(time.time())
            cursor = con.execute(
                "INSERT INTO entries (title, body, tags, sha, created_at, last_used, uses) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", (title, text, tags, sha, now, 0, 0))
            if slot:
                con.execute("INSERT OR REPLACE INTO slots (slot, note) VALUES (?, ?)", (slot, cursor.lastrowid))
            return {"ok": True, "id": cursor.lastrowid, "chars": len(text)}

    def _search(self, query: str, *, limit: int = DEFAULT_SEARCH_LIMIT,
                raw: bool = False) -> list[dict[str, Any]] | dict[str, Any]:
        if raw:
            parsed = json.loads(query)
            query = str(parsed.get("query") or "")
            try:
                limit = int(parsed.get("limit") or DEFAULT_SEARCH_LIMIT)
            except (TypeError, ValueError):
                limit = DEFAULT_SEARCH_LIMIT
        limit = max(1, min(limit, MAX_SEARCH_LIMIT))
        fts = _fts_query(query)
        if not fts or self._db is None or not self._db.exists():
            return {"hits": []} if raw else []
        now = int(time.time())
        try:
            with self._lock, self._connect() as con:
                rows = con.execute(
                    "SELECT rowid, title, snippet(entries, 1, '[', ']', '…', 12), tags, created_at, uses, "
                    "last_used, bm25(entries, 2.5, 1.0, 1.5, 0, 0, 0, 0) FROM entries "
                    "WHERE entries MATCH ? ORDER BY rank LIMIT ?",
                    (fts, max(limit * 3, limit))).fetchall()

                def rank(row: tuple) -> float:
                    # BM25 is the base; a note that keeps being useful gets a small lift so
                    # repeatedly recalled knowledge outranks one-off mentions.
                    recency = RECENT_USED_BOOST if row[6] and now - row[6] <= RECENT_DAYS * 86400 else 0.0
                    return row[7] - min(row[5], 10) * USE_BOOST - recency

                rows = sorted(rows, key=rank)[:limit]
                if rows:
                    con.executemany("UPDATE entries SET last_used = ?, uses = uses + 1 WHERE rowid = ?",
                                    [(now, row[0]) for row in rows])
        except sqlite3.Error:
            return {"hits": []} if raw else []
        hits = [{"id": row[0], "title": row[1], "snippet": row[2], "tags": row[3],
                 "created_at": row[4], "uses": row[5] + 1} for row in rows]
        return {"hits": hits} if raw else hits


def _factory() -> ArchiveMemory:
    return ArchiveMemory()


plugin = Plugin()
plugin.memory(_factory)
