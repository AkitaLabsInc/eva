"""Distillation proposes notes to the inbox only; secrets, duplicates and archive edits never land."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from plugins.memory import import_provider_module


def _module():
    return import_provider_module("memory-archive", "distill")


def _home_with_sources(tmp_path: Path, now: int) -> Path:
    home = tmp_path / "home"
    (home / "memories").mkdir(parents=True)
    (home / "body").mkdir()
    con = sqlite3.connect(str(home / "memories" / "archive.db"))
    con.execute("CREATE TABLE entries (body TEXT)")
    con.execute("INSERT INTO entries (body) VALUES (?)",
                ("Always keep the root filesystem journaled with WAPBL.",))
    con.commit()
    con.close()
    from persistence.conversation.messages import NewMessage
    from persistence.conversation.sessions import NewSession
    from persistence_assembly import open_persistence, profile_scope

    messages = [
        ("user", "Remember: always back up the archive before upgrading.", now - 120),
        ("user", "Remember: my api_key = sk-abcdefghijklmnop123456 do not leak it", now - 110),
        ("user", "Remember: always keep the root filesystem journaled with WAPBL.", now - 100),
        ("assistant", "Checked the clock and rotated logs.", now - 90),
    ]
    with open_persistence(profile_scope(home=home)) as store:
        store.sessions.create(NewSession(session_id="s1", source="cli"))
        for role, content, at in messages:
            store.messages.append("s1", NewMessage(role=role, content=content, timestamp=at))
    (home / "body" / "journal.md").write_text(
        "# Eva body journal (UTC)\n\n"
        "- 2027-01-01T15:43:00+00:00  NPF blocked 2 packet(s).\n"
        "- 2027-01-01T15:44:00+00:00  Kernel panic: ffs_blkfree: bad size on /\n")
    return home


def test_distill_proposes_to_inbox_only(tmp_path: Path):
    now = int(time.time())
    home = _home_with_sources(tmp_path / "profile #1", now)
    module = _module()
    archive_before = sqlite3.connect(str(home / "memories" / "archive.db")).execute(
        "SELECT COUNT(*) FROM entries").fetchone()[0]
    result = module.run(home, hours=24, now=now)
    titles = [item["title"] for item in result["proposed"]]
    assert len(result["proposed"]) == 2, result
    assert any("back up the archive" in title for title in titles)
    assert any("Host events" in title for title in titles)
    assert result["skipped"] >= 2  # secret and archive duplicate
    inbox = (home / "memories" / "archive-inbox.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(inbox) == 2
    assert all("sk-" not in line for line in inbox)
    assert (home / "memories" / "archive-inbox.jsonl").stat().st_mode & 0o777 == 0o600
    archive_after = sqlite3.connect(str(home / "memories" / "archive.db")).execute(
        "SELECT COUNT(*) FROM entries").fetchone()[0]
    assert archive_after == archive_before
    again = module.run(home, hours=24, now=now)
    assert again["proposed"] == []


def test_empty_profile_can_distill_before_first_memory(tmp_path: Path):
    module = _module()
    assert module.run(tmp_path)["proposed"] == []
    assert not (tmp_path / "memories" / "archive.db").exists()


def test_distill_resumes_after_daily_limit_including_journal(tmp_path: Path):
    from persistence.conversation.messages import NewMessage
    from persistence_assembly import open_persistence, profile_scope

    now = int(time.time())
    home = _home_with_sources(tmp_path, now)
    module = _module()
    with open_persistence(profile_scope(home=home)) as store:
        for topic in ("build reports", "delivery manifests", "trip expenses", "client invoices", "design reviews"):
            store.messages.append("s1", NewMessage(
                role="user", content=f"Remember to file {topic} every Friday.", timestamp=now - 10))
    first = module.run(home, now=now)["proposed"]
    second = module.run(home, now=now + 86400)["proposed"]
    assert len(first) == module.MAX_PROPOSALS
    assert any("design reviews" in item["text"] for item in second)
    assert any("Host events" in item["title"] for item in second)
    assert not module.run(home, now=now + 86401)["proposed"]
