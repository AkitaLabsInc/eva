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


def test_slot_fact_history_trust_and_end(tmp_path):
    provider = _provider(tmp_path)
    first = json.loads(provider.handle_tool_call(
        "archive_write", {"slot": "host.root_fs.journaled", "title": "Root fs journaling state",
                          "text": "Root filesystem journaling was off (unlogged).", "trust": 0.4,
                          "origin": "said", "valid_from": "2026-12-30",
                          "keywords": ["journaling", "wapbl"]}))
    assert first["ok"] and first["version"] == 1
    second = json.loads(provider.handle_tool_call(
        "archive_write", {"slot": "host.root_fs.journaled", "title": "Root fs journaling state",
                          "text": "Root filesystem is mounted with WAPBL journaling (log), wapbl version 0x1.",
                          "trust": 0.95, "origin": "confirmed", "valid_from": "2027-01-01"}))
    assert second["replaced"] and second["version"] == 2 and second["id"] == first["id"]
    got = json.loads(provider.handle_tool_call("archive_get", {"id": first["id"]}))
    assert got["slot"] == "host.root_fs.journaled"
    assert got["trust"] == 0.95 and got["origin"] == "confirmed"
    assert "WAPBL" in got["body"]
    history = json.loads(provider.handle_tool_call(
        "archive_get", {"slot": "host.root_fs.journaled", "history": True}))
    assert [version["version"] for version in history["versions"]] == [2, 1]
    assert history["versions"][1]["trust"] == 0.4
    assert history["versions"][1]["valid_to"] is not None
    assert history["versions"][0]["valid_to"] is None
    ended = json.loads(provider.handle_tool_call(
        "archive_write", {"slot": "host.root_fs.journaled", "text": "closed", "end": True}))
    assert ended["ended"] and ended["id"] == first["id"]
    assert json.loads(provider.handle_tool_call(
        "archive_search", {"query": "wapbl journaling"}))["hits"] == []
    after = json.loads(provider.handle_tool_call(
        "archive_get", {"slot": "host.root_fs.journaled", "history": True}))
    assert after["versions"][0]["valid_to"] is not None


def test_keywords_recall_without_matching_words(tmp_path):
    provider = _provider(tmp_path)
    written = json.loads(provider.handle_tool_call(
        "archive_write", {"title": "Body monitor mechanics",
                          "text": "The body sampler writes state to body/state.json every two minutes.",
                          "keywords": ["liveness", "heartbeat"]}))
    assert written["ok"]
    hits = json.loads(provider.handle_tool_call(
        "archive_search", {"query": "host liveness check"}))["hits"]
    assert hits and hits[0]["id"] == written["id"]
    got = json.loads(provider.handle_tool_call("archive_get", {"id": written["id"]}))
    assert got["keywords"] == ["heartbeat", "liveness"]
    too_many = json.loads(provider.handle_tool_call(
        "archive_write", {"text": "x" * 50, "keywords": [f"k{i}" for i in range(13)]}))
    assert "error" in too_many
    too_long = json.loads(provider.handle_tool_call(
        "archive_write", {"text": "y" * 50, "keywords": ["k" * 41]}))
    assert "error" in too_long


def test_prefetch_stays_within_budget(tmp_path):
    provider = _provider(tmp_path)
    for index in range(3):
        provider.handle_tool_call(
            "archive_write", {"title": "W" * 100 + str(index),
                              "text": " ".join(["calibration"] * 200) + f" note {index}"})
    block = provider.prefetch("calibration note")
    assert len(block) <= 900
    assert block.endswith("Call archive_search for more.")
    assert provider._embeddings_on is False and provider._rerank_on is False
