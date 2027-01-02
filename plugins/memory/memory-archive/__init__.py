"""Eva Echo stores durable notes and slot-backed facts outside the prompt.

Built-in memory (MEMORY.md / USER.md) is a fixed size every request pays for. This
provider adds a third tier — a local SQLite FTS5 table under the profile's ``memories/``
directory. ``archive_write`` saves long-tail notes (decisions, lessons, references) and
optionally slot-keyed facts with a version history (valid_from/valid_to, trust, origin);
``archive_search`` reads them back; ``prefetch`` surfaces the best few lines for the
current user message so recall happens without the note living in the system prompt.

Everything is local by default: no network, no external service, no credentials.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent.secret_scope import get_secret
from hermes_sdk import Plugin
from hermes_sdk.memory import RecallStatus
from hermes_sdk.providers import MemoryProvider

from .archive_recall import (
    DEFAULT_SEARCH_LIMIT, DEFAULT_TRUST, MAX_SEARCH_LIMIT, PREFETCH_CHARS, PREFETCH_HITS,
    fts_query, keyword_terms, pack_cards, ranked, similarity, terms_for, tokens_for,
)
from .atlas_bridge import atlas_block
from .explorer import browse

MAX_ENTRY_CHARS = 8000
MAX_TITLE_CHARS = 120
MAX_TAGS_CHARS = 200
MAX_GET_CHARS = 4000
NEAR_DUPE = 0.75
USAGE_FLUSH_NOTES = 100
USAGE_FLUSH_SECONDS = 60
MAX_KEYWORDS = 12
MAX_KEYWORD_CHARS = 40
_SLOT = re.compile(r"[a-z0-9_.:-]{1,120}")
_SLOT_ERROR = "slot must contain 1 to 120 letters, digits, dots, colons, dashes or underscores"
ORIGINS = ("said", "confirmed", "inferred", "unknown")

DEFAULT_SETTINGS: dict[str, Any] = {
    "atlas_recall": True,
    "embeddings": "off",
    "embedding_url": "",
    "embedding_model": "",
    "embedding_key_env": "OPENAI_API_KEY",
    "embedding_min_score": 0.75,
    "embedding_timeout": 5.0,
    "rerank": "off",
    "rerank_url": "http://127.0.0.1:8080/v1/rerank",
    "rerank_model": "",
    "rerank_timeout": 3.0,
}


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _parse_keywords(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    elif isinstance(value, str):
        items = value.split(",") if "," in value else value.split()
    else:
        raise ValueError("keywords must be a list of strings")
    clean: list[str] = []
    for item in items:
        keyword = " ".join(str(item).strip().split())
        if not keyword:
            continue
        if len(keyword) > MAX_KEYWORD_CHARS:
            raise ValueError(f"keyword is longer than {MAX_KEYWORD_CHARS} chars")
        if keyword.lower() in {existing.lower() for existing in clean}:
            continue
        clean.append(keyword)
    if len(clean) > MAX_KEYWORDS:
        raise ValueError(f"at most {MAX_KEYWORDS} keywords")
    return clean


def _parse_date(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("valid_from must be a date or epoch seconds")
    text = str(value).strip()
    if isinstance(value, (int, float)) or text.isdecimal():
        try:
            seconds = int(value)
        except (ValueError, OverflowError) as exc:
            raise ValueError("valid_from must be a date or epoch seconds") from exc
        if not -(2**63) <= seconds < 2**63:
            raise ValueError("valid_from is out of range")
        return seconds
    try:
        # Also accept existing ISO timestamps. Their date has always meant midnight UTC.
        day = datetime.fromisoformat(text).date()
    except ValueError as exc:
        raise ValueError("valid_from must be YYYY-MM-DD or epoch seconds") from exc
    return int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp())


def _is_on(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"on", "true", "1", "yes"}


def _load_settings(home: Path) -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    try:
        from hermes_cli.config import ConfigLayer, ConfigStore, OnReadError

        data = ConfigStore.for_path(home / "config.yaml").read(
            ConfigLayer.EFFECTIVE, on_error=OnReadError.RAISE, readonly=True, backup=False)
        plugins = data.get("plugins") or {}
        node = (((plugins.get("entries") or {}).get("memory-archive") or {}).get("settings") or {})
        if isinstance(node, dict):
            for key in settings:
                if key in node and node[key] is not None:
                    settings[key] = node[key]
        enabled = plugins.get("enabled")
        if ("memory-atlas" in (plugins.get("disabled") or ())
                or (isinstance(enabled, list) and "memory-atlas" not in enabled)):
            settings["atlas_recall"] = False
    except Exception:  # health: allow BLE001 -- an unreadable profile must not opt into external recall
        return {**DEFAULT_SETTINGS, "atlas_recall": False}
    return settings


def _dotenv_lookup(home: Path, name: str) -> str:
    try:
        for line in (home / ".env").read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _url_is_local(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return False
    if not parsed.hostname:
        return False
    if parsed.scheme == "https":
        return True
    if parsed.scheme == "http":
        return parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    return False


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    norm_l = sum(a * a for a in left) ** 0.5
    norm_r = sum(b * b for b in right) ** 0.5
    if not norm_l or not norm_r:
        return 0.0
    return dot / (norm_l * norm_r)


def _past_fact(con: sqlite3.Connection, slot: str, as_of: Any) -> dict[str, Any]:
    """Read the effective version at the end of a UTC day, or all versions."""
    if not slot:
        return {"error": "note has no slot history"}
    sql = ("SELECT version, valid_from, valid_to, trust, origin, title, body, sha, note, created_at "
           "FROM facts WHERE slot = ?")
    params: tuple = (slot,)
    if as_of is None:
        sql += " ORDER BY version DESC"
    else:
        if not isinstance(as_of, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
            return {"error": "as_of must be YYYY-MM-DD"}
        try:
            day = datetime.strptime(as_of, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            return {"error": "as_of must be YYYY-MM-DD"}
        at = int(day.timestamp()) + 86400 - 1
        sql += (" AND valid_from <= ? AND (valid_to IS NULL OR valid_to > ?) "
                "ORDER BY version DESC LIMIT 1")
        params = (slot, at, at)
    cursor = con.execute(sql, params)
    cursor.row_factory = sqlite3.Row
    versions = []
    for row in cursor:
        fact = dict(row)
        body = fact["body"] or ""
        fact["body"] = body[:MAX_GET_CHARS]
        fact["truncated"] = len(body) > MAX_GET_CHARS
        versions.append(fact)
    if as_of is not None:
        if not versions:
            return {"error": "no recorded fact for that date"}
        return {"slot": slot, "as_of": as_of, **versions[0]}
    if not versions:
        return {"error": "no such slot"}
    return {"slot": slot, "versions": versions}


def _write_args(args: dict[str, Any]) -> dict[str, Any]:
    """Validate archive_write arguments; returns {"error": ...} or the parsed fields."""
    text = str(args.get("text") or "").strip()
    if not text:
        return {"error": "text is required"}
    if len(text) > MAX_ENTRY_CHARS:
        return {"error": f"text is longer than {MAX_ENTRY_CHARS} chars"}
    title = str(args.get("title") or "").strip()[:MAX_TITLE_CHARS]
    tags = str(args.get("tags") or "").strip()[:MAX_TAGS_CHARS]
    slot = str(args.get("slot") or "").strip().lower()
    if slot and not _SLOT.fullmatch(slot):
        return {"error": _SLOT_ERROR}
    try:
        keywords = _parse_keywords(args.get("keywords")) if "keywords" in args else None
    except ValueError as exc:
        return {"error": str(exc)}
    trust: float | None = None
    if args.get("trust") is not None:
        try:
            trust = float(args["trust"])
        except (TypeError, ValueError):
            return {"error": "trust must be a number between 0 and 1"}
        if not 0.0 <= trust <= 1.0:
            return {"error": "trust must be between 0 and 1"}
    origin: str | None = None
    if args.get("origin") is not None:
        origin = str(args.get("origin")).strip().lower()
        if origin not in ORIGINS:
            return {"error": "origin must be one of said, confirmed, inferred, unknown"}
    try:
        valid_from = _parse_date(args.get("valid_from"))
    except ValueError as exc:
        return {"error": str(exc)}
    end = _is_on(args.get("end"))
    if end and not slot:
        return {"error": "end needs a slot"}
    return {"text": text, "title": title, "tags": tags, "slot": slot, "keywords": keywords,
            "trust": trust, "origin": origin, "valid_from": valid_from, "end": end,
            "sha": _digest(text)}


def _insert_note(con: sqlite3.Connection, title: str, text: str, tags: str, sha: str, created: int) -> int:
    # FTS5 can reuse a deleted rowid. Never assign the id of a closed fact to a new note.
    note = con.execute(
        "SELECT 1 + max(coalesce((SELECT rowid FROM entries ORDER BY rowid DESC LIMIT 1), 0), "
        "coalesce((SELECT max(note) FROM facts), 0))").fetchone()[0]
    con.execute(
        "INSERT INTO entries (rowid, title, body, tags, sha, created_at, last_used, uses) "
        "VALUES (?, ?, ?, ?, ?, ?, 0, 0)", (note, title, text, tags, sha, created))
    return note


def _repair_slots(con: sqlite3.Connection) -> None:
    """Split shared v1/v2 notes and restore active snapshots lost in a merge or close."""
    # After backfill, an unversioned pointer has no surviving note. Leaving it
    # would attach the next allocation of that id to an unrelated slot.
    con.execute("DELETE FROM slots WHERE NOT EXISTS "
                "(SELECT 1 FROM facts WHERE facts.slot = slots.slot AND valid_to IS NULL)")
    # Give the existing id to the slot matching the live text. Never infer missing
    # history from a different slot or discard an unmatched standalone note.
    rows = con.execute(
        "SELECT s.slot, s.note, f.title, f.body, f.tags, f.sha, f.created_at, e.body = f.body "
        "FROM slots s JOIN facts f ON f.slot = s.slot AND f.valid_to IS NULL "
        "LEFT JOIN entries e ON e.rowid = s.note "
        "WHERE s.note IN (SELECT note FROM slots GROUP BY note HAVING count(*) > 1) "
        "OR e.rowid IS NULL OR e.body IS NOT f.body "
        "ORDER BY s.note, (e.body = f.body) DESC, (e.title = f.title) DESC, s.slot"
    ).fetchall()
    retained: set[int] = set()
    for slot, old, title, body, tags, sha, created, matches in rows:
        if matches and old not in retained:
            retained.add(old)
            continue
        note = _insert_note(con, title, body, tags, sha, created)
        con.execute("UPDATE slots SET note = ? WHERE slot = ?", (note, slot))
        con.execute("UPDATE facts SET note = ? WHERE slot = ? AND valid_to IS NULL", (note, slot))
        if matches:
            con.execute("INSERT OR IGNORE INTO keywords SELECT ?, keyword, term FROM keywords WHERE note = ?",
                        (note, old))
    con.execute("CREATE UNIQUE INDEX slots_note ON slots(note)")


# Eva Echo · Project direction by Shaun Ollivierre, CEO of Akita Labs Inc.
# Preserve the evidence behind a change while recalling the current fact by default.
class ArchiveMemory(MemoryProvider):
    """Third memory tier: local archive recalled by keyword on every turn."""

    name = "memory-archive"

    def __init__(self) -> None:
        self._db: Path | None = None
        self._home: Path | None = None
        self._lock = threading.Lock()
        self._last: RecallStatus | None = None
        self._settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
        self._embeddings_on = False
        self._rerank_on = False
        self._pending_uses: dict[int, int] = {}
        self._last_flush = time.time()

    # -- lifecycle ---------------------------------------------------------

    def is_available(self) -> bool:
        return True

    def initialize(self, session_id: str, **kwargs) -> None:
        home = kwargs.get("hermes_home")
        if not home:
            raise ValueError("archive memory needs hermes_home")
        if self._db is not None:
            self.shutdown()
            self._pending_uses.clear()
        self._home = Path(home)
        self._db = self._home / "memories" / "archive.db"
        self._db.parent.mkdir(parents=True, exist_ok=True)
        self._settings = _load_settings(self._home)
        self._embeddings_on = _is_on(self._settings.get("embeddings"))
        self._rerank_on = _is_on(self._settings.get("rerank"))
        with self._lock, self._open() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS entries USING fts5("
                "title, body, tags, sha UNINDEXED, created_at UNINDEXED, last_used UNINDEXED, "
                "uses UNINDEXED, tokenize='porter unicode61')")
            con.execute("CREATE TABLE IF NOT EXISTS slots (slot TEXT PRIMARY KEY, note INTEGER NOT NULL)")
            con.execute(
                "CREATE TABLE IF NOT EXISTS facts ("
                "slot TEXT NOT NULL, version INTEGER NOT NULL, note INTEGER, title TEXT, body TEXT, "
                "tags TEXT, sha TEXT, trust REAL NOT NULL DEFAULT 0.5, origin TEXT NOT NULL DEFAULT '', "
                "valid_from INTEGER NOT NULL, valid_to INTEGER, created_at INTEGER NOT NULL, "
                "PRIMARY KEY (slot, version))")
            con.execute(
                "CREATE TABLE IF NOT EXISTS keywords ("
                "note INTEGER NOT NULL, keyword TEXT NOT NULL, term TEXT NOT NULL, "
                "PRIMARY KEY (note, keyword, term))")
            con.execute("CREATE INDEX IF NOT EXISTS keywords_term ON keywords(term)")
            con.execute(
                "CREATE TABLE IF NOT EXISTS vectors ("
                "note INTEGER PRIMARY KEY, model TEXT NOT NULL, dim INTEGER NOT NULL, "
                "vec TEXT NOT NULL, updated INTEGER NOT NULL)")
            con.execute("CREATE INDEX IF NOT EXISTS facts_note ON facts(note)")
            con.execute("CREATE INDEX IF NOT EXISTS facts_current ON facts(slot) WHERE valid_to IS NULL")
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'slots_note'").fetchone():
                self._backfill_facts(con)
                _repair_slots(con)
                # v2 tokenized accented keywords as fragments of ASCII.
                for note, word in con.execute("SELECT DISTINCT note, keyword FROM keywords").fetchall():
                    if not word.isascii():
                        con.execute("DELETE FROM keywords WHERE note = ? AND keyword = ?", (note, word))
                        con.executemany("INSERT OR IGNORE INTO keywords VALUES (?, ?, ?)",
                                        [(note, word, term) for term in keyword_terms(word)])

    @staticmethod
    def _backfill_facts(con: sqlite3.Connection) -> None:
        """Give any slot written by v1.3 a version-1 fact row so history starts somewhere."""
        rows = con.execute(
            "SELECT s.slot, s.note, e.title, e.body, e.tags, e.sha, e.created_at "
            "FROM slots s JOIN entries e ON e.rowid = s.note "
            "LEFT JOIN facts f ON f.slot = s.slot WHERE f.slot IS NULL").fetchall()
        for slot, note, title, body, tags, sha, created_at in rows:
            con.execute(
                "INSERT INTO facts (slot, version, note, title, body, tags, sha, trust, origin, "
                "valid_from, valid_to, created_at) VALUES (?, 1, ?, ?, ?, ?, ?, ?, 'unknown', ?, NULL, ?)",
                (slot, note, title, body, tags, sha, DEFAULT_TRUST, created_at, created_at))

    @contextlib.contextmanager
    def _open(self):
        if self._db is None:
            raise RuntimeError("archive memory is not initialized")
        con = sqlite3.connect(str(self._db), timeout=5)
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def system_prompt_block(self) -> str:
        return ("Archive memory: a local full-text store of longer notes outside the prompt. "
                "Use archive_write for durable facts that do not fit the pinned memory, and "
                "archive_search to look them up.")

    @contextlib.contextmanager
    def _writing(self):
        # Different sessions may open the same profile. Serialize the lookup and
        # write together, and keep buffered counters until the commit succeeds.
        with self._lock:
            with self._open() as con:
                con.execute("BEGIN IMMEDIATE")
                now = int(time.time())
                if self._pending_uses:
                    con.executemany(
                        "UPDATE entries SET last_used = ?, uses = uses + ? WHERE rowid = ?",
                        [(now, count, note) for note, count in self._pending_uses.items()])
                yield con, now
            self._pending_uses.clear()
            self._last_flush = time.time()

    def _flush_if_due(self) -> None:
        if (len(self._pending_uses) >= USAGE_FLUSH_NOTES
                or time.time() - self._last_flush >= USAGE_FLUSH_SECONDS):
            self._flush_usage()

    def _flush_usage(self) -> None:
        if self._pending_uses:
            # Read-only or temporarily busy archives can retry at the next flush.
            with contextlib.suppress(sqlite3.Error), self._writing():
                pass

    def shutdown(self) -> None:
        self._flush_usage()
        self._last = None

    # -- optional embeddings / rerank ---------------------------------------

    def _embed(self, text: str) -> list[float] | None:
        if not self._embeddings_on or self._home is None:
            return None
        url = str(self._settings.get("embedding_url") or "").strip()
        if not url or not _url_is_local(url):
            return None
        key_env = str(self._settings.get("embedding_key_env") or "OPENAI_API_KEY")
        payload = {"model": self._settings.get("embedding_model") or "text-embedding-3-small",
                   "input": (text or "")[:8000]}
        try:
            key = get_secret(key_env) or _dotenv_lookup(self._home, key_env)
            headers = {"Content-Type": "application/json"}
            if key:
                headers["Authorization"] = f"Bearer {key}"
            request = urllib.request.Request(
                url.rstrip("/") + "/embeddings", data=json.dumps(payload).encode("utf-8"),
                headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=float(self._settings.get("embedding_timeout") or 5.0)) as response:
                data = json.loads(response.read().decode("utf-8"))
            vector = data["data"][0]["embedding"]
            values = [float(x) for x in vector] if isinstance(vector, list) else []
            return values if values and all(map(math.isfinite, values)) else None
        except Exception:  # health: allow BLE001 -- an embedding failure leaves the note without a vector
            return None

    def _maybe_embed(self, note: int | None, title: str, text: str) -> None:
        if note is None or not self._embeddings_on:
            return
        vector = self._embed(f"{title}\n{text}" if title else text)
        if not vector:
            return
        try:
            with self._lock, self._open() as con:
                con.execute(
                    "INSERT OR REPLACE INTO vectors (note, model, dim, vec, updated) "
                    "SELECT rowid, ?, ?, ?, ? FROM entries WHERE rowid = ? AND title = ? AND body = ?",
                    (str(self._settings.get("embedding_model") or "text-embedding-3-small"),
                     len(vector), json.dumps(vector), int(time.time()), note, title, text))
        except sqlite3.Error:
            pass

    def _semantic_scores(self, con: sqlite3.Connection, query_vector: list[float]) -> dict[int, float]:
        out: dict[int, float] = {}
        try:
            threshold = float(self._settings["embedding_min_score"])
        except (TypeError, ValueError):
            return out
        if not 0 <= threshold <= 1:
            return out
        model = str(self._settings.get("embedding_model") or "text-embedding-3-small")
        for note, raw in con.execute("SELECT note, vec FROM vectors WHERE model = ? AND dim = ?",
                                     (model, len(query_vector))):
            try:
                score = _cosine(query_vector, json.loads(raw))
            except (ValueError, TypeError):
                continue
            if score >= threshold:
                out[int(note)] = score
        return out

    def _rerank(self, query: str, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not self._rerank_on or len(hits) < 2:
            return hits
        url = str(self._settings.get("rerank_url") or "").strip()
        if not url or not _url_is_local(url):
            return hits
        payload = {"model": self._settings.get("rerank_model") or "rerank", "query": query,
                   "documents": [f"{hit['title']}: {hit['snippet']}" for hit in hits],
                   "top_n": len(hits)}
        try:
            request = urllib.request.Request(
                url, data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=float(self._settings.get("rerank_timeout") or 3.0)) as response:
                data = json.loads(response.read().decode("utf-8"))
            order = {int(item["index"]): float(item.get("relevance_score", 0.0))
                     for item in (data.get("results") or [])
                     if isinstance(item, dict) and isinstance(item.get("index"), int)}
            if order:
                return [hit for _, hit in sorted(enumerate(hits), key=lambda pair: -order.get(pair[0], -1e9))]
        except Exception:  # health: allow BLE001 -- a rerank failure falls back to the FTS order
            return hits
        return hits

    # -- recall ------------------------------------------------------------

    def save_library_note(self, *, hermes_home: Path, title: str, text: str) -> dict:
        """Explicit Library saves never merge similar decisions, replace facts or call an embedding server."""
        archive = ArchiveMemory()
        archive.initialize("library", hermes_home=hermes_home)
        sha = _digest(text)
        with archive._writing() as (con, now):
            existing = con.execute(
                "SELECT rowid FROM entries WHERE sha = ? AND title = ? AND body = ? AND tags = 'library' "
                "AND rowid NOT IN (SELECT note FROM slots) LIMIT 1", (sha, title, text)).fetchone()
            note = existing[0] if existing else _insert_note(con, title, text, "library", sha, now)
        return {"id": note, "duplicate": existing is not None}

    def browse_memory(self, *, hermes_home: Path, query: str, at: int | None) -> dict:
        """Inspect existing stores without running setup, indexing or usage accounting."""
        settings = _load_settings(hermes_home)
        return browse(hermes_home, query=query, at=at, allow_atlas=_is_on(settings.get("atlas_recall")))

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        hits = self._search(query, limit=PREFETCH_HITS)
        block, count = pack_cards(hits) if isinstance(hits, list) else ("", 0)
        if count < PREFETCH_HITS and self._db is not None and _is_on(self._settings.get("atlas_recall")):
            separator = "\n" if block else ""
            extra, extra_count = atlas_block(query, archive_db=self._db, limit=PREFETCH_HITS - count,
                                             budget=PREFETCH_CHARS - len(block) - len(separator))
            if extra_count:
                block += separator + extra
                count += extra_count
        self._last = RecallStatus(provider_label="Eva Echo", count=count) if count else None
        return block

    def recall_status(self) -> RecallStatus | None:
        return self._last

    # -- tools -------------------------------------------------------------

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "archive_write",
                "description": ("Save a durable note in the local archive memory (outside the prompt "
                                "budget). Use for long-tail facts, decisions, references and lessons "
                                "that should be recallable later. With a slot it writes a versioned "
                                "fact (history kept); end=true closes a slot."),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "The note body."},
                        "title": {"type": "string", "description": "Short title (optional)."},
                        "tags": {"type": "string", "description": "Space-separated tags (optional)."},
                        "slot": {"type": "string", "maxLength": 120, "description": "Stable slot key (e.g. host.root_fs.journaled). Writing the same slot closes the old version and writes a new one."},
                        "keywords": {"type": "array", "items": {"type": "string"},
                                     "description": "Optional up to 12 synonyms or words people might ask with (max 40 chars each)."},
                        "trust": {"type": "number", "description": "Fact confidence 0..1 (slots, default 0.5)."},
                        "origin": {"type": "string", "enum": list(ORIGINS),
                                   "description": "Who stands behind a slot fact: said, confirmed, inferred or unknown."},
                        "valid_from": {"type": "string", "description": "When a slot fact started to hold: YYYY-MM-DD (optional)."},
                        "end": {"type": "boolean", "description": "Close the current version of this slot without writing a new one."},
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
                "description": "Read an archive note by id or slot. For a saved fact, use as_of for a past date or history=true for every version.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer", "description": "Note id (from prefetch or search)."},
                        "slot": {"type": "string", "maxLength": 120, "description": "Slot key instead of an id (optional)."},
                        "as_of": {"type": "string", "description": "Version in effect at the end of a UTC day (YYYY-MM-DD). Use the slot key for closed facts."},
                        "history": {"type": "boolean", "description": "Return all versions of the slot (valid_from, valid_to, trust, origin)."},
                    },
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
        slot = str(args.get("slot") or "").strip().lower()
        if slot and not _SLOT.fullmatch(slot):
            return {"error": _SLOT_ERROR}
        raw_id = args.get("id")
        note_id: int | None = None
        if raw_id is not None:
            if isinstance(raw_id, bool) or not isinstance(raw_id, (int, str)):
                return {"error": "id must be an integer"}
            try:
                note_id = int(raw_id)
            except ValueError:
                return {"error": "id must be an integer"}
            if not 0 < note_id < 2**63:
                return {"error": "no such note"}
        if note_id is None and not slot:
            return {"error": "id must be an integer"}
        as_of = args.get("as_of")
        history = _is_on(args.get("history"))
        if as_of is not None and history:
            return {"error": "choose either as_of or history"}
        with self._lock, self._open() as con:
            con.execute("BEGIN")
            if note_id is not None:
                held = con.execute("SELECT slot FROM slots WHERE note = ?", (note_id,)).fetchone()
                if slot and (not held or held[0] != slot):
                    return {"error": "id does not match slot"}
                slot = held[0] if held else ""
            if history or as_of is not None:
                return _past_fact(con, slot, as_of)
            if note_id is None:
                held = con.execute("SELECT note FROM slots WHERE slot = ?", (slot,)).fetchone()
                if not held:
                    return {"error": "no such note"}
                note_id = held[0]
            row = con.execute(
                "SELECT rowid, title, body, tags, created_at, last_used, uses FROM entries WHERE rowid = ?",
                (note_id,)).fetchone()
            if row is None:
                return {"error": "no such note"}
            self._pending_uses[note_id] = self._pending_uses.get(note_id, 0) + 1
            uses = row[6] + self._pending_uses[note_id]
            keywords = [r[0] for r in con.execute(
                "SELECT DISTINCT keyword FROM keywords WHERE note = ? ORDER BY keyword", (note_id,))]
            fact = None
            if slot:
                fact = con.execute(
                    "SELECT trust, origin, valid_from FROM facts WHERE slot = ? AND valid_to IS NULL "
                    "ORDER BY version DESC LIMIT 1", (slot,)).fetchone()
        self._flush_if_due()
        body = row[2]
        out: dict[str, Any] = {"id": row[0], "title": row[1], "tags": row[3], "created_at": row[4],
                               "uses": uses,
                               "body": body[:MAX_GET_CHARS],
                               "truncated": len(body) > MAX_GET_CHARS}
        if slot:
            out["slot"] = slot
        if keywords:
            out["keywords"] = keywords
        if fact:
            out["trust"], out["origin"], out["valid_from"] = fact[0], fact[1], fact[2]
        return out

    def _store_keywords(self, con: sqlite3.Connection, note: int, keywords: list[str]) -> None:
        con.execute("DELETE FROM keywords WHERE note = ?", (note,))
        for keyword in keywords:
            for term in keyword_terms(keyword):
                con.execute("INSERT OR IGNORE INTO keywords (note, keyword, term) VALUES (?, ?, ?)",
                            (note, keyword, term))

    def _start_fact(self, con: sqlite3.Connection, slot: str, note: int, title: str, body: str,
                    tags: str, sha: str, trust: float | None, origin: str | None,
                    valid_from: int | None, now: int) -> int:
        previous = con.execute(
            "SELECT version, trust, origin FROM facts WHERE slot = ? ORDER BY version DESC LIMIT 1",
            (slot,)).fetchone()
        version = (previous[0] if previous else 0) + 1
        effective = valid_from if valid_from is not None else now
        con.execute("UPDATE facts SET valid_to = max(valid_from, ?) WHERE slot = ? AND valid_to IS NULL",
                    (effective, slot))
        con.execute(
            "INSERT INTO facts (slot, version, note, title, body, tags, sha, trust, origin, "
            "valid_from, valid_to, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
            (slot, version, note, title, body, tags, sha,
             trust if trust is not None else (previous[1] if previous else DEFAULT_TRUST),
             origin if origin is not None else (previous[2] if previous else "unknown"),
             effective, now))
        con.execute("INSERT INTO slots (slot, note) VALUES (?, ?) "
                    "ON CONFLICT(slot) DO UPDATE SET note = excluded.note", (slot, note))
        return version

    def _write(self, args: dict[str, Any]) -> dict[str, Any]:
        parsed = _write_args(args)
        if "error" in parsed:
            return {"error": parsed["error"]}
        text, title = parsed["text"], parsed["title"]
        tags, slot, keywords = parsed["tags"], parsed["slot"], parsed["keywords"]
        trust, origin, valid_from = parsed["trust"], parsed["origin"], parsed["valid_from"]
        end, sha = parsed["end"], parsed["sha"]
        with self._writing() as (con, now):
            held = con.execute("SELECT note FROM slots WHERE slot = ?", (slot,)).fetchone() if slot else None
            if end:
                if not held:
                    return {"error": "no active fact for that slot"}
                note = held[0]
                con.execute("UPDATE facts SET valid_to = max(valid_from, ?) WHERE slot = ? AND valid_to IS NULL",
                            (now, slot))
                con.execute("DELETE FROM slots WHERE slot = ?", (slot,))
                con.execute("DELETE FROM entries WHERE rowid = ?", (note,))
                con.execute("DELETE FROM keywords WHERE note = ?", (note,))
                con.execute("DELETE FROM vectors WHERE note = ?", (note,))
                return {"ok": True, "slot": slot, "id": note, "ended": True}

            if slot:
                if held:
                    note = held[0]
                    con.execute(
                        "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, last_used = ?, "
                        "uses = uses + 1 WHERE rowid = ?", (title, text, tags, sha, now, note))
                    con.execute("DELETE FROM vectors WHERE note = ?", (note,))
                else:
                    note = _insert_note(con, title, text, tags, sha, now)
                version = self._start_fact(con, slot, note, title, text, tags, sha, trust, origin, valid_from, now)
                result: dict[str, Any] = {"ok": True, "id": note, "slot": slot, "version": version}
                if held:
                    result["replaced"] = True
                else:
                    result["chars"] = len(text)
            else:
                result = self._write_note(con, text, title, tags, sha, now)
                note = result["id"]
                if self._embeddings_on:
                    title, text = con.execute("SELECT title, body FROM entries WHERE rowid = ?", (note,)).fetchone()
            if keywords is not None:
                self._store_keywords(con, note, keywords)
        self._maybe_embed(note, title, text)
        return result

    @staticmethod
    def _write_note(con: sqlite3.Connection, text: str, title: str, tags: str, sha: str,
                    now: int) -> dict[str, Any]:
        # A curated brief must retain its exact title and references even when an agent
        # later writes a longer near-duplicate. The offline curator uses the same rule.
        existing = con.execute(
            "SELECT rowid FROM entries WHERE sha = ? AND body = ? "
            "AND rowid NOT IN (SELECT note FROM slots) LIMIT 1", (sha, text)).fetchone()
        if existing:
            return {"ok": True, "id": existing[0], "duplicate": True}
        fts = fts_query(terms_for(text))
        if fts:
            new_tokens = tokens_for(text)
            rows = con.execute(
                "SELECT rowid, title, body, tags FROM entries WHERE entries MATCH ? "
                "AND tags IS NOT 'library' AND rowid NOT IN (SELECT note FROM slots) ORDER BY rank LIMIT 8", (fts,)).fetchall()
            for rowid, old_title, old_body, old_tags in rows:
                if similarity(tokens_for(old_body), new_tokens) >= NEAR_DUPE:
                    merged_tags = " ".join(dict.fromkeys(f"{old_tags} {tags}".split()))[:MAX_TAGS_CHARS]
                    merged_body = text if len(text) > len(old_body) else old_body
                    con.execute(
                        "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, uses = uses + 1 "
                        "WHERE rowid = ?",
                        (old_title or title, merged_body, merged_tags, _digest(merged_body), rowid))
                    if merged_body != old_body or (not old_title and title):
                        con.execute("DELETE FROM vectors WHERE note = ?", (rowid,))
                    return {"ok": True, "id": rowid, "merged": True}
        note = _insert_note(con, title, text, tags, sha, now)
        return {"ok": True, "id": note, "chars": len(text)}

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
        terms = terms_for(query)
        if not terms or self._db is None or not self._db.exists():
            return {"hits": []} if raw else []
        # A slow optional embedding request must not block the profile's local reads or writes.
        vector = self._embed(query) if self._embeddings_on else None
        try:
            with self._lock, self._open() as con:
                con.execute("BEGIN")
                scores = self._semantic_scores(con, vector) if vector else {}
                hits = ranked(con, terms, limit, semantic=scores)
                for hit in hits:
                    note = hit["id"]
                    self._pending_uses[note] = self._pending_uses.get(note, 0) + 1
                    hit["uses"] += self._pending_uses[note]
        except sqlite3.Error:
            return {"hits": []} if raw else []
        self._flush_if_due()
        hits = self._rerank(query, hits)
        return {"hits": hits} if raw else hits


def _factory() -> ArchiveMemory:
    return ArchiveMemory()


plugin = Plugin()
plugin.memory(_factory)
