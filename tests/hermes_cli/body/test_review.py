"""Seven-day decisions use measured evidence and never turn raw logs into instructions."""
from datetime import UTC, datetime, timedelta
import json

import pytest

from hermes_cli.body import review, store

NOW = datetime(2026, 5, 8, 1, tzinfo=UTC)
BOOT = int((NOW - timedelta(days=10)).timestamp())


def _day(folder, ago, memory, *, boot=BOOT, hours=18):
    day = (NOW - timedelta(days=ago)).date()
    first = int(datetime.combine(day, datetime.min.time(), UTC).timestamp())
    with (folder / f"samples-{day}.jsonl").open("w") as out:
        for hour in range(hours):
            for slot in range(20):
                point = {"at": first + hour * 3600 + slot * 120, "boot": boot,
                         "memory_pct": 96 if slot == 7 else memory, "load_per_cpu": .1,
                         "probes": {"webapp": False}, "probe_ms": {"webapp": 2000},
                         "disks": {"/srv": 50, "/private": 95}}
                out.write(json.dumps(point) + "\n")
        out.write('{"at":')


def _point():
    return {"at": int(NOW.timestamp()), "boot": BOOT,
            "services": {"eva_dashboard": {"enabled": True, "status": "running"},
                         "eva_model": {"enabled": False, "status": "down"}},
            "probes": {"dashboard": False}}


@pytest.mark.platforms("posix")
def test_daily_note_survives_sessions_and_only_new_drift_reaches_delivery(tmp_path):
    folder = tmp_path / "body"
    folder.mkdir()
    for ago, memory in enumerate([56, 51, 45, 42, 39, 37, 35], 1):
        _day(folder, ago, memory)
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "gateway.log").write_text("2026-05-08 00:58:12,734 ERROR private incident\n"
                                      "2026-05-02 00:00:00,000 ERROR old\n2026-05-09 00:00:00 ERROR future\n")
    store.journal(folder, int(NOW.timestamp()) - 60, ["Alert load (1.2).", "private text"])
    state = {}
    point = _point()
    events, notices = review.update(folder, state, point)
    assert events and len(notices) == 1 and "memory" in notices[0].lower()
    report = state["review"]
    assert report["decisions"]["memory"]["status"] == "new"
    assert report["decisions"]["memory"]["days"] == 7
    assert report["logs"]["gateway.log"]["errors"] == 1 and report["logs"]["errors.log"] is None
    assert report["journal"]["alerts"] == 1 and report["attention"] == ["dashboard"]
    note = (folder / "review.md").read_text()
    assert "private" not in str((note, events, notices, report))
    assert "memory" in note.lower() and "dashboard" in note and "eva host" in note
    store.save(folder, state)
    state = store.load(folder)
    assert store.history(folder, 2)["review"] == report
    assert review.update(folder, state, point) == ([], [])
    _day(folder, 0, 59)
    point["at"] += 86400
    assert review.update(folder, state, point)[1] == []
    assert state["review"]["decisions"]["memory"]["status"] == "continuing"


@pytest.mark.platforms("posix")
def test_a_gap_a_reboot_or_a_short_day_cannot_prove_drift_or_recovery(tmp_path):
    for ago, memory in [(4, 31), (3, 42), (2, 55), (1, 68)]:
        _day(tmp_path, ago, memory, boot=BOOT - 1 if ago == 3 else BOOT)
    state = {}
    assert review.update(tmp_path, state, _point())[1] == []
    assert not state["review"]["decisions"]
    _day(tmp_path, 3, 42, hours=1)
    state = {}
    assert review.update(tmp_path, state, _point())[1] == []
    assert not state["review"]["decisions"]
    (tmp_path / f"samples-{(NOW - timedelta(days=2)).date()}.jsonl").unlink()
    _day(tmp_path, 3, 42)
    assert not review.update(tmp_path, {}, _point())[1]
