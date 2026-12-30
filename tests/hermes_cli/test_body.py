"""The NetBSD watcher remembers transitions, even when launched as separate processes."""
from __future__ import annotations

import pytest

from hermes_cli.body.monitor import evaluate, trends


def point(when, **changes):
    return dict({"at": when, "boot": 100, "blocks": 500, "load_per_cpu": .1,
                 "memory_pct": 50, "disks": {"/srv": 45}, "services": {},
                 "auth_failures": 0, "kernel_errors": 0}, **changes)


def test_edges_reset_counters_and_verify_recovery():
    state = {}
    assert evaluate(state, point(120)) == ([], [])
    opened, closed = evaluate(state, point(240, blocks=602, auth_failures=7, memory_pct=96))
    assert set(opened) == {"npf", "auth", "memory"} and not closed
    assert evaluate(state, point(360, blocks=709, auth_failures=7, memory_pct=94)) == ([], [])
    assert evaluate(state, point(480, blocks=None, memory_pct=None, auth_failures=None)) == ([], [])
    opened, closed = evaluate(state, point(600, blocks=2))
    assert not opened and set(closed) == {"memory", "auth", "npf"}
    assert evaluate(state, point(720, boot=700, blocks=1000)) == ([], [])


def test_trends_never_cross_a_boot():
    rows = [point(120), point(240, memory_pct=55), point(360, memory_pct=60)]
    assert trends(rows)["memory_change_pp"] == 10
    assert trends([*rows, point(500, boot=410)])["memory_change_pp"] is None


@pytest.mark.platforms("posix")
def test_record_changes_then_clear_an_alert_in_another_process_state(tmp_path, monkeypatch):
    import json
    from hermes_cli.body import runner, store
    from hermes_cli.diagnose_cmd import incident_history

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    samples = iter([point(120), point(240, memory_pct=94), point(360)])
    packages = iter([["tool-1"], ["tool-2"], ["tool-2"]])
    monkeypatch.setattr(runner, "collect", lambda state, now: next(samples))
    monkeypatch.setattr(runner.sensors, "packages", lambda: next(packages))
    monkeypatch.setattr(runner.logs, "boot_check", lambda: {
        "reason": "unknown", "fsck": {}, "savecore": "no dump", "dump_on_panic": "1", "sparse_dump": "1"})
    monkeypatch.setattr(runner.crashes, "past_panics", lambda directory: [])
    monkeypatch.setattr(runner.crashes, "examine", lambda state, retry: [])
    for action in ("boot", "sample", "sample"):
        runner.run(action)
    folder = tmp_path / "body"
    assert len(store.history(folder, 20)["samples"]) == 3
    journal = (folder / "journal.md").read_text()
    assert journal.count("Boot ") == 1 and "Installed tool-2" in journal and "Removed tool-1" in journal
    assert journal.count("Alert memory") == 1 and journal.count("Cleared memory") == 1
    assert incident_history()[0].status == "resolved"
    assert json.loads((folder / "state.json").read_text())["active"] == {}


def test_recovery_cannot_loop_or_enable_a_disabled_model(monkeypatch):
    from hermes_cli.body import alerts

    calls = []
    monkeypatch.setattr(alerts.services, "start_missing", lambda name: calls.append(name) or "worker verified")
    state = {}
    services = {"eva_dashboard": {"status": "down", "enabled": True},
                "eva_model": {"status": "down", "enabled": False}}
    for at in (120, 240, 360):
        sample = point(at, services=services)
        evaluate(state, sample)
        alerts.heal(state, sample)
    assert calls == ["eva_dashboard"]
    assert "service:eva_dashboard" in state["active"]
    services["eva_dashboard"]["status"] = "running"
    assert evaluate(state, point(480, services=services)) == ([], ["service:eva_dashboard"])


def test_one_inbox_summary_is_tool_free_and_cooldown_preserves_pending(tmp_path, monkeypatch):
    from cron.jobs import list_jobs
    from hermes_cli.body import alerts

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    state = {}
    assert alerts.notify(state, 100, []) == []
    assert alerts.notify(state, 120, ["Alert memory (96)."])
    assert alerts.notify(state, 240, ["Cleared memory."]) == []
    jobs = list_jobs()
    assert len(jobs) == 1 and jobs[0]["skills"] == ["self-healing"]
    assert jobs[0]["enabled_toolsets"] == [] and jobs[0]["deliver"] == "inbox"
    assert jobs[0]["repeat"]["times"] == 1
    assert jobs[0]["schedule"]["kind"] == "once"
    assert alerts.notify(state, 1200, [])
    assert any("Cleared memory." in job["prompt"] for job in list_jobs())


def test_saved_but_unregistered_job_is_not_queued_twice(monkeypatch):
    from cron.scheduler import CronSchedulerRegistrationError
    from hermes_cli.body import alerts

    attempts = []

    def fail(events):
        attempts.append(events)
        raise CronSchedulerRegistrationError({"id": "pending"}, RuntimeError("offline"))

    monkeypatch.setattr(alerts, "enqueue", fail)
    state = {}
    assert alerts.notify(state, 10, ["Alert load (2)."])
    assert alerts.notify(state, 1200, []) == []
    assert len(attempts) == 1 and state["delivery"]["registered"] is False
