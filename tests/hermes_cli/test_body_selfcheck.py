"""The EvaOS self-check note: what it renders and when it says attention is needed."""
from __future__ import annotations

from types import SimpleNamespace

from hermes_cli import rcd
from hermes_cli.body import runner, selfcheck
from hermes_platform.host.netbsd import appliance


def _note(**changes):
    note = {
        "at": 1_798_660_000,
        "ready": True,
        "attention": [],
        "active": {},
        "down": [],
        "services": {"eva_dashboard": "running", "eva_gateway_x": "running"},
        "last": {"memory_pct": 40.0, "load_per_cpu": 0.05, "disks": {"/": 58.0, "/srv": 20.0}},
        "watch": {"status": "fresh", "age_seconds": 12},
        "journal": {"events": 3, "recent": ["23:10 Cleared probe:webapp on a fresh reading."]},
        "logs": {"gateway.log": {"errors": 0, "warnings": 2, "truncated": False}},
        "review": {"at": 1_798_656_000, "workers": 5, "attention": [], "alerts": 0, "pending_repairs": 0},
        "trends": {},
    }
    note.update(changes)
    return note


def test_verdict_is_all_clear_when_nothing_is_open():
    assert selfcheck.verdict(_note()) == "all clear"


def test_saved_selfcheck_explains_failed_and_unavailable_checks(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    gateway = "eva_gateway"
    monkeypatch.setattr(rcd, "service", lambda home: SimpleNamespace(name=gateway))
    body = {
        "boot": 100, "last_sample": {"boot": 100}, "sample_age_seconds": 900, "active": {},
        "services": {gateway: {"enabled": True, "status": "running"},
                     "eva_model": {"enabled": False, "status": "down"}},
        "hardware": {"files": {"percent": 10}, "mounts": {"/": {"type": "ffs", "log": True}}},
        "npf": {"state": "active"},
    }
    monkeypatch.setattr(runner, "snapshot", lambda: body)
    monkeypatch.setattr(runner, "_probes", lambda rows: {"probes": {}})
    monkeypatch.setattr(appliance, "inspect", lambda home, rows: {"archive": None})
    folder = tmp_path / "body"
    note = selfcheck.write(folder, now=1000)
    text = (folder / selfcheck.NOTE).read_text(encoding="utf-8")
    assert note["attention"] == ["freshness"]
    assert note["unavailable"] == ["archive"]
    assert "freshness" in text and "six minutes" in text
    assert "archive" in text and "unavailable" in text
    assert "stopped: eva_model" not in text and "disabled: eva_model" in text
    body["sample_age_seconds"] = 90
    monkeypatch.setattr(appliance, "inspect", lambda home, rows: {"archive": True})
    recovered = selfcheck.write(folder, now=1100)
    assert selfcheck.verdict(recovered) == "all clear"
    assert recovered["attention"] == recovered["unavailable"] == []
    assert "six minutes" not in (folder / selfcheck.NOTE).read_text(encoding="utf-8")


def test_verdict_flags_an_active_alert_a_down_service_or_a_failed_check():
    assert selfcheck.verdict(_note(active={"unusual-memory": {"since": 1}})) == "attention needed"
    assert selfcheck.verdict(_note(down=["eva_dashboard"])) == "attention needed"
    assert selfcheck.verdict(_note(ready=False)) == "attention needed"


def test_render_carries_the_sections_a_new_session_reads():
    text = "\n".join(selfcheck.render(_note()))
    assert "# EvaOS self-check" in text
    assert "Verdict: **all clear**" in text
    for section in ("## Now", "## Last 24h", "## Recent journal"):
        assert section in text


def test_journal_lines_counts_only_the_window(tmp_path):
    from datetime import UTC, datetime, timedelta

    anchor = datetime(2026, 12, 30, 23, 0, tzinfo=UTC)
    now = int(anchor.timestamp())
    old, new = anchor - timedelta(hours=25), anchor - timedelta(hours=1)
    (tmp_path / "journal.md").write_text(
        f"- {old.strftime('%Y-%m-%dT%H:%M:%S')}+00:00  old event\n"
        f"- {new.strftime('%Y-%m-%dT%H:%M:%S')}+00:00  new event\n"
        "not a journal line\n", encoding="utf-8")
    count, recent = selfcheck._journal_lines(tmp_path, now)
    assert count == 1 and recent == [f"{new:%H:%M} new event"]


def test_journal_lines_without_a_journal(tmp_path):
    assert selfcheck._journal_lines(tmp_path, 1) == (-1, [])


def test_refresh_if_stale_rewrites_a_note_left_from_a_previous_boot(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(selfcheck, "gather", lambda folder, now=None: _note())
    assert not selfcheck.refresh_if_stale(tmp_path, None)
    assert selfcheck.refresh_if_stale(tmp_path, 1_000)  # no note yet
    note = tmp_path / selfcheck.NOTE
    assert "# EvaOS self-check" in note.read_text(encoding="utf-8")
    assert not selfcheck.refresh_if_stale(tmp_path, 1_000)  # written after that boot
    os.utime(note, (500, 500))
    assert not selfcheck.refresh_if_stale(tmp_path, 500)  # same second is not stale
    assert selfcheck.refresh_if_stale(tmp_path, 1_000)


def test_a_scheduled_sample_refreshes_the_selfcheck_note_after_a_reboot(tmp_path, monkeypatch):
    from hermes_cli.body import runner

    def point(when, boot=700):
        return {"at": when, "boot": boot, "blocks": 500, "load_per_cpu": 0.1, "memory_pct": 50,
                "disks": {"/srv": 45}, "services": {}, "auth_failures": 0, "kernel_errors": 0}

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(runner, "collect", lambda state, now: point(120))
    monkeypatch.setattr(runner.sensors, "packages", lambda: None)
    monkeypatch.setattr(runner.logs, "boot_check", lambda: {
        "reason": "unknown", "fsck": {}, "savecore": "no dump", "dump_on_panic": "1", "sparse_dump": "1"})
    monkeypatch.setattr(runner.crashes, "past_panics", lambda directory: [])
    monkeypatch.setattr(runner.crashes, "examine", lambda state, retry: [])
    calls = []
    monkeypatch.setattr(selfcheck, "refresh_if_stale", lambda folder, boot: calls.append((folder, boot)) or True)
    runner.run("boot")
    assert calls == []
    runner.run("sample")
    assert calls == [(tmp_path / "body", 700)]
