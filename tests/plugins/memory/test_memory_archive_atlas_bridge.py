"""Eva Echo's optional Memory Atlas prefetch bridge.

When ``memories/atlas.db`` sits beside Echo's archive and the Memory Atlas
plugin is installed, ``prefetch`` appends an "Atlas library recall" section;
without Atlas the block is byte-identical to Echo-only recall.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from plugins.memory import import_provider_module


def _provider(tmp_path):
    module = import_provider_module("memory-archive")
    provider = module.ArchiveMemory()
    provider.initialize("test", hermes_home=str(tmp_path))
    return provider


def _write_atlas(tmp_path):
    """Create the public SQLite tables with current and stale results for the same query."""
    memories = tmp_path / "memories"
    memories.mkdir(parents=True, exist_ok=True)
    plugin_dir = tmp_path / "plugins" / "memory-atlas"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    (plugin_dir / "atlas_core.py").touch()
    with closing(sqlite3.connect(memories / "atlas.db")) as con:
        con.executescript("""
            CREATE TABLE nodes(id TEXT PRIMARY KEY,kind TEXT,title TEXT,body TEXT,source_path TEXT);
            CREATE VIRTUAL TABLE nodes_fts USING fts5(title,body,content='nodes',content_rowid='rowid');
            CREATE TABLE aliases(alias TEXT PRIMARY KEY, node_id TEXT);
            CREATE TABLE edges(src TEXT,dst TEXT,kind TEXT,weight REAL);
            INSERT INTO nodes VALUES
                ('doc','file','Probe Title','Northwind probe snippet text','/library/probe.md'),
                ('part','chunk','Probe Title part 1','Northwind probe snippet text','/library/probe.md'),
                ('expired','note','Obsolete','Northwind probe closure',''),
                ('oldpart','chunk','Obsolete part 1','Northwind probe closure',''),
                ('alias','entity','Entity Node','Northwind probe','');
            INSERT INTO aliases VALUES ('orchard','alias');
            INSERT INTO edges VALUES ('doc','alias','tagged',0.7);
            INSERT INTO nodes_fts(nodes_fts) VALUES ('rebuild');
        """)


def test_prefetch_is_unchanged_without_atlas(tmp_path):
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("probe root filesystem")
    assert "Archive memory" in block and "[1]" in block
    assert "Atlas library recall" not in block


def test_prefetch_appends_atlas_section_when_present(tmp_path):
    _write_atlas(tmp_path)
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("probe root filesystem")
    assert "Archive memory" in block and "[1]" in block
    assert "Atlas library recall" in block
    assert "Probe Title" in block and "probe.md" in block
    # entity nodes are skipped by the bridge
    assert "Entity Node" not in block and "Obsolete" not in block
    assert block.count("probe.md") == 1 and len(block) <= 900
    # the recall status counts the extra lines
    status = provider.recall_status()
    assert status is not None and status.count == 2
    assert "Probe Title" in provider.prefetch("orchard")
    assert not provider.prefetch("totally unrelated")


def test_atlas_bridge_returns_nothing_on_broken_atlas(tmp_path):
    _write_atlas(tmp_path)
    (tmp_path / "memories" / "atlas.db").write_bytes(b"unreadable database")
    provider = _provider(tmp_path)
    provider.handle_tool_call("archive_write", {"title": "Root note",
                                                "text": "The root filesystem was journaled after the fsck."})
    block = provider.prefetch("probe root filesystem")
    assert "Atlas library recall" not in block
    assert "Archive memory" in block


def test_atlas_bridge_noop_for_empty_query(tmp_path):
    _write_atlas(tmp_path)
    provider = _provider(tmp_path)
    block = provider.prefetch("")
    assert block == ""


def test_recall_never_injects_historical_copies_and_honours_the_shared_budget(tmp_path):
    _write_atlas(tmp_path)
    provider = _provider(tmp_path)
    for n in range(3):
        provider.handle_tool_call("archive_write", {"title": "Northwind", "text": f"Launch plan {n}",
                                                    "slot": f"northwind.{n}"})
    block = provider.prefetch("Northwind")
    assert provider.recall_status().count == 3
    assert "Probe Title" not in block
    assert len(block) <= 900


def test_installed_atlas_does_not_affect_another_profile(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    _write_atlas(first)
    assert "Probe Title" in _provider(first).prefetch("probe")
    provider = _provider(second)
    (second / "memories" / "atlas.db").touch()
    assert provider.prefetch("probe") == ""


@pytest.mark.parametrize("config", [
    "plugins:\n  disabled: [memory-atlas]\n",
    "plugins:\n  enabled: [some-other-plugin]\n",
    "plugins:\n  enabled: [memory-atlas]\n  entries:\n    memory-archive:\n      settings:\n        atlas_recall: false\n",
])
def test_disabled_atlas_does_not_read_an_existing_index(tmp_path, config):
    _write_atlas(tmp_path)
    (tmp_path / "config.yaml").write_text(config)
    assert not _provider(tmp_path).prefetch("probe")


def test_atlas_bridge_skips_its_own_eval_report(tmp_path):
    _write_atlas(tmp_path)
    with closing(sqlite3.connect(tmp_path / "memories" / "atlas.db")) as con:
        con.execute("INSERT INTO nodes VALUES ('evalrep','file','Atlas recall eval',"
                    "'Zanzibar quality report','/srv/eva-home/memories/atlas-eval.md')")
        con.execute("INSERT INTO nodes_fts(nodes_fts) VALUES ('rebuild')")
        con.commit()
    provider = _provider(tmp_path)
    assert provider.prefetch("Zanzibar quality report") == ""


@pytest.mark.parametrize("query", ["X", "STRASSE", "Cafe\u0301"])
def test_echo_resolves_explicit_atlas_note_names_even_without_a_body_match(tmp_path, query):
    _write_atlas(tmp_path)
    with closing(sqlite3.connect(tmp_path / "memories" / "atlas.db")) as con:
        con.executescript("""
            CREATE TABLE note_names(id TEXT, kind TEXT, name TEXT, key TEXT);
            INSERT INTO note_names VALUES ('doc','alias','X','x'),
                ('doc','alias','Straße','strasse'),('doc','alias','Café','café');
        """)
    result = _provider(tmp_path).prefetch(query)
    assert result.count("probe.md") == 1 and "Northwind" in result
