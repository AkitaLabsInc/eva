"""Optional Memory Atlas bridge for Eva Echo prefetch.

When the Memory Atlas plugin is installed and its ``memories/atlas.db`` sits
beside Echo's ``archive.db``, Echo's prefetch block gets a short Atlas section
(library files + graph neighbours).  Absent Atlas, this is a no-op — Echo
keeps working exactly as before.
"""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path
from typing import Any

_CORE = None
_CORE_TRIED: set[str] = set()


def _candidate_core_paths(archive_db: Path) -> list[Path]:
    home = archive_db.parent.parent
    out = [
        home / "plugins" / "memory-atlas" / "atlas_core.py",
        home / "skills" / "memory-atlas" / "atlas_core.py",
    ]
    # any other profile's plugin dir, and the eva-market checkout on this host
    for base in (home / "plugins", Path("/srv/eva-market/plugins")):
        try:
            if base.is_dir():
                for sub in base.iterdir():
                    if sub.name in ("memory-atlas",):
                        out.append(sub / "atlas_core.py")
        except OSError:
            continue
    return out


def load_core(archive_db: Path):
    """Load atlas_core.py from the installed plugin without importing the plugin SDK."""
    global _CORE
    if _CORE is not None:
        return _CORE
    for path in _candidate_core_paths(archive_db):
        key = str(path)
        if key in _CORE_TRIED or not path.is_file():
            continue
        _CORE_TRIED.add(key)
        try:
            name = "eva_memory_atlas_bridge_core"
            spec = importlib.util.spec_from_file_location(name, path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            _CORE = module
            return module
        except Exception:  # health: allow BLE001 -- a broken Atlas module is skipped
            continue
    return None


def atlas_block(query: str, *, archive_db: Path, limit: int = 3) -> tuple[str, int]:
    """Return (context lines, count) from the Atlas for this query, or ("", 0)."""
    atlas_db = archive_db.parent / "atlas.db"
    if not query or not atlas_db.is_file():
        return "", 0
    core = load_core(archive_db)
    if core is None:
        return "", 0
    try:
        store = core.AtlasStore(atlas_db)
        try:
            result = core.search(store, query, limit=max(limit * 2, 6))
        finally:
            store.close()
    except Exception:  # health: allow BLE001 -- an Atlas query failure returns no lines
        return "", 0
    lines: list[str] = []
    for hit in result.get("results", []):
        if hit.get("kind") == "entity":
            continue
        snippet = " ".join(str(hit.get("snippet") or "").split())[:200]
        source = hit.get("source_path") or ""
        where = f" ({Path(source).name})" if source else ""
        lines.append(f"- {hit.get('title', 'untitled')}{where}: {snippet}")
        if len(lines) >= limit:
            break
    if not lines:
        return "", 0
    return "\n".join(lines), len(lines)
