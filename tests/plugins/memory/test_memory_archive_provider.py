"""The bundled memory-archive provider: dedupe, search, get and prefetch contracts."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing

from plugins.memory import import_provider_module


def _provider(tmp_path):
    module = import_provider_module("memory-archive")
    provider = module.ArchiveMemory()
    provider.initialize("test", hermes_home=str(tmp_path))
    return provider


def _call(provider, action, **kwargs):
    return json.loads(provider.handle_tool_call("archive_" + action, kwargs))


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


def test_equal_values_are_independent_across_slots_and_notes(tmp_path):
    provider = _provider(tmp_path)
    text = "The launch team booked the downtown conference room for Friday."
    _call(provider, "write", text=text, slot="pilot.date", keywords=["preview"])
    public = _call(provider, "write", text=text, slot="public.date", keywords=["release"])
    note = _call(provider, "write", text=text + " Confirmed.", keywords=["minutes"])
    _call(provider, "write", text="Moved to Monday", slot="pilot.date")
    _call(provider, "write", text="closed", end=True, slot="pilot.date")
    assert _call(provider, "get", slot="public.date")["body"] == text
    assert _call(provider, "get", id=note["id"])["body"] == text + " Confirmed."
    assert _call(provider, "search", query="release")["hits"][0]["id"] == public["id"]
    assert not provider.prefetch("preview")


def test_curator_keeps_independent_facts_after_plans_converge(tmp_path):
    provider = _provider(tmp_path)
    for key, text in (("pilot", "Monday"), ("public", "Tuesday"), ("internal", "Wednesday")):
        _call(provider, "write", slot=key, text=text)
        _call(provider, "write", slot=key, text="The team will meet in the downtown hotel lobby on Friday"
              + ("!" if key == "internal" else "."), keywords=[key])
    curator = import_provider_module("memory-archive", "curator")
    curator.run(tmp_path)
    for key in ("pilot", "public", "internal"):
        current = _call(provider, "get", slot=key)
        assert current["keywords"] == [key]
        assert current["body"] == _call(provider, "get", slot=key, history=True)["versions"][0]["body"]


def test_upgrade_splits_legacy_slots_and_recovers_missing_active_snapshot(tmp_path):
    db = tmp_path / "memories" / "archive.db"
    db.parent.mkdir()
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript("""
            CREATE VIRTUAL TABLE entries USING fts5(title, body, tags, sha UNINDEXED,
                created_at UNINDEXED, last_used UNINDEXED, uses UNINDEXED, tokenize='porter unicode61');
            CREATE TABLE slots (slot TEXT PRIMARY KEY, note INTEGER NOT NULL);
            INSERT INTO entries VALUES ('Pilot', 'Monday', '', 'a', 1, 0, 0);
            INSERT INTO slots VALUES ('pilot', 1), ('public', 1), ('internal', 2), ('missing', 3);
            CREATE TABLE facts (slot TEXT, version INTEGER, note INTEGER, title TEXT, body TEXT,
                tags TEXT, sha TEXT, trust REAL, origin TEXT, valid_from INTEGER, valid_to INTEGER,
                created_at INTEGER, PRIMARY KEY (slot, version));
            INSERT INTO facts VALUES ('public', 1, 1, 'Public', 'Friday', '', 'b', 0.9, 'said', 1, NULL, 1),
                ('internal', 1, 2, 'Internal', 'Sunday', '', 'c', 0.6, 'inferred', 1, NULL, 1);
        """)
    provider = _provider(tmp_path)
    assert "error" in _call(provider, "get", slot="missing")
    _call(provider, "write", slot="missing", text="Thursday")
    assert _call(provider, "get", slot="missing")["body"] == "Thursday"
    pilot = _call(provider, "get", slot="pilot")
    public = _call(provider, "get", slot="public")
    assert (pilot["body"], public["body"]) == ("Monday", "Friday")
    assert pilot["id"] != public["id"]
    _call(provider, "write", slot="pilot", text="closed", end=True)
    reopened = _provider(tmp_path)
    assert _call(reopened, "get", slot="public")["id"] == public["id"]
    assert _call(reopened, "get", slot="internal")["body"] == "Sunday"
    assert _call(reopened, "search", query="Sunday")["hits"][0]["origin"] == "inferred"
    assert len(_call(reopened, "get", slot="public", history=True)["versions"]) == 1


def test_as_of_obeys_effective_dates_and_closed_history(tmp_path):
    provider = _provider(tmp_path)
    _call(provider, "write", slot="launch", text="Friday", origin="said", valid_from="2025-04-01")
    _call(provider, "write", slot="launch", text="Monday", origin="confirmed", valid_from="2025-04-15")
    history = _call(provider, "get", slot="launch", history=True)["versions"]
    assert history[1]["valid_to"] == history[0]["valid_from"]
    _call(provider, "write", slot="launch", text="closed", end=True)
    before = _call(provider, "get", slot="launch", as_of="2025-04-14")
    assert (before["body"], before["origin"], before["version"]) == ("Friday", "said", 1)
    assert _call(provider, "get", slot="launch", as_of="2025-04-15")["body"] == "Monday"
    assert "error" in _call(provider, "get", slot="launch", as_of="2025-03-31")
    assert "error" in _call(provider, "get", slot="launch", as_of="2025-04-15junk")
    assert not provider.prefetch("Friday Monday")


def test_embedding_from_replaced_fact_never_matches_new_text(tmp_path, monkeypatch):
    provider = _provider(tmp_path)
    provider._embeddings_on = True
    monkeypatch.setattr(provider, "_embed", lambda text: None if text == "Violet" else [1.0, 0.0])
    _call(provider, "write", slot="paint", text="Turquoise")
    assert "Turquoise" in provider.prefetch("ocean")
    _call(provider, "write", slot="paint", text="Violet")
    assert not provider.prefetch("ocean")
    assert "Violet" in provider.prefetch("violet")


def test_search_accepts_unicode_terms_and_keyword_aliases(tmp_path):
    provider = _provider(tmp_path)
    fact = _call(provider, "write", slot="office", text="東京支店 営業時間", keywords=["ساعات"])
    for query in ("東京支店", "ساعات"):
        hit = _call(provider, "search", query=query)["hits"][0]
        assert (hit["id"], hit["slot"]) == (fact["id"], "office")


def test_eval_counts_misses_and_only_cards_that_fit(tmp_path, monkeypatch, capsys):
    provider = _provider(tmp_path)
    for label in ("Alpha", "Beta", "Gamma"):
        _call(provider, "write", slot=label.lower(), title=label.ljust(119, "x"),
              text="rendezvous " + (label * 80))
    shown = provider.prefetch("rendezvous")
    assert "Alpha" in shown and "Gamma" not in shown
    questions = [{"q": "rendezvous", "expect_title": "Alpha"},
                 {"q": "rendezvous", "expect_title": "Gamma"},
                 {"q": "absent", "expect_title": "Missing"}]
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "memory_eval_set.json").write_text(json.dumps({"questions": questions}))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    evaluator = import_provider_module("memory-archive", "eval")
    assert evaluator.main(["--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["search_at5"] == 2
    assert result["prefetch_at3"] == 1
    assert result["mrr"] == round((1 + 1 / 3 + 0) / 3, 4)


def test_numeric_and_negative_changes_survive_write_and_curation(tmp_path):
    provider = _provider(tmp_path)
    notes = [
        "The product launch moved to July 12 in the Oak room.",
        "The product launch moved to July 19 in the Oak room.",
        "Do not accept package shipments at the west office.",
        "Do accept package shipments at the west office.",
    ]
    ids = [_call(provider, "write", text=text)["id"] for text in notes]
    import_provider_module("memory-archive", "curator").run(tmp_path)
    assert [_call(provider, "get", id=note)["body"] for note in ids] == notes


def test_ending_a_slot_does_not_recycle_its_id(tmp_path):
    provider = _provider(tmp_path)
    first = _call(provider, "write", slot="destination", text="Boston")
    _call(provider, "write", slot="destination", text="closed", end=True)
    _call(provider, "write", slot="destination", text="Toronto")
    assert "error" in _call(provider, "get", id=first["id"])
    assert _call(provider, "get", slot="destination")["body"] == "Toronto"


def test_text_false_does_not_close_a_slot_and_invalid_dates_do_not_replace_it(tmp_path):
    provider = _provider(tmp_path)
    _call(provider, "write", slot="route", text="London")
    result = _call(provider, "write", slot="route", text="Paris", end="false")
    assert result["replaced"]
    for day in (2 ** 65, "2025-02-29", "2025-03-02invalid"):
        assert "error" in _call(provider, "write", slot="route", text="Rome", valid_from=day)
    assert _call(provider, "get", slot="route", history="false")["body"] == "Paris"


def test_long_slot_never_silently_overwrites_or_reads_a_different_fact(tmp_path):
    provider = _provider(tmp_path)
    key = "a" * 120
    _call(provider, "write", slot=key, text="Original plan")
    assert "error" in _call(provider, "write", slot=key + "2", text="Another plan")
    assert "error" in _call(provider, "get", slot=key + "2")
    assert _call(provider, "get", slot=key)["body"] == "Original plan"


def test_short_and_compound_keyword_recall(tmp_path):
    provider = _provider(tmp_path)
    note = _call(provider, "write", title="Budget", text="Approve a department request.",
                 keywords=["AI", "go-live", "Q2"])
    for query in ("AI", "go-live", "Q2"):
        assert [h["id"] for h in _call(provider, "search", query=query)["hits"]] == [note["id"]]
    assert not provider.prefetch("the and")


def test_invalid_embedding_settings_do_not_interrupt_local_recall(tmp_path, monkeypatch):
    provider = _provider(tmp_path)
    _call(provider, "write", title="Itinerary", text="Meet in Lisbon")
    provider._embeddings_on = True
    provider._settings["embedding_url"] = "https://["
    assert _call(provider, "search", query="Lisbon")["hits"][0]["title"] == "Itinerary"
    monkeypatch.setattr(provider, "_embed", lambda text: [1.0])
    provider._settings["embedding_min_score"] = "invalid"
    assert _call(provider, "search", query="Lisbon")["hits"][0]["title"] == "Itinerary"


def test_curator_only_summarizes_pending_proposals(tmp_path):
    _provider(tmp_path)
    pending = tmp_path / "memories" / "archive-inbox.jsonl"
    pending.write_text("".join(json.dumps({"title": state, "status": state}) + "\n"
                               for state in ("pending", "accepted", "rejected")))
    curator = import_provider_module("memory-archive", "curator")
    assert [entry["title"] for entry in curator.run(tmp_path)["inbox"]] == ["pending"]


def test_office_codes_keep_nearly_identical_instructions_separate(tmp_path):
    provider = _provider(tmp_path)
    notes = [f"Keep a separate invoice ledger for all clients in the {code} office." for code in ("UK", "US")]
    ids = [_call(provider, "write", text=text)["id"] for text in notes]
    import_provider_module("memory-archive", "curator").run(tmp_path)
    assert [_call(provider, "get", id=note)["body"] for note in ids] == notes


def test_curator_checks_text_when_older_notes_lack_a_digest(tmp_path):
    provider = _provider(tmp_path)
    notes = ["Submit the travel invoice.", "Client review in Boston."]
    ids = [_call(provider, "write", text=text)["id"] for text in notes]
    with closing(sqlite3.connect(tmp_path / "memories" / "archive.db")) as con, con:
        con.execute("UPDATE entries SET sha = ''")
    report = import_provider_module("memory-archive", "curator").run(tmp_path)
    assert not report["duplicates"]
    assert [_call(provider, "get", id=note)["body"] for note in ids] == notes


def test_library_briefs_keep_their_titles_and_text_after_writes_and_curation(tmp_path):
    provider = _provider(tmp_path)
    text = "The root filesystem was journaled with log after the fsck."
    notes = {
        name: provider.save_library_note(hermes_home=tmp_path, title=name, text=text)["id"]
        for name in ("Repair", "Postmortem")
    }
    updated = _call(provider, "write", text=text[:-1] + " indeed.")
    assert updated["id"] not in notes.values()
    import_provider_module("memory-archive", "curator").run(tmp_path)
    for name, note in notes.items():
        stored = _call(provider, "get", id=note)
        assert (stored["title"], stored["body"]) == (name, text)
