"""Bounded, read-only views of the profile's current library and effective Echo facts."""

from __future__ import annotations

import re
import sqlite3
import time
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

from .atlas_bridge import _REPORTS, installed_atlas, library_matches, prefix_query

_LIMIT = 48
_EXCERPT = 1200
_MOMENTS = 512


@contextmanager
def _reader(path: Path):
    # A single snapshot per source. A busy writer or an oversized query must
    # not tie up a dashboard worker, or prevent the other source from loading.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.15)) as db:
        db.row_factory = sqlite3.Row
        deadline = time.monotonic() + 1.5
        db.set_progress_handler(lambda: time.monotonic() > deadline, 20000)
        db.execute("BEGIN")
        yield db


def _moments(db: sqlite3.Connection) -> list[int]:
    # Keep real change instants (including endings), even for multiple changes
    # on the same day. Downsample large histories while preserving both ends.
    rows = db.execute("""
        SELECT valid_from AS t FROM facts WHERE valid_from BETWEEN -62135596800 AND 253402300799
        UNION SELECT valid_to FROM facts WHERE valid_to BETWEEN -62135596800 AND 253402300799
        ORDER BY t
        """)
    moments = []
    stride = 1
    moment = None
    for i, (moment,) in enumerate(rows):
        if i % stride == 0:
            moments.append(moment)
        if len(moments) > _MOMENTS:
            moments = moments[::2]
            stride *= 2
    if moment is not None and moments[-1] != moment:
        if len(moments) == _MOMENTS:
            moments.pop()
        moments.append(moment)
    return moments


def _key(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip()).casefold()


def _terms(query: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"[^\W_]+", query)))[:12]


def _current(db: sqlite3.Connection, query: str):
    terms = _terms(query)
    where, params = "", []
    if query:
        # Manual searches can include short identifiers and stop words. Quote
        # literal prefixes so punctuation cannot become FTS operators.
        matches = ("SELECT note FROM slots WHERE slot=? UNION "
                   "SELECT note FROM keywords WHERE term=?")
        params = [query.lower(), query.lower()]
        if terms:
            matches += " UNION SELECT rowid FROM entries WHERE entries MATCH ?"
            params.append(prefix_query(terms))
        where = f"WHERE e.rowid IN ({matches})"
    # Only read bodies for the visible slice. Keeping the UNION inside one
    # rowid constraint lets FTS5 seek directly to a rare match.
    return db.execute(
        "WITH hits AS (SELECT e.rowid AS note, s.slot,f.version,f.origin, "
        "coalesce(f.valid_from,e.created_at) AS moment "
        "FROM entries e LEFT JOIN slots s ON s.note=e.rowid "
        "LEFT JOIN facts f ON f.slot=s.slot AND f.valid_to IS NULL "
        f"{where} ORDER BY moment DESC,note DESC LIMIT ?) "
        "SELECT h.*, e.title,substr(e.body,1,?) AS body,e.tags FROM hits h "
        "JOIN entries e ON e.rowid=h.note ORDER BY h.moment DESC,h.note DESC",
        (*params, _LIMIT + 1, _EXCERPT + 1))


def _historical(db: sqlite3.Connection, query: str, at: int):
    # Pick the effective version BEFORE filtering content. Backdated revisions
    # can overlap and an older matching version must never win over a correction.
    db.create_function("fold", 1, _key, deterministic=True)
    return db.execute("""
        WITH effective AS (
          SELECT slot,max(version) AS version FROM facts
          WHERE valid_from <= ? AND (valid_to IS NULL OR valid_to > ?) GROUP BY slot
        )
        SELECT note,title,substr(body,1,?) AS body,tags,slot,version,origin,valid_from AS moment
        FROM effective JOIN facts USING(slot,version)
        WHERE ?='' OR instr(fold(slot||' '||coalesce(title,'')||' '||coalesce(body,'')||' '||coalesce(tags,'')),?)
        ORDER BY moment DESC,slot LIMIT ?
        """, (at, at, _EXCERPT + 1, query, _key(query), _LIMIT + 1))


def _topics(value: str) -> list[str]:
    return [word[:64] for word in re.split(r"[,;\s]+", value or "") if word][:16]


def _echo(db: sqlite3.Connection, query: str, at: int | None) -> tuple[list[dict], bool]:
    rows = list(_current(db, query) if at is None else _historical(db, query, at))
    cards = []
    for row in rows[:_LIMIT]:
        slot, version = row["slot"], row["version"]
        topics = _topics(row["tags"])
        if at is None:
            topics.extend(r[0] for r in db.execute(
                "SELECT DISTINCT keyword FROM keywords WHERE note=? LIMIT 12", (row["note"],)))
        text = row["body"] or ""
        cards.append({
            "id": f"fact:{slot}:{version}" if slot else f"note:{row['note']}",
            "source": "echo", "title": row["title"] or slot or text[:64] or "Untitled",
            "excerpt": text[:_EXCERPT], "truncated": len(text) > _EXCERPT, "at": row["moment"],
            "slot": slot, "version": version, "origin": row["origin"],
            "topics": list(dict.fromkeys(topics)),
        })
    return cards, len(rows) > _LIMIT


def _file_rows(db: sqlite3.Connection, query: str):
    select = ("SELECT id,title,source_path,substr(body,1,?) AS excerpt,tags,updated_at "
              "FROM nodes WHERE kind='file' AND source_path!='' ")
    if not query:
        yield from db.execute(select + "ORDER BY updated_at DESC,id LIMIT ?", (_EXCERPT + 1, _LIMIT + len(_REPORTS) + 1))
        return
    # A hit may be many chunks past the start of the indexed file. Keep its
    # matching passage but identify it by the parent, never by a chunk or copy of an Echo note.
    seen = set()
    for path, _, passage in library_matches(db, query, _terms(query.lower()), limit=4 * _LIMIT, match_all=True):
        if path in seen:
            continue
        seen.add(path)
        row = db.execute(select + "AND source_path=? LIMIT 1", (_EXCERPT + 1, path)).fetchone()
        if row:
            yield {**row, "excerpt": passage or row["excerpt"]}


def _atlas(db: sqlite3.Connection, query: str) -> tuple[list[dict], list[dict], bool]:
    by_id: dict[str, dict] = {}
    for row in _file_rows(db, query):
        filename = Path(row["source_path"]).name
        if filename in _REPORTS:
            continue
        excerpt = row["excerpt"] or ""
        by_id[row["id"]] = {
            "id": f"file:{row['id']}", "source": "atlas", "filename": filename,
            "title": row["title"][:160] or filename, "at": int(row["updated_at"]),
            "excerpt": excerpt[:_EXCERPT], "truncated": bool(query) or len(excerpt) > _EXCERPT,
            "topics": _topics(row["tags"]),
        }
        if len(by_id) > _LIMIT:
            break
    more = len(by_id) > _LIMIT
    if more:
        by_id.popitem()
    links = []
    for key, card in by_id.items():
        # Only connect files in this result. Entity names are useful grouping
        # labels, never independent evidence or copies of superseded Echo facts.
        entities = db.execute(
            "SELECT substr(n.title,1,64) FROM edges e JOIN nodes n ON e.dst=n.id "
            "WHERE e.src=? AND e.kind IN ('tagged','mentions') AND n.kind='entity' "
            "ORDER BY e.weight DESC,e.dst LIMIT 24", (key,))
        card["topics"].extend(r[0] for r in entities)
        for dst, in db.execute("SELECT dst FROM edges WHERE src=? AND kind='links_to' LIMIT 128", (key,)):
            if dst in by_id and dst != key:
                links.append({"from": card["id"], "to": by_id[dst]["id"]})
    return list(by_id.values()), links, more


def browse(home: Path, *, query: str, at: int | None, allow_atlas: bool) -> dict:
    archive = home / "memories" / "archive.db"
    query = unicodedata.normalize("NFC", query.strip())
    result = {"entries": [], "links": [], "moments": [], "issues": [], "limited": [], "atlas": False}
    if archive.is_file():
        try:
            with _reader(archive) as db:
                entries, more = _echo(db, query, at)
                result["moments"] = _moments(db)
                result["entries"] = entries
                if more:
                    result["limited"].append("echo")
        except (OSError, sqlite3.Error):
            result["issues"].append("echo")
    atlas = installed_atlas(archive) if allow_atlas and at is None else None
    if atlas:
        try:
            with _reader(atlas) as db:
                entries, links, more = _atlas(db, query)
                result["entries"].extend(entries)
                result["links"] = links
                result["atlas"] = True
                if more:
                    result["limited"].append("atlas")
        except (OSError, sqlite3.Error):
            result["issues"].append("atlas")
    return result
