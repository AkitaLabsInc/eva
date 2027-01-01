"""Eva Echo's optional Memory Atlas prefetch bridge.

When ``memories/atlas.db`` sits beside Echo's archive and the Memory Atlas
plugin is installed, ``prefetch`` appends an "Atlas library recall" section;
without Atlas the block is byte-identical to Echo-only recall.
"""
from __future__ import annotations

import json

from plugins.memory import import_provider_module


def _provider(tmp_path):
    module = import_provider_module("memory-archive")
    provider = module.ArchiveMemory()
    provider.initialize("test", hermes_home=str(tmp_path))
    return provider


def _write_fake_atlas(tmp_path, *, titles=("Atlas Note",)):
    """A minimal memories/atlas.db plus a fake atlas_core the bridge can load."""
    memories = tmp_path / "memories"
    memories.mkdir(parents=True, exist_ok=True)
    (memories / "atlas.db").write_bytes(b"")
    plugin_dir = tmp_path / "plugins" / "memory-atlas"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "atlas_core.py").write_text(
        "from pathlib import Path\n"
        "class AtlasStore:\n"
        "    def __init__(self, db_path):\n"
        "        self.db_path = Path(db_path)\n"
        "    def close(self):\n"
        "        pass\n"
        "def search(store, query, limit=10):\n"
        "    return {'results': [\n"
        "        {'title': 'Probe Title', 'kind': 'note', 'snippet': 'Probe snippet text',\n"
        "         'source_path': '/library/probe.md'},\n"
        "        {'title': 'Entity Node', 'kind': 'entity', 'snippet': 'x', 'source_path': ''},\n"
        "    ]}\n",
        encoding="utf-8",
    )


def _reset_bridge_cache():
    import importlib
    bridge = importlib.import_module("plugins.memory.memory-archive.atlas_bridge")
    bridge._CORE = None
    bridge._CORE_TRIED.clear()
    return bridge


def test_prefetch_is_unchanged_without_atlas(tmp_path):
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("what happened to the root filesystem?")
    assert "Archive memory" in block and "[1]" in block
    assert "Atlas library recall" not in block


def test_prefetch_appends_atlas_section_when_present(tmp_path):
    _write_fake_atlas(tmp_path)
    _reset_bridge_cache()
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("what happened to the root filesystem?")
    assert "Archive memory" in block and "[1]" in block
    assert "Atlas library recall" in block
    assert "Probe Title" in block and "probe.md" in block
    # entity nodes are skipped by the bridge
    assert "Entity Node" not in block
    # the recall status counts the extra lines
    status = provider.recall_status()
    assert status is not None and status.count >= 2


def test_atlas_bridge_returns_nothing_on_broken_atlas(tmp_path):
    _write_fake_atlas(tmp_path)
    (tmp_path / "plugins" / "memory-atlas" / "atlas_core.py").write_text("raise ImportError('broken')\n")
    _reset_bridge_cache()
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("what happened to the root filesystem?")
    assert "Atlas library recall" not in block
    assert "Archive memory" in block


def test_atlas_bridge_noop_for_empty_query(tmp_path):
    _write_fake_atlas(tmp_path)
    _reset_bridge_cache()
    provider = _provider(tmp_path)
    block = provider.prefetch("")
    assert block == ""
