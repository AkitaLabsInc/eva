"""Local recall and card packing shared by the provider and the offline EvaOS evaluation."""
from __future__ import annotations

import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, NamedTuple

try:
    from hermes_constants import get_hermes_home as script_home
except ModuleNotFoundError as exc:
    if exc.name != "hermes_constants":
        raise

    def script_home() -> Path:
        """Copied EvaOS jobs can run with just this file and the standard library."""
        raw = os.environ.get("HERMES_HOME", "").strip() or os.environ.get("EVA_HOME", "").strip()
        if raw:
            return Path(os.path.expanduser(os.path.expandvars(raw)))
        suffix = os.environ.get("HERMES_DATA_DIR_SUFFIX", "")
        current = Path.home() / (".eva" + suffix)
        old = Path.home() / (".hermes" + suffix)
        return old if old.is_dir() and not current.is_dir() else current


PREFETCH_HITS = 3
PREFETCH_CHARS = 900
DEFAULT_SEARCH_LIMIT = 5
MAX_SEARCH_LIMIT = 20
RECENT_USED_BOOST = 0.4
USE_BOOST = 0.05
RECENT_DAYS = 7
KEYWORD_BOOST = 0.5
TRUST_BOOST = 0.2
DEFAULT_TRUST = 0.5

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

_WORD = re.compile(r"\w[\w.+-]+")
_KEYWORD_WORD = re.compile(r"[^\W_]{2,}")


def keyword_terms(keyword: str) -> list[str]:
    terms = [w for w in _KEYWORD_WORD.findall(keyword.lower()) if w not in _STOP]
    return terms or [keyword.lower().strip()[:40]]


def terms_for(text: str, limit: int = 12) -> list[str]:
    words: list[str] = []
    for word in _WORD.findall((text or "").lower()):
        word = word.strip("._+-")
        if len(word) < 2 or word in _STOP or word in words:
            continue
        words.append(word[:64])
        if len(words) >= limit:
            break
    return words


def fts_query(terms: list[str]) -> str:
    return " OR ".join(f'"{term}"' for term in terms)


# Numbers, negation and short identifiers such as UK and US carry meaning even when stopwords match.
_CODES = re.compile(r"\b[A-Z]{2,5}\b")
_SIGNALS = re.compile(r"[+-]?\d+(?:[.:/-]\d+)*|\b(?:no|not|never|without)\b|n['’]t\b")


class NoteTokens(NamedTuple):
    words: frozenset[str]
    signals: tuple[str, ...]


def tokens_for(text: str) -> NoteTokens:
    lowered = (text or "").lower()
    words = (word.strip("._+-") for word in _WORD.findall(lowered))
    return NoteTokens(frozenset(word for word in words if len(word) > 2 and word not in _STOP),
                      tuple(_SIGNALS.findall(lowered) + _CODES.findall(text)))


def similarity(left: NoteTokens, right: NoteTokens) -> float:
    if left.signals != right.signals or not left.words or not right.words:
        return 0.0
    return len(left.words & right.words) / len(left.words | right.words)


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


def _slot_info(con: sqlite3.Connection, ids: list[int]) -> dict[int, tuple]:
    # Only consult metadata for matches. An optional semantic search can yield
    # more than SQLite's traditional 999 bound parameters.
    info = {}
    for start in range(0, len(ids), 500):
        batch = ids[start:start + 500]
        marks = ",".join("?" for _ in batch)
        for note, slot, trust, origin in con.execute(
            "SELECT s.note, s.slot, f.trust, f.origin FROM slots s "
            "LEFT JOIN facts f ON f.slot = s.slot AND f.valid_to IS NULL "
            f"WHERE s.note IN ({marks})", batch
        ):
            info[note] = (slot, trust, origin)
    return info


def _extra_matches(con: sqlite3.Connection, terms: list[str], candidates: dict[int, list],
                   semantic: dict[int, float], best: float, legacy: bool) -> None:
    scores: dict[int, float] = {}
    if not legacy:
        # Use the same tokenization as keyword writes, including compound terms like go-live.
        aliases = sorted({part for term in terms for part in keyword_terms(term)})
        marks = ",".join("?" for _ in aliases)
        for note, count in con.execute(
            f"SELECT note, COUNT(*) FROM keywords WHERE term IN ({marks}) "
            "GROUP BY note ORDER BY 2 DESC LIMIT 50", aliases
        ):
            boost = KEYWORD_BOOST + 0.05 * (count - 1)
            if note in candidates:
                candidates[note][7] -= boost
            else:
                scores[note] = best - boost
    for note, similarity in semantic.items():
        if note not in candidates:
            scores.setdefault(note, best - 0.25 - similarity)
    for note, score in scores.items():
        row = con.execute(
            "SELECT rowid, title, body, tags, created_at, uses, last_used FROM entries WHERE rowid = ?",
            (note,)).fetchone()
        if row:
            candidates[note] = [row[0], row[1], _excerpt(row[2], terms), *row[3:], score]


def ranked(con: sqlite3.Connection, terms: list[str], limit: int, *,
           semantic: dict[int, float] | None = None, legacy: bool = False) -> list[dict[str, Any]]:
    """Rank a single read snapshot, including aliases and current fact metadata."""
    if not terms:
        return []
    rows = con.execute(
        "SELECT rowid, title, snippet(entries, 1, '[', ']', '…', 12), tags, created_at, uses, "
        "last_used, rank FROM entries WHERE entries MATCH ? AND rank MATCH 'bm25(2.5, 1.0, 1.5)' "
        "ORDER BY rank LIMIT ?", (fts_query(terms), max(limit * 4, 20))).fetchall()
    candidates = {row[0]: list(row) for row in rows}
    _extra_matches(con, terms, candidates, semantic or {}, rows[0][7] if rows else -1.0, legacy)
    facts = {} if legacy else _slot_info(con, list(candidates))
    now = int(time.time())

    def rank(row: list) -> float:
        recency = RECENT_USED_BOOST if row[6] and now - row[6] <= RECENT_DAYS * 86400 else 0.0
        trust = facts[row[0]][1] if row[0] in facts else None
        trust_boost = TRUST_BOOST * max(0, (trust or DEFAULT_TRUST) - DEFAULT_TRUST)
        return row[7] - min(row[5], 10) * USE_BOOST - recency - trust_boost

    hits = []
    for row in sorted(candidates.values(), key=rank)[:limit]:
        hit = {"id": row[0], "title": row[1], "snippet": row[2], "tags": row[3],
               "created_at": row[4], "uses": row[5]}
        if row[0] in facts:
            slot, trust, origin = facts[row[0]]
            hit["slot"] = slot
            if trust is not None:
                hit.update(trust=trust, origin=origin)
        hits.append(hit)
    return hits


def pack_cards(hits: list[dict[str, Any]]) -> tuple[str, int]:
    """Return the exact context block and how many of the leading results fit."""
    header = "Archive memory (local notes recalled for this turn):"
    tail = "Call archive_search for more."
    budget = PREFETCH_CHARS - len(header) - len(tail) - 1
    lines = []
    for hit in hits[:PREFETCH_HITS]:
        line = f"- [{hit['id']}] {hit['title'] or 'note'}: {hit['snippet']}"
        if len(line) + 1 > budget:
            break
        lines.append(line)
        budget -= len(line) + 1
    if not lines:
        return "", 0
    return "\n".join([header, *lines, tail]), len(lines)
