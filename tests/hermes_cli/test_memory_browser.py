"""Read-only memory browsing through the real provider, with two profile homes."""

import json
import sqlite3
from contextlib import closing

import pytest

from hermes_constants import get_hermes_home
from plugins.memory import import_provider_module


@pytest.fixture
def client():
    pytest.importorskip("fastapi")
    from starlette.testclient import TestClient

    from hermes_cli.web_server import _SESSION_HEADER_NAME, _SESSION_TOKEN, app

    with TestClient(app, headers={_SESSION_HEADER_NAME: _SESSION_TOKEN}) as session:
        yield session


def _save(home, title):
    home.mkdir(parents=True, exist_ok=True)
    (home / "config.yaml").write_text("memory:\n  provider: memory-archive\n")
    provider = import_provider_module("memory-archive").ArchiveMemory()
    provider.initialize("test", hermes_home=str(home))
    for date, text in ((1000, "May 2"), (2000, "June 8")):
        result = json.loads(provider.handle_tool_call("archive_write", {
            "title": title, "text": text, "slot": "plan.launch", "origin": "confirmed",
            "valid_from": date, "keywords": ["spaceport"], "tags": "release",
        }))
        assert result["ok"]
    provider.shutdown()


def test_memory_browser_tracks_the_named_owner_and_preserves_archives(client):
    home = get_hermes_home()
    second = home / "profiles" / "luna"
    _save(home, "Terra")
    _save(second, "Luna")
    db = second / "memories" / "archive.db"
    before = db.read_bytes()
    route = "/api/memory/browse?profile=luna"
    current = client.post(route, json={"query": "spaceport"})
    assert current.status_code == 200 and current.headers["cache-control"] == "no-store"
    data = current.json()
    assert data["moments"] == [1000, 2000]
    assert [(e["title"], e["excerpt"], e["version"]) for e in data["entries"]] == [("Luna", "June 8", 2)]
    assert client.post(route, json={"query": "May"}).json()["entries"] == []
    assert client.post(route, json={"at": 999}).json()["entries"] == []
    assert client.post(route, json={"at": 1999}).json()["entries"][0]["excerpt"] == "May 2"
    assert client.post(route, json={"at": 2000}).json()["entries"][0]["excerpt"] == "June 8"
    assert client.post("/api/memory/browse?profile=default", json={"query": "Terr"}).json()["entries"][0]["title"] == "Terra"
    assert db.read_bytes() == before
    assert client.post(route, json={"query": "a" * 241}).status_code == 422
    assert client.post(route, json={"path": "something.db"}).status_code == 422


def test_browsing_never_initializes_or_enables_a_store(client):
    home = get_hermes_home()
    route = "/api/memory/browse"
    assert client.post(route, json={}).json() == {"available": False}
    (home / "config.yaml").write_text("memory:\n  provider: memory-archive\n")
    assert client.post(route, json={}).json()["entries"] == []
    assert not (home / "memories" / "archive.db").exists()


def test_map_only_uses_files_and_live_links_and_keeps_echo_if_atlas_is_offline(client):
    home = get_hermes_home()
    _save(home, "Terra")
    plugin = home / "plugins" / "memory-atlas"
    plugin.mkdir(parents=True)
    (plugin / "atlas_core.py").touch()
    atlas = home / "memories" / "atlas.db"
    with closing(sqlite3.connect(atlas)) as db:
        db.executescript("""
            CREATE TABLE nodes(id TEXT PRIMARY KEY,kind TEXT,title TEXT,body TEXT,source_path TEXT,tags TEXT,updated_at REAL);
            CREATE VIRTUAL TABLE nodes_fts USING fts5(title,body,content='nodes',content_rowid='rowid');
            CREATE TABLE aliases(alias TEXT PRIMARY KEY, node_id TEXT);
            CREATE TABLE edges(src TEXT,dst TEXT,kind TEXT,weight REAL);
            INSERT INTO nodes VALUES
                ('a','file','Manifest','Intro','/docs/a.md','release',2000),
                ('b','file','Crew','Luna','/docs/b.md','release',1000),
                ('c','chunk','Manifest 2','Satellite trajectory','/docs/a.md','',1000),
                ('d','note','Retired','Satellite May 2','','',1000),
                ('report','file','Eval','Satellite diagnostics','/docs/atlas-eval.md','',3000);
            INSERT INTO edges VALUES ('a','b','links_to',1),('a','d','links_to',1);
            INSERT INTO nodes_fts(nodes_fts) VALUES ('rebuild');
        """)
    route = "/api/memory/browse"
    data = client.post(route, json={}).json()
    assert data["links"] == [{"from": "file:a", "to": "file:b"}]
    assert [e["title"] for e in data["entries"]] == ["Terra", "Manifest", "Crew"]
    assert client.post(route, json={"query": "satellite orbit"}).json()["entries"] == []
    passage = client.post(route, json={"query": "satellite"}).json()["entries"]
    assert len(passage) == 1 and passage[0]["excerpt"] == "Satellite trajectory"
    assert [e["title"] for e in client.post(route, json={"at": 1500}).json()["entries"]] == ["Terra"]
    atlas.write_bytes(b"offline")
    data = client.post(route, json={}).json()
    assert data["issues"] == ["atlas"] and data["entries"][0]["title"] == "Terra"


def test_library_note_is_explicit_profile_local_and_exactly_deduplicated(client):
    home = get_hermes_home()
    other = home / "profiles" / "luna"
    _save(other, "Luna")
    path = "/api/memory/library-note?profile=luna"
    note = {"title": "Orchard research", "text": "Irrigation review. Use the cobalt pump on Monday."}
    first = client.post(path, json=note)
    assert first.status_code == 200 and first.json()["duplicate"] is False
    assert client.post(path, json=note).json() == {**first.json(), "duplicate": True}
    changed = client.post(path, json={**note, "text": note["text"].replace("Monday", "Friday")})
    assert changed.json()["id"] != first.json()["id"]
    saved = client.post("/api/memory/browse?profile=luna", json={"query": "cobalt"}).json()["entries"]
    assert {r["excerpt"] for r in saved} == {note["text"], note["text"].replace("Monday", "Friday")}
    assert not (home / "memories" / "archive.db").exists()
    provider = import_provider_module("memory-archive").ArchiveMemory()
    provider.initialize("fresh", hermes_home=str(other))
    assert "cobalt" in provider.prefetch("orchard cobalt irrigation")
    provider.shutdown()


def test_library_rejects_disabled_memory_invalid_inputs_and_fact_overrides(client):
    home = get_hermes_home()
    path = "/api/memory/library-note?profile=default"
    note = {"title": "Read next", "text": "Project plan"}
    assert client.post(path, json=note).status_code == 409
    for data in ({"title": " "}, {"text": ""}, {"text": "a" * 8001}, {"slot": "launch"}):
        assert client.post(path, json={**note, **data}).status_code == 422
    assert not (home / "memories" / "archive.db").exists()
