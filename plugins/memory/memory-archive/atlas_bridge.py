"""Read a small set of library excerpts from the active profile's optional Atlas.

Echo owns current facts. Its automatic recall must never replay a stale copy of
an Echo note indexed by Atlas. Read the local FTS index and entity links directly
so prefetch does not start a plugin, rebuild vectors, or write the user's query.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from .archive_recall import PREFETCH_CHARS, PREFETCH_HITS, fts_query, terms_for

_HEADER = "Atlas library recall (files + graph):"
_REPORTS = {".distill-state.json", "archive-curator.md", "archive-inbox.jsonl",
            "memory-eval.md", "memory-eval-history.jsonl", "atlas-eval.md"}


def _matches(con: sqlite3.Connection, query: str, terms: list[str]):
    # Prefer a matching passage over the first few words of a long document.
    yield from con.execute(
        "SELECT n.source_path, n.title, snippet(nodes_fts,1,'','','…',28) "
        "FROM nodes_fts JOIN nodes n ON n.rowid=nodes_fts.rowid "
        "WHERE nodes_fts MATCH ? AND n.kind IN ('file','chunk') AND n.source_path!='' "
        "ORDER BY bm25(nodes_fts,10.0,1.0),n.id LIMIT 30", (fts_query(terms),))
    # A tag or merged alias can refer to a file without appearing in its body.
    aliases = [query.strip().lower(), *terms]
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
    if not terms or limit <= 0 or budget <= len(_HEADER):
        return "", 0
    atlas_db = archive_db.with_name("atlas.db")
    plugin = archive_db.parent.parent / "plugins" / "memory-atlas" / "atlas_core.py"
    if not plugin.is_file() or not atlas_db.is_file():
        return "", 0
    lines = [_HEADER]
    seen: set[str] = set()
    remaining = budget - len(_HEADER)
    try:
        with closing(sqlite3.connect(atlas_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.05)) as con:
            con.execute("BEGIN")
            for source, title, excerpt in _matches(con, query, terms):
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
