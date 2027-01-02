"""Read a small set of library excerpts from the active profile's optional Atlas.

Echo owns current facts. Its automatic recall must never replay a stale copy of
an Echo note indexed by Atlas. Read the local FTS index and entity links directly
so prefetch does not start a plugin, rebuild vectors, or write the user's query.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

from .archive_recall import PREFETCH_CHARS, PREFETCH_HITS, fts_query, terms_for

_HEADER = "Atlas library recall (files + graph):"
_REPORTS = {".distill-state.json", "archive-curator.md", "archive-inbox.jsonl",
            "memory-eval.md", "memory-eval-history.jsonl", "atlas-eval.md"}


def installed_atlas(archive_db: Path) -> Path | None:
    atlas_db = archive_db.with_name("atlas.db")
    plugin = archive_db.parent.parent / "plugins" / "memory-atlas" / "atlas_core.py"
    return atlas_db if plugin.is_file() and atlas_db.is_file() else None


def prefix_query(terms: list[str]) -> str:
    """Search literal word prefixes for each term supplied by the browser."""
    return " AND ".join(f'"{term}"*' for term in terms)


def library_matches(con: sqlite3.Connection, query: str, terms: list[str], *,
                    limit: int = 30, match_all: bool = False):
    # Atlas 0.2 stores vault names independently of document text. Use its exact
    # lookup key even for single letters and stop words, never a fuzzy alias.
    if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='note_names'").fetchone():
        key = unicodedata.normalize("NFC", query.strip()).casefold()
        yield from con.execute(
            "SELECT DISTINCT n.source_path,n.title,substr(n.body,1,240) FROM note_names a "
            "JOIN nodes n ON n.id=a.id WHERE a.key=? AND n.kind='file' AND n.source_path!='' "
            "ORDER BY n.source_path LIMIT ?", (key, limit))
    if not terms:
        return
    match = prefix_query(terms) if match_all else fts_query(terms)
    # Prefer a matching passage over the first few words of a long document.
    yield from con.execute(
        "SELECT n.source_path, n.title, snippet(nodes_fts,1,'','','…',28) "
        "FROM nodes_fts JOIN nodes n ON n.rowid=nodes_fts.rowid "
        "WHERE nodes_fts MATCH ? AND n.kind IN ('file','chunk') AND n.source_path!='' "
        "ORDER BY bm25(nodes_fts,10.0,1.0),n.id LIMIT ?", (match, limit))
    # A tag or merged alias can refer to a file without appearing in its body.
    aliases = [query.strip().lower()] if match_all else [query.strip().lower(), *terms]
    marks = ",".join("?" for _ in aliases)
    yield from con.execute(
        "SELECT n.source_path,n.title,substr(n.body,1,240) FROM aliases a "
        "JOIN edges e ON a.node_id=e.dst JOIN nodes n ON e.src=n.id "
        f"WHERE a.alias IN ({marks}) AND e.kind IN ('mentions','tagged') "
        "AND n.kind IN ('file','chunk') AND n.source_path!='' ORDER BY e.weight DESC,n.id LIMIT 20",
        aliases)


def atlas_block(query: str, *, archive_db: Path, limit: int = PREFETCH_HITS,
                budget: int = PREFETCH_CHARS) -> tuple[str, int]:
    """Return profile-local excerpts, including the header in the shared character budget."""
    terms = terms_for(query)
    if not (query or "").strip() or limit <= 0 or budget <= len(_HEADER):
        return "", 0
    atlas_db = installed_atlas(archive_db)
    if atlas_db is None:
        return "", 0
    lines = [_HEADER]
    seen: set[str] = set()
    remaining = budget - len(_HEADER)
    try:
        with closing(sqlite3.connect(atlas_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.05)) as con:
            con.execute("BEGIN")
            for source, title, excerpt in library_matches(con, query, terms):
                if source in seen or Path(source).name in _REPORTS:
                    continue
                label = " ".join(str(title or "untitled").split())[:80]
                filename = " ".join(Path(source).name.split())[:80]
                prefix = f"- {label} ({filename}): "
                snippet = " ".join(str(excerpt or "").split())[:200]
                space = remaining - len(prefix) - 1
                if not snippet or space < min(40, len(snippet)):
                    continue
                line = prefix + snippet[:space]
                lines.append(line)
                seen.add(source)
                remaining -= len(line) + 1
                if len(seen) >= limit:
                    break
    except (OSError, sqlite3.Error):
        return "", 0
    return ("\n".join(lines), len(seen)) if seen else ("", 0)
