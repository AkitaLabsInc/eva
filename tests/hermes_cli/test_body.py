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


def test_forecast_needs_a_current_reading_and_at_least_half_an_hour_of_growth():
    rows = [point(200 + n * 600, disks={"/": 30, "/srv": 45 + n}) for n in range(4)]
    assert "disk_days_to_90" not in trends(rows[:3])
    assert trends(rows)["disk_days_to_90"] == {"/srv": 0.3}
    assert "disk_days_to_90" not in trends([*rows, point(2600, disks={"/srv": None})])


def test_config_drift_is_recorded_by_path_without_exposing_fingerprints():
    from hermes_cli.body.monitor import changes

    state = {}
    prior = point(200, configs={"/etc/rc.conf": "first"})
    later = point(300, configs={"/etc/rc.conf": "second"})
    changes(state, prior, [])
    assert changes(state, later, []) == ["Configuration changed: /etc/rc.conf."]
    assert changes(state, later, []) == []


def test_hot_leader_must_persist_across_two_readings_within_one_boot():
    state = {}

    def tick(at, pid, cpu=85, boot=100):
        top = [{"name": "worker", "pid": pid, "cpu_pct": cpu}] if pid else []
        return evaluate(state, point(at, top_cpu=top, boot=boot))

    assert tick(120, 11) == ([], [])
    assert tick(240, 11) == (["proc-cpu"], [])
    assert tick(300, None) == ([], [])
    assert tick(360, 11, 55) == ([], [])
    assert tick(480, 11, 86) == ([], [])
    assert tick(600, 12) == ([], ["proc-cpu"])
    assert tick(720, 12) == (["proc-cpu"], [])
    assert "pid 12" in state["active"]["proc-cpu"]["detail"]
    assert tick(840, None) == ([], [])
    assert tick(960, 12, boot=900) == ([], ["proc-cpu"])
    assert tick(1080, 12, boot=900) == (["proc-cpu"], [])
    assert tick(1200, 12, 20, boot=900) == ([], ["proc-cpu"])
    assert tick(1320, 13, boot=900) == ([], [])
    assert tick(1440, 13, boot=1400) == ([], [])
    assert tick(1560, None, boot=1400) == ([], [])
    assert tick(1680, 13, boot=1400) == ([], [])


def test_leader_details_stay_local_when_scheduling_an_inbox_summary(monkeypatch):
    from hermes_cli.body import runner
    from cron import scheduler

    sent = []
    monkeypatch.setattr(scheduler, "create_job_with_scheduler_registration",
                        lambda **job: sent.append(job["prompt"]) or {"id": "one"})
    monkeypatch.setattr(runner.alerts, "record_findings", lambda *args, **kwargs: 0)
    monkeypatch.setattr(runner.sensors, "packages", list)
    state = {"last": point(110)}
    for at in (120, 240):
        item = point(at, top_cpu=[{"pid": 41, "name": "private-worker", "cpu_pct": 95}])
        events = runner.tick(state, item, heal=False, inbox=True, boot=True)
    assert "private-worker" in str(events)
    assert len(sent) == 1 and "proc-cpu" in sent[0] and "private-worker" not in sent[0]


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


@pytest.mark.parametrize("at, status, age", [(None, "unavailable", None), (1050, "clock_skew", None),
                                              (881, "fresh", 119), (879, "stale", 121)])
def test_body_freshness_uses_sample_time_not_state_write(tmp_path, monkeypatch, at, status, age):
    from hermes_cli.body import runner, store

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(store.time, "time", lambda: 1000)
    monkeypatch.setattr(runner.sensors, "kernel", lambda: {"top_cpu": [], "npf": {"state": "active", "blocks": 0},
                                                         "pulse": None})
    monkeypatch.setattr(runner.services, "inventory", dict)
    folder = tmp_path / "body"
    folder.mkdir()
    if at is not None:
        store.save(folder, {"last": {"at": at}, "active": {"memory": {"since": 700}}})
    body = runner.snapshot()
    assert body["sample_status"] == status
    assert body["sample_age_seconds"] == age
    assert status.replace("_", " ") in "\n".join(runner.render(body)).lower()
    history = store.history(folder, 5)
    assert (history["sample_status"], history["sample_age_seconds"]) == (status, age)


def test_a_sample_from_the_previous_boot_is_stale_even_after_a_fast_restart(monkeypatch):
    from hermes_cli.body import store

    monkeypatch.setattr(store.time, "time", lambda: 1000)
    assert store.sample_freshness({"last": {"at": 995, "boot": 500}}, boot=998)["sample_status"] == "stale"


def test_kernel_clock_adjustment_keeps_the_boot_only_with_matching_init(tmp_path, monkeypatch):
    from hermes_cli.body import runner, store

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(store.time, "time", lambda: 1000)
    monkeypatch.setattr(runner.services, "inventory", dict)
    folder = tmp_path / "body"
    folder.mkdir()
    store.save(folder, {"last": {"at": 995, "boot": 500, "init_started_us": 501000001}})
    kernel = {"boot": 503, "init_started_us": 501000001}
    monkeypatch.setattr(runner.sensors, "kernel", kernel.copy)
    body = runner.snapshot()
    assert body["boot"] == 500 and body["kernel_boot"] == 503 and body["sample_status"] == "fresh"
    kernel["init_started_us"] = 504000001
    assert runner.snapshot()["sample_status"] == "stale"
    del kernel["init_started_us"]
    assert runner.snapshot()["sample_status"] == "stale"


def test_a_disabled_service_reads_disabled_not_down():
    from hermes_cli.body import runner

    body = {
        "services": {"eva_model": {"status": "down", "enabled": False},
                     "pulse": {"status": "running", "enabled": True}},
        "top_cpu": [], "pulse": None, "npf": {"state": "active", "blocks": 0},
        "sample_status": "fresh", "sample_age_seconds": 5, "active": [],
    }
    text = "\n".join(runner.render(body))
    assert "eva_model disabled" in text and "eva_model down" not in text


@pytest.mark.parametrize(("config", "expected"), [
    ("enabled: false", []),
    ("enabled: true, port: bad", []),
    ("enabled: true, host: '::1'", []),
    ("enabled: true", [9120]),
    ("enabled: true, port: 9345", [9345]),
])
def test_webapp_probe_follows_the_running_profile_and_listener(tmp_path, monkeypatch, config, expected):
    from hermes_cli import rcd
    from hermes_cli.body import runner

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(rcd, "service_directory", lambda: tmp_path)
    (tmp_path / "config.yaml").write_text("webapp: {" + config + "}\n")
    calls = []
    monkeypatch.setattr(runner.sensors, "http_probe", lambda port: calls.append(port) or True)
    running = {"enabled": True, "status": "running"}
    other = rcd.service(tmp_path / "another").name
    rows = {"eva_dashboard": running, other: running}
    assert runner._probes(rows)["probes"] == {"dashboard": True}
    assert calls == [9119]

    calls.clear()
    rows[rcd.service().name] = running
    rows["eva_dashboard"] = {"enabled": False, "status": "running"}
    assert runner._probes(rows)["probes"] == ({"webapp": True} if expected else {})
    assert calls == expected


def test_failed_http_check_needs_a_response_before_claiming_recovery():
    state = {}
    assert evaluate(state, point(120, probes={"webapp": False})) == (["probe:webapp"], [])
    assert evaluate(state, point(240, probes={})) == ([], [])
    assert evaluate(state, point(360, probes={"webapp": True})) == ([], ["probe:webapp"])


@pytest.mark.parametrize(("model", "mirror", "expected"), [
    ("provider: ollama", "", False),
    ("provider: auto", "", False),
    ("provider: openrouter, base_url: http://localhost:8080", "", False),
    ("provider: openrouter", "https://mirror.invalid", False),
    ("provider: openrouter", "", True),
])
def test_sample_probes_only_explicit_direct_openrouter(tmp_path, monkeypatch, model, mirror, expected):
    from types import SimpleNamespace

    from hermes_cli.body import runner

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("OPENROUTER_BASE_URL", mirror)
    monkeypatch.setattr(runner.rcd, "service_directory", lambda: tmp_path)
    monkeypatch.delenv("CUSTOM_BASE_URL", raising=False)
    (tmp_path / "config.yaml").write_text("model: {" + model + "}\n")
    calls = []
    monkeypatch.setattr(runner.sensors, "egress", lambda: calls.append(True) or True)
    monkeypatch.setattr(runner.sensors, "kernel", lambda: dict(
        boot=100, npf={"blocks": 0, "state": "active"}, process_count=1, top_cpu=[], top_rss=[],
        pulse=None, entropy_needed_bits=None, sockets=None))
    monkeypatch.setattr(runner.sensors, "disk_paths", list)
    monkeypatch.setattr(runner.sensors, "configs", lambda path: {})
    monkeypatch.setattr(runner.services, "inventory", dict)
    monkeypatch.setattr(runner.logs, "signals", lambda cursor: {})
    memory = SimpleNamespace(percent_used=50, swap_percent_used=0)
    monkeypatch.setattr(runner.vitals, "read_host_vitals", lambda paths: SimpleNamespace(
        memory=memory, disks=[], load_average=[], cpu_percent=10))
    sample = runner.collect({}, 120)
    assert calls == ([True] if expected else [])
    assert sample.get("egress") is (True if expected else None)
    assert "egress" not in sample["blind"]


def test_egress_needs_consecutive_failures_in_one_boot_and_a_real_success_to_clear():
    state = {}
    assert evaluate(state, point(120, egress=False)) == ([], [])
    assert evaluate(state, point(240)) == ([], [])
    assert evaluate(state, point(360, egress=False)) == ([], [])
    assert evaluate(state, point(480, egress=False, boot=400)) == ([], [])
    assert evaluate(state, point(600, egress=False, boot=400)) == (["egress"], [])
    assert evaluate(state, point(720, boot=400)) == ([], [])
    assert evaluate(state, point(840, egress=False, boot=400)) == ([], [])
    assert evaluate(state, point(960, egress=True, boot=400)) == ([], ["egress"])


def test_hardware_pressure_needs_the_same_sensor_to_clear_and_a_margin():
    state = {}

    def sample(at, temp, inodes, files, name="cpu0.sensor0"):
        hardware = {"environment": {"temperature_c": {name: temp}}, "inodes_pct": {"/srv": inodes},
                    "files": {"percent": files}}
        return evaluate(state, point(at, hardware=hardware))

    opened, closed = sample(110, 86, 93, 91)
    expected = {"temperature:cpu0.sensor0", "inodes:/srv", "open-files"}
    assert set(opened) == expected and not closed
    assert evaluate(state, point(120, hardware={"environment": None, "files": None})) == ([], [])
    assert sample(130, 45, 88, 87, "cpu1.sensor0") == ([], [])
    assert sample(140, 81, 88, 87) == ([], [])
    opened, closed = sample(150, 75, 70, 70)
    assert not opened and set(closed) == expected


def test_journaling_loss_opens_on_an_unlogged_ffs_mount_and_needs_a_logged_read_to_clear():
    from hermes_cli.body.monitor import unlogged_mounts

    state = {}
    ok = {"/": {"type": "ffs", "log": True}, "/srv": {"type": "ffs", "log": True}}
    assert unlogged_mounts({"mounts": ok}) == []
    assert unlogged_mounts({"mounts": {"/": {"type": "zfs", "log": False}}}) == []
    assert unlogged_mounts({"mounts": None}) is None and unlogged_mounts({}) is None
    assert unlogged_mounts({"mounts": {"/": {"type": "ffs", "log": False}}}) == ["/"]
    assert evaluate(state, point(120, hardware={"mounts": {"/": {"type": "ffs", "log": False}}})) == (["journaling"], [])
    assert state["active"]["journaling"]["detail"] == "ffs mount without log: /"
    assert evaluate(state, point(240, hardware={"mounts": None})) == ([], [])
    assert evaluate(state, point(360, hardware={"mounts": ok})) == ([], ["journaling"])


def test_device_changes_survive_an_unreadable_tick_without_spurious_removals():
    from hermes_cli.body.monitor import changes

    state = {}

    def observe(disks, links):
        return changes(state, point(100, hardware={"disks": disks, "links": links}), None)

    observe(["ld0", "ld1"], {"vioif0": "active"})
    assert observe(None, None) == []
    changes_seen = observe(["ld0", "ld2"], {"vioif0": "no carrier"})
    assert any("ld1" in event and "removed" in event for event in changes_seen)
    assert any("ld2" in event and "added" in event for event in changes_seen)
    assert any("vioif0" in event and "no carrier" in event for event in changes_seen)
    assert observe(["ld2", "ld0"], {"vioif0": "no carrier"}) == []


def test_evaos_check_tolerates_a_vm_but_requires_this_boot_and_the_profiles_gateway():
    from hermes_cli.body import readiness

    gateway = "eva_gateway_0123456789abcdef"
    body = {"boot": 100, "last_sample": {"boot": 100}, "sample_age_seconds": 121, "active": {},
            "services": {gateway: {"enabled": True, "status": "running"},
                         "eva_model": {"enabled": False, "status": "down"}},
            "hardware": {"environment": None, "files": {"percent": 10},
                         "mounts": {"/": {"type": "ffs", "log": True},
                                    "/srv": {"type": "ffs", "log": True}}},
            "pulse": None, "npf": {"state": "active"}}

    def check():
        return readiness.report(body, gateway, {"webapp": True}, {"archive": True})

    assert check()["ready"]
    assert check()["checks"]["journaling"]["status"] == "ok"
    # An unjournaled ffs loses consistency on every unclean shutdown; a non-ffs mount does not apply.
    body["hardware"]["mounts"]["/"]["log"] = False
    assert check()["checks"]["journaling"]["status"] == "attention" and not check()["ready"]
    body["hardware"]["mounts"] = {"/": {"type": "zfs", "log": False}}
    assert check()["checks"]["journaling"]["status"] == "ok"
    body["hardware"]["mounts"] = {"/": {"type": "ffs", "log": True}}
    mounts = body["hardware"].pop("mounts")
    assert check()["checks"]["journaling"]["status"] == "unavailable" and not check()["ready"]
    body["hardware"]["mounts"] = mounts
    body["last_sample"]["boot"] = 99
    assert not check()["ready"]
    body["last_sample"]["boot"] = 100
    body["services"]["another_gateway"] = body["services"].pop(gateway)
    assert not check()["ready"]
    body["services"][gateway] = body["services"].pop("another_gateway")
    assert not readiness.report(body, gateway, {"webapp": False}, {"archive": True})["ready"]
    assert not readiness.report(body, gateway, {}, {"archive": None})["ready"]
    body["active"] = {"memory": {"value": 99}}
    assert not check()["ready"]


def test_spread_out_auth_attempts_and_recovery_require_observed_intervals():
    state = {}
    for t in (120, 240, 360):
        assert evaluate(state, point(t, auth_failures=2)) == ([], [])
    assert evaluate(state, point(480, auth_failures=2)) == (["auth-window"], [])
    assert evaluate(state, point(600, auth_failures=None)) == ([], [])
    assert evaluate(state, point(720, auth_gap=True)) == ([], [])
    assert "auth-window" in state["active"]
    assert evaluate(state, point(840, auth_after_failures=1)) == (["ssh-after-failures"], [])
    assert evaluate(state, point(960, auth_after_failures=0)) == ([], ["ssh-after-failures"])
    for t in range(1080, 1441, 120):
        evaluate(state, point(t))
    assert "auth-window" not in state["active"]


def test_firewall_drift_is_separate_from_active_filtering_and_unavailable_is_unknown():
    state = {}
    assert evaluate(state, point(120, npf_guard={"hook": False, "policy_match": False}, npf_state="active")) == (
        ["blocklist-hook", "firewall-drift"], [])
    assert evaluate(state, point(240, npf_guard={"hook": None, "policy_match": None})) == ([], [])
    assert evaluate(state, point(360, npf_guard={"hook": True, "policy_match": True})) == (
        [], ["blocklist-hook", "firewall-drift"])


def test_evaos_learns_normal_load_but_does_not_train_on_the_incident():
    state = {}
    for t in range(120, 3720, 120):
        assert evaluate(state, point(t)) == ([], [])
    assert evaluate(state, point(3720, load_per_cpu=.6)) == ([], [])
    assert evaluate(state, point(3840, load_per_cpu=.6)) == ([], [])
    assert evaluate(state, point(3960, load_per_cpu=.6)) == (["unusual-load"], [])
    for t in range(4080, 20280, 120):
        assert evaluate(state, point(t, load_per_cpu=.7)) == ([], [])
    assert evaluate(state, point(20280, load_per_cpu=None)) == ([], [])
    assert evaluate(state, point(20400)) == ([], ["unusual-load"])
    assert state["learning"]["load"]["median"] == .1


def test_recovery_feedback_is_verified_by_a_later_worker_and_probe(monkeypatch):
    from hermes_cli.body import alerts

    calls = []
    monkeypatch.setattr(alerts.services, "start_missing", lambda name: calls.append(name) or "worker verified")
    state = {}

    def run(t, status, **probes):
        row = point(t, services={"eva_dashboard": {"enabled": True, "status": status}}, probes=probes)
        evaluate(state, row)
        return alerts.heal(state, row)

    run(120, "down")
    run(240, "down")
    assert calls == ["eva_dashboard"]
    run(360, "running", dashboard=False)
    record = state["learning"]["repairs"]["eva_dashboard"]
    assert record["failed"] == 1 and record["verified"] == 0
    run(4020, "down")
    run(4140, "down")
    run(7439, "down")  # Re-establish absence just before the two-hour cooldown ends.
    assert len(calls) == 1
    run(7560, "down")
    assert len(calls) == 2
    run(7680, "running", dashboard=True)
    assert record["verified"] == 1 and record["cooldown_seconds"] == 3600


def test_sensitive_mode_retains_fixed_limits_and_distinguishes_blocks_from_incursions():
    state = {"sensitivity": "sensitive"}
    opened, _ = evaluate(state, point(200, blocklistd=1, auth_failures=3))
    assert set(opened) == {"auth", "active-blocks"}
    assert evaluate(state, point(320, blocklistd=None, auth_gap=True)) == ([], [])
    assert set(evaluate(state, point(440, blocklistd=0))[1]) == {"active-blocks", "auth"}


def test_loss_of_security_evidence_alerts_after_three_incomplete_checks():
    state = {}
    for t in (110, 180):
        assert evaluate(state, point(t, auth_failures=None)) == ([], [])
    opened, _ = evaluate(state, point(240, auth_failures=None))
    assert opened == ["security-visibility"]
    assert evaluate(state, point(360, npf_guard={"policy_match": None, "hook": True})) == ([], [])
    assert evaluate(state, point(480, auth_gap=True)) == ([], [])
    assert evaluate(state, point(600, npf_guard={"policy_match": True, "hook": True})) == (
        [], ["security-visibility"])
    assert evaluate(state, point(720, auth_failures=None)) == ([], [])
    assert evaluate(state, point(840, boot=800, auth_failures=None)) == ([], [])


def test_a_gap_leaves_evidence_but_cannot_prove_two_consecutive_failures(monkeypatch):
    from hermes_cli.body import alerts, monitor

    calls = []
    monkeypatch.setattr(alerts.services, "start_missing", lambda name: calls.append(name) or "worker verified")
    state = {}
    for at in (120, 455, 575):
        sample = point(at, top_cpu=[{"name": "worker", "pid": 9, "cpu_pct": 81}], egress=False,
                       services={"eva_dashboard": {"enabled": True, "status": "down"}})
        events = monitor.changes(state, sample, [])
        opened, _ = evaluate(state, sample)
        alerts.heal(state, sample)
        if at == 455:
            assert not calls and not opened
            assert any("335s" in event for event in events)
    assert set(opened) == {"proc-cpu", "egress"}
    assert calls == ["eva_dashboard"]


@pytest.mark.parametrize("interruption", ["unknown", "no-worker", "new-boot", "missing"])
def test_only_comparable_absences_authorize_a_start(monkeypatch, interruption):
    from hermes_cli.body import alerts

    calls = []
    monkeypatch.setattr(alerts.services, "start_missing", lambda name: calls.append(name) or "worker verified")
    state = {}
    for t in (120, 240, 360, 480):
        status = interruption if t == 240 and interruption != "new-boot" else "down"
        services = {} if status == "missing" else {"pulse": {"enabled": True, "status": status}}
        sample = point(t, services=services, boot=300 if interruption == "new-boot" and t >= 360 else 100)
        if t == 240 and interruption == "new-boot":
            continue
        evaluate(state, sample)
        alerts.heal(state, sample)
        assert calls == (["pulse"] if t == 480 else [])


def test_repair_follow_up_survives_policy_change_and_waits_for_listener_evidence(monkeypatch):
    from hermes_cli.body import runner

    name = "eva_gateway_0123456789abcdef"
    monkeypatch.setattr(runner.sensors, "packages", list)
    state = {"last": point(170), "pending_repairs": {name: {"at": 170, "boot": 100, "webapp_required": True}}}
    for t, probes in ((290, {}), (410, {"webapp": True})):
        item = point(t, services={name: {"enabled": True, "status": "running"}}, probes=probes)
        runner.tick(state, item, heal=False, inbox=False, boot=True)
        assert (name in state["pending_repairs"]) is (t == 290)
    assert state["learning"]["repairs"][name]["verified"] == 1


def test_latency_baseline_ignores_timeouts_and_needs_three_slow_responses():
    state = {}

    def check(t, ms, ok=True):
        return evaluate(state, point(t, probes={"webapp": ok}, probe_ms={"webapp": ms}))

    for t in range(120, 3720, 120):
        assert check(t, 15) == ([], [])
    assert check(3720, 700) == ([], [])
    assert check(3840, 1500, False) == (["probe:webapp"], [])
    assert check(3960, 700) == ([], ["probe:webapp"])
    assert check(4080, 700) == ([], [])
    assert check(4200, 700) == (["unusual-webapp-ms"], [])
    assert evaluate(state, point(4320)) == ([], [])
    assert check(4440, 25) == ([], ["unusual-webapp-ms"])
    assert state["learning"]["webapp-ms"]["median"] == 15
    assert set(state["baseline"]["webapp-ms"]) == {15}


def test_hourly_trends_separate_missed_checks_from_successful_response_times():
    rows = [point(120), point(455, probes={"webapp": True}, probe_ms={"webapp": 27}, collection_ms=190),
            point(575, probes={"webapp": False}, probe_ms={"webapp": 1502}, collection_ms=1700)]
    summary = trends(rows)
    assert summary["sampling_gaps"] == 1 and summary["longest_interval_seconds"] == 335
    assert summary["peak_collection_ms"] == 1700
    assert summary["latency_ms"]["webapp"] == {"median": 27, "peak": 27, "successes": 1, "failures": 1}


def test_a_new_incident_and_its_recovery_cannot_shift_the_baseline():
    state = {}
    for at, ok, latency in ((120, True, 16), (240, False, 900), (360, True, 700), (480, True, 12)):
        evaluate(state, point(at, probes={"webapp": True, "dashboard": ok}, probe_ms={"webapp": latency}))
    assert state["baseline"]["webapp-ms"] == [16, 12]
    assert state["learning"]["load"]["samples"] == 2


def test_expected_sensor_states_stay_visible_without_repeating_unavailability():
    from hermes_cli.body import monitor, readiness, runner

    def sample(t, capture, drivers):
        readings = {"fans_rpm": {"fan0.sensor1": 0}} if drivers == "ok" else None
        hardware = {"environment": readings, "environment_status": drivers}
        item = point(t, hardware=hardware, npflog_status=capture, npflog=None if capture != "ok" else {},
                     npf_guard={})
        item["blind"] = runner._blind(item)
        return item

    initial = sample(120, "ok", "no_drivers")
    waiting = sample(240, "awaiting_header", "no_drivers")
    blocked = sample(360, "unavailable", "no_drivers")
    assert initial["blind"] == waiting["blind"] == []
    assert "no drivers registered" in " ".join(readiness.hardware_lines(initial["hardware"])).lower()
    prior = {"hardware": {"environment": None}, "blind": ["hardware.environment"]}
    events = monitor.changes({"last": prior}, initial, None)
    assert len(events) == 1 and "no registered environmental drivers" in events[0]
    assert monitor.changes({"last": initial}, waiting, None) == []
    assert monitor.changes({"last": waiting}, sample(360, "ok", "no_drivers"), None) == []
    restored = sample(360, "ok", "ok")
    assert monitor.changes({"last": waiting}, restored, None) == ["NetBSD environmental sensor readings are available."]
    assert "0 RPM" in " ".join(readiness.hardware_lines(restored["hardware"]))
    assert blocked["blind"] == ["npflog"]
    assert monitor.changes({"last": waiting}, blocked, None) == ["Unavailable sensors: npflog"]
    assert sample(480, "ok", "unavailable")["blind"] == ["hardware.environment"]
