"""The bundled memory-archive provider: dedupe, search, get and prefetch contracts."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3] / "plugins" / "memory" / "memory-archive" / "__init__.py"


def _provider(tmp_path):
    spec = importlib.util.spec_from_file_location("memory_archive_test_plugin", PLUGIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    provider = module.ArchiveMemory()
    provider.initialize("test", hermes_home=str(tmp_path))
    return provider


def test_archive_write_search_get_and_dedupe(tmp_path):
    provider = _provider(tmp_path)
    assert [tool["name"] for tool in provider.get_tool_schemas()] == [
        "archive_write", "archive_search", "archive_get"]
    written = json.loads(provider.handle_tool_call(
        "archive_write", {"title": "Root note", "text": "The root filesystem was journaled with log after the fsck."}))
    assert written["ok"] and written["id"] == 1
    duplicate = json.loads(provider.handle_tool_call(
        "archive_write", {"text": "The root filesystem was journaled with log after the fsck."}))
    assert duplicate.get("duplicate") and duplicate["id"] == 1
    near = json.loads(provider.handle_tool_call(
        "archive_write", {"text": "The root filesystem was journaled with log after the fsck indeed.",
                          "title": "again"}))
    assert near.get("merged") and near["id"] == 1
    hits = json.loads(provider.handle_tool_call("archive_search", {"query": "root filesystem journaling"}))["hits"]
    assert hits and hits[0]["id"] == 1 and hits[0]["title"] == "Root note"
    got = json.loads(provider.handle_tool_call("archive_get", {"id": 1}))
    assert got["body"].startswith("The root filesystem")
    assert json.loads(provider.handle_tool_call("archive_get", {"id": 99})) == {"error": "no such note"}
    recall = provider.prefetch("what happened to the root filesystem?")
    assert "Archive memory" in recall and "[1]" in recall
    assert provider.prefetch("zzqq") == ""


def test_slot_key_replaces_instead_of_adding(tmp_path):
    provider = _provider(tmp_path)
    first = json.loads(provider.handle_tool_call(
        "archive_write", {"slot": "host.root_fs.journaled", "title": "Root fs",
                          "text": "Root filesystem journaled on Jan 1."}))
    assert first["ok"] and not first.get("replaced")
    second = json.loads(provider.handle_tool_call(
        "archive_write", {"slot": "host.root_fs.journaled", "title": "Root fs",
                          "text": "Root filesystem journaled with WAPBL (log) on Jan 1 after fsck."}))
    assert second["ok"] and second.get("replaced") and second["id"] == first["id"]
    got = json.loads(provider.handle_tool_call("archive_get", {"id": first["id"]}))
    assert "WAPBL" in got["body"] and got.get("slot") == "host.root_fs.journaled"
    bad = json.loads(provider.handle_tool_call("archive_write", {"slot": "Not A Slot", "text": "x"}))
    assert "error" in bad
