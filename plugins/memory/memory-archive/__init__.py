"""Archive memory: durable notes and slot-backed facts stored outside the prompt.

Built-in memory (MEMORY.md / USER.md) is a fixed size every request pays for. This
provider adds a third tier — a local SQLite FTS5 table under the profile's ``memories/``
directory. ``archive_write`` saves long-tail notes (decisions, lessons, references) and
optionally slot-keyed facts with a version history (valid_from/valid_to, trust, origin);
``archive_search`` reads them back; ``prefetch`` surfaces the best few lines for the
current user message so recall happens without the note living in the system prompt.

v2 adds: per-note keywords (synonym recall without embeddings), fact history on slots,
and opt-in embeddings / rerank (off by default, no numpy, no network unless switched on).

Everything is local by default: no network, no external service, no credentials.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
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
PREFETCH_CHARS = 900
DEFAULT_SEARCH_LIMIT = 5
MAX_SEARCH_LIMIT = 20
NEAR_DUPE = 0.75
RECENT_USED_BOOST = 0.4
USE_BOOST = 0.05
RECENT_DAYS = 7
USAGE_FLUSH_NOTES = 100
USAGE_FLUSH_SECONDS = 60
KEYWORD_BOOST = 0.5
TRUST_BOOST = 0.2
DEFAULT_TRUST = 0.5
MAX_KEYWORDS = 12
MAX_KEYWORD_CHARS = 40
ORIGINS = ("said", "confirmed", "inferred", "unknown")

DEFAULT_SETTINGS: dict[str, Any] = {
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
_KEYWORD_WORD = re.compile(r"[a-z0-9]{2,}")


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


def _keyword_terms(keyword: str) -> list[str]:
    terms = [w for w in _KEYWORD_WORD.findall(keyword.lower()) if w not in _STOP]
    return terms or [keyword.lower().strip()[:40]]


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
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    try:
        day = datetime.strptime(text[:10], "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError as exc:
        raise ValueError("valid_from must be YYYY-MM-DD or epoch seconds") from exc
    return int(day.timestamp())


def _is_on(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"on", "true", "1", "yes"}


def _load_settings(home: Path) -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    try:
        from hermes_cli.config_backend import read_config_doc_readonly

        data = read_config_doc_readonly(home / "config.yaml") or {}
        node = ((((data.get("plugins") or {}).get("entries") or {})
                 .get("memory-archive") or {}).get("settings") or {})
        if isinstance(node, dict):
            for key in settings:
                if key in node and node[key] is not None:
                    settings[key] = node[key]
    except Exception:  # health: allow BLE001 -- an unreadable config keeps the defaults
        return settings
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
    parsed = urllib.parse.urlparse(url)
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


def _excerpt(body: str, terms: list[str]) -> str:
    text = body or ""
    lowered = text.lower()
    for term in terms:
        pos = lowered.find(term)
        if pos >= 0:
            start = max(0, pos - 40)
            end = min(len(text), pos + len(term) + 100)
            return ("…" if start else "") + text[start:end].replace("\n", " ") + ("…" if end < len(text) else "")
    return text[:140].replace("\n", " ")


def _write_args(args: dict[str, Any]) -> dict[str, Any]:
    """Validate archive_write arguments; returns {"error": ...} or the parsed fields."""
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
    end = bool(args.get("end"))
    if end and not slot:
        return {"error": "end needs a slot"}
    return {"text": text, "title": title, "tags": tags, "slot": slot, "keywords": keywords,
            "trust": trust, "origin": origin, "valid_from": valid_from, "end": end,
            "sha": _digest(text), "new_tokens": _tokens(text)}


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
        self._home = Path(home)
        self._db = self._home / "memories" / "archive.db"
        self._db.parent.mkdir(parents=True, exist_ok=True)
        self._settings = _load_settings(self._home)
        self._embeddings_on = _is_on(self._settings.get("embeddings"))
        self._rerank_on = _is_on(self._settings.get("rerank"))
        with self._lock, self._open() as con:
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
            self._backfill_facts(con)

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

    def _flush_usage(self) -> None:
        """Flush buffered uses/last_used bumps in one small transaction (keeps search <5 ms)."""
        with self._lock:
            if not self._pending_uses:
                return
            pending = dict(self._pending_uses)
            self._pending_uses.clear()
            try:
                with self._open() as con:
                    con.executemany(
                        "UPDATE entries SET last_used = ?, uses = uses + ? WHERE rowid = ?",
                        [(int(time.time()), count, note) for note, count in pending.items()])
            except sqlite3.Error:
                for note, count in pending.items():
                    self._pending_uses[note] = self._pending_uses.get(note, 0) + count
            self._last_flush = time.time()

    def _apply_pending(self, con: sqlite3.Connection, now: int) -> None:
        """Apply buffered uses/last_used bumps inside an existing write transaction."""
        if not self._pending_uses:
            return
        pending = self._pending_uses
        self._pending_uses = {}
        con.executemany("UPDATE entries SET last_used = ?, uses = uses + ? WHERE rowid = ?",
                        [(now, count, note) for note, count in pending.items()])
        self._last_flush = time.time()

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
        key = os.environ.get(key_env) or _dotenv_lookup(self._home, key_env)
        payload = {"model": self._settings.get("embedding_model") or "text-embedding-3-small",
                   "input": (text or "")[:8000]}
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(
            url.rstrip("/") + "/embeddings", data=json.dumps(payload).encode("utf-8"),
            headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=float(self._settings.get("embedding_timeout") or 5.0)) as response:
                data = json.loads(response.read().decode("utf-8"))
            vector = data["data"][0]["embedding"]
            return [float(x) for x in vector] if isinstance(vector, list) else None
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
                    "INSERT OR REPLACE INTO vectors (note, model, dim, vec, updated) VALUES (?, ?, ?, ?, ?)",
                    (note, str(self._settings.get("embedding_model") or "text-embedding-3-small"),
                     len(vector), json.dumps(vector), int(time.time())))
        except sqlite3.Error:
            pass

    def _semantic_scores(self, con: sqlite3.Connection, query: str) -> dict[int, float]:
        if not self._embeddings_on:
            return {}
        query_vector = self._embed(query)
        if not query_vector:
            return {}
        out: dict[int, float] = {}
        threshold = float(self._settings.get("embedding_min_score") or 0.75)
        for note, raw in con.execute("SELECT note, vec FROM vectors").fetchall():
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
        request = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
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

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        hits = self._search(query, limit=PREFETCH_HITS)
        if not isinstance(hits, list) or not hits:
            self._last = None
            return ""
        header = "Archive memory (local notes recalled for this turn):"
        tail = "Call archive_search for more."
        budget = PREFETCH_CHARS - len(header) - 1 - len(tail) - 1
        lines = [header]
        used = 0
        for hit in hits:
            line = f"- [{hit['id']}] {hit['title'] or 'note'}: {hit['snippet']}"
            if used + len(line) + 1 > budget:
                break
            lines.append(line)
            used += len(line) + 1
        if len(lines) == 1:
            self._last = None
            return ""
        lines.append(tail)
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
                                "that should be recallable later. With a slot it writes a versioned "
                                "fact (history kept); end=true closes a slot."),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "The note body."},
                        "title": {"type": "string", "description": "Short title (optional)."},
                        "tags": {"type": "string", "description": "Space-separated tags (optional)."},
                        "slot": {"type": "string", "description": "Stable slot key (e.g. host.root_fs.journaled). Writing the same slot closes the old version and writes a new one."},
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
                "description": "Read one archive memory note in full by id or slot; history=true returns every version of a slotted fact.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer", "description": "Note id (from prefetch or search)."},
                        "slot": {"type": "string", "description": "Slot key instead of an id (optional)."},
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
        history = bool(args.get("history"))
        raw_slot = args.get("slot")
        slot = str(raw_slot).strip().lower()[:120] if raw_slot else ""
        if slot and not re.fullmatch(r"[a-z0-9_.:\-]+", slot):
            return {"error": "slot must be lowercase letters, digits, dots, dashes or underscores"}
        raw_id = args.get("id")
        note_id: int | None = None
        if raw_id is not None:
            if isinstance(raw_id, bool) or not isinstance(raw_id, (int, str)):
                return {"error": "id must be an integer"}
            try:
                note_id = int(raw_id)
            except ValueError:
                return {"error": "id must be an integer"}
        if note_id is None and not slot:
            return {"error": "id must be an integer"}
        with self._lock, self._open() as con:
            if not slot and note_id is not None:
                held = con.execute("SELECT slot FROM slots WHERE note = ? ORDER BY slot LIMIT 1", (note_id,)).fetchone()
                slot = held[0] if held else ""
            if history:
                if not slot:
                    return {"error": "note has no slot history"}
                facts = con.execute(
                    "SELECT version, valid_from, valid_to, trust, origin, title, body, sha, note, created_at "
                    "FROM facts WHERE slot = ? ORDER BY version DESC", (slot,)).fetchall()
                if not facts:
                    return {"error": "no such slot"}
                versions = []
                for version, valid_from, valid_to, trust, origin, title, body, sha, note, created_at in facts:
                    versions.append({
                        "version": version, "valid_from": valid_from, "valid_to": valid_to,
                        "trust": trust, "origin": origin, "title": title,
                        "body": (body or "")[:MAX_GET_CHARS], "sha": sha, "note": note,
                        "created_at": created_at,
                    })
                return {"slot": slot, "versions": versions}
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
            keywords = [r[0] for r in con.execute(
                "SELECT DISTINCT keyword FROM keywords WHERE note = ? ORDER BY keyword", (note_id,))]
            fact = None
            if slot:
                fact = con.execute(
                    "SELECT trust, origin, valid_from FROM facts WHERE slot = ? AND valid_to IS NULL "
                    "ORDER BY version DESC LIMIT 1", (slot,)).fetchone()
        body = row[2]
        out: dict[str, Any] = {"id": row[0], "title": row[1], "tags": row[3], "created_at": row[4],
                               "uses": row[6] + self._pending_uses.get(row[0], 0),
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
            for term in _keyword_terms(keyword):
                con.execute("INSERT OR IGNORE INTO keywords (note, keyword, term) VALUES (?, ?, ?)",
                            (note, keyword, term))

    def _start_fact(self, con: sqlite3.Connection, slot: str, note: int, title: str, body: str,
                    tags: str, sha: str, trust: float | None, origin: str | None,
                    valid_from: int | None, now: int) -> int:
        previous = con.execute(
            "SELECT version, trust, origin FROM facts WHERE slot = ? ORDER BY version DESC LIMIT 1",
            (slot,)).fetchone()
        version = (previous[0] if previous else 0) + 1
        con.execute("UPDATE facts SET valid_to = ? WHERE slot = ? AND valid_to IS NULL", (now, slot))
        con.execute(
            "INSERT INTO facts (slot, version, note, title, body, tags, sha, trust, origin, "
            "valid_from, valid_to, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
            (slot, version, note, title, body, tags, sha,
             trust if trust is not None else (previous[1] if previous else DEFAULT_TRUST),
             origin if origin is not None else (previous[2] if previous else "unknown"),
             valid_from if valid_from is not None else now, now))
        con.execute("INSERT OR REPLACE INTO slots (slot, note) VALUES (?, ?)", (slot, note))
        return version

    def _write(self, args: dict[str, Any]) -> dict[str, Any]:
        parsed = _write_args(args)
        if "error" in parsed:
            return {"error": parsed["error"]}
        text, title = parsed["text"], parsed["title"]
        tags, slot, keywords = parsed["tags"], parsed["slot"], parsed["keywords"]
        trust, origin, valid_from = parsed["trust"], parsed["origin"], parsed["valid_from"]
        end, sha, new_tokens = parsed["end"], parsed["sha"], parsed["new_tokens"]
        now = int(time.time())
        result: dict[str, Any]
        with self._lock, self._open() as con:
            self._apply_pending(con, now)
            if slot:
                held = con.execute("SELECT note FROM slots WHERE slot = ?", (slot,)).fetchone()
                if end:
                    if not held:
                        return {"error": "no active fact for that slot"}
                    note = held[0]
                    con.execute("UPDATE facts SET valid_to = ? WHERE slot = ? AND valid_to IS NULL", (now, slot))
                    con.execute("DELETE FROM slots WHERE slot = ?", (slot,))
                    con.execute("DELETE FROM entries WHERE rowid = ?", (note,))
                    con.execute("DELETE FROM keywords WHERE note = ?", (note,))
                    con.execute("DELETE FROM vectors WHERE note = ?", (note,))
                    return {"ok": True, "slot": slot, "id": note, "ended": True}
                if held:
                    note = held[0]
                    con.execute(
                        "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, last_used = ?, "
                        "uses = uses + 1 WHERE rowid = ?",
                        (title, text, tags, sha, now, note))
                    version = self._start_fact(con, slot, note, title, text, tags, sha,
                                               trust, origin, valid_from, now)
                    if keywords is not None:
                        self._store_keywords(con, note, keywords)
                    result = {"ok": True, "id": note, "replaced": True, "slot": slot, "version": version}
                else:
                    existing = con.execute("SELECT rowid, title FROM entries WHERE sha = ? LIMIT 1", (sha,)).fetchone()
                    if existing:
                        note = existing[0]
                        version = self._start_fact(con, slot, note, title or existing[1] or "",
                                                   text, tags, sha, trust, origin, valid_from, now)
                        if keywords is not None:
                            self._store_keywords(con, note, keywords)
                        result = {"ok": True, "id": note, "duplicate": True, "slot": slot, "version": version}
                    else:
                        result = self._write_new(con, text, title, tags, keywords, sha, new_tokens,
                                                 slot, trust, origin, valid_from, now)
            else:
                existing = con.execute("SELECT rowid FROM entries WHERE sha = ? LIMIT 1", (sha,)).fetchone()
                if existing:
                    note = existing[0]
                    if keywords is not None:
                        self._store_keywords(con, note, keywords)
                    result = {"ok": True, "id": note, "duplicate": True}
                else:
                    result = self._write_new(con, text, title, tags, keywords, sha, new_tokens,
                                             "", trust, origin, valid_from, now)
        if result.get("ok") and result.get("id") is not None:
            self._maybe_embed(int(result["id"]), title, text)
        return result

    def _write_new(self, con: sqlite3.Connection, text: str, title: str, tags: str,
                   keywords: list[str] | None, sha: str, new_tokens: frozenset[str],
                   slot: str, trust: float | None, origin: str | None,
                   valid_from: int | None, now: int) -> dict[str, Any]:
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
                    out: dict[str, Any] = {"ok": True, "id": rowid, "merged": True}
                    if slot:
                        out["version"] = self._start_fact(
                            con, slot, rowid, old_title or title, merged_body, merged_tags,
                            _digest(merged_body), trust, origin, valid_from, now)
                        out["slot"] = slot
                    if keywords is not None:
                        self._store_keywords(con, rowid, keywords)
                    return out
        cursor = con.execute(
            "INSERT INTO entries (title, body, tags, sha, created_at, last_used, uses) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)", (title, text, tags, sha, now, 0, 0))
        note = cursor.lastrowid
        if note is None:
            return {"error": "archive write failed"}
        result: dict[str, Any] = {"ok": True, "id": note, "chars": len(text)}
        if slot:
            result["version"] = self._start_fact(
                con, slot, note, title, text, tags, sha, trust, origin, valid_from, now)
            result["slot"] = slot
        if keywords is not None:
            self._store_keywords(con, note, keywords)
        return result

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
        terms = _terms(query)
        fts = _fts_query(query)
        if not terms or self._db is None or not self._db.exists():
            return {"hits": []} if raw else []
        now = int(time.time())
        try:
            with self._lock, self._open() as con:
                rows = con.execute(
                    "SELECT rowid, title, snippet(entries, 1, '[', ']', '…', 12), tags, created_at, uses, "
                    "last_used, bm25(entries, 2.5, 1.0, 1.5, 0, 0, 0, 0) FROM entries "
                    "WHERE entries MATCH ? ORDER BY rank LIMIT ?",
                    (fts, max(limit * 4, 20))).fetchall()
                candidates: dict[int, list[Any]] = {row[0]: list(row) for row in rows}
                best_base = min((row[7] for row in rows), default=-1.0)
                marks = ",".join("?" for _ in terms)
                keyword_rows = con.execute(
                    f"SELECT note, COUNT(*) FROM keywords WHERE term IN ({marks}) "
                    "GROUP BY note ORDER BY 2 DESC LIMIT 50", terms).fetchall()
                added: set[int] = set()
                for note, matches in keyword_rows:
                    if note in candidates:
                        candidates[note][7] -= KEYWORD_BOOST + 0.05 * (int(matches) - 1)
                        continue
                    base = con.execute(
                        "SELECT rowid, title, body, tags, created_at, uses, last_used FROM entries WHERE rowid = ?",
                        (note,)).fetchone()
                    if not base:
                        continue
                    snippet = _excerpt(base[2], terms)
                    candidates[note] = [base[0], base[1], snippet, base[3], base[4], base[5], base[6],
                                        best_base - KEYWORD_BOOST - 0.05 * (int(matches) - 1)]
                    added.add(note)
                for note, score in self._semantic_scores(con, query).items():
                    if note in candidates:
                        continue
                    base = con.execute(
                        "SELECT rowid, title, body, tags, created_at, uses, last_used FROM entries WHERE rowid = ?",
                        (note,)).fetchone()
                    if not base:
                        continue
                    snippet = _excerpt(base[2], terms)
                    candidates[note] = [base[0], base[1], snippet, base[3], base[4], base[5], base[6],
                                        best_base - 0.25 - score]
                trust_map = dict(con.execute(
                    "SELECT s.note, f.trust FROM slots s JOIN facts f ON f.slot = s.slot AND f.valid_to IS NULL"
                ).fetchall())

                def rank(row: list[Any]) -> float:
                    # BM25 is the base; a note that keeps being useful gets a small lift so
                    # repeatedly recalled knowledge outranks one-off mentions.
                    recency = RECENT_USED_BOOST if row[6] and now - row[6] <= RECENT_DAYS * 86400 else 0.0
                    trust = trust_map.get(row[0], DEFAULT_TRUST)
                    trust_boost = TRUST_BOOST * (trust - DEFAULT_TRUST) if trust > DEFAULT_TRUST else 0.0
                    return row[7] - min(row[5], 10) * USE_BOOST - recency - trust_boost

                rows = sorted(candidates.values(), key=rank)[:limit]
                for row in rows:
                    self._pending_uses[row[0]] = self._pending_uses.get(row[0], 0) + 1
                slot_map = dict(con.execute("SELECT note, slot FROM slots").fetchall())
                fact_map = {note: (trust, origin) for (slot, trust, origin), note in (
                    (r[:3], r[3]) for r in con.execute(
                        "SELECT f.slot, f.trust, f.origin, s.note FROM facts f JOIN slots s ON s.slot = f.slot "
                        "AND f.valid_to IS NULL").fetchall())}
        except sqlite3.Error:
            return {"hits": []} if raw else []
        hits: list[dict[str, Any]] = []
        for row in rows:
            hit: dict[str, Any] = {"id": row[0], "title": row[1], "snippet": row[2], "tags": row[3],
                                   "created_at": row[4],
                                   "uses": row[5] + self._pending_uses.get(row[0], 0)}
            if row[0] in slot_map:
                hit["slot"] = slot_map[row[0]]
            if row[0] in fact_map:
                hit["trust"], hit["origin"] = fact_map[row[0]]
            hits.append(hit)
        hits = self._rerank(query, hits)
        return {"hits": hits} if raw else hits


def _factory() -> ArchiveMemory:
    return ArchiveMemory()


plugin = Plugin()
plugin.memory(_factory)
