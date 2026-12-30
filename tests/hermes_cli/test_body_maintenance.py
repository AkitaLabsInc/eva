"""EvaOS maintenance plans are data. Only explicit operations can mutate the appliance."""
from __future__ import annotations

import argparse
import json
import subprocess

import pytest


def test_host_apply_requires_an_explicit_maintenance_task():
    from hermes_cli.host_cmd import cmd_host
    from hermes_cli.subcommands.host import build_host_parser

    parser = argparse.ArgumentParser()
    build_host_parser(parser.add_subparsers(), cmd_host=cmd_host)
    for tokens in (["--apply"], ["sample", "--task", "clean"], ["maintain", "--apply"],
                   ["maintain", "--task", "alerts", "--apply"]):
        with pytest.raises(SystemExit):
            cmd_host(parser.parse_args(["host", *tokens]))


def test_real_git_checkpoint_keeps_user_edits_and_rejects_redirects(tmp_path):
    from hermes_cli.body import source

    repo = tmp_path / "checkout"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", "https://github.com/AkitaLabsInc/eva.git")
    git("-c", "user.name=Eva", "-c", "user.email=eva@example.org", "commit", "--allow-empty", "-qm", "Base")
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text("model: {}\n")
    head = source.clean_head(repo)
    assert head == git("rev-parse", "HEAD")
    result = source.checkpoint(repo, home, head)
    assert git("rev-parse", result["ref"]) == head
    assert (home / "state-snapshots" / result["snapshot"] / "config.yaml").read_text() == "model: {}\n"
    marker = repo / "local.py"
    marker.write_text("change")
    with pytest.raises(ValueError):
        source.clean_head(repo)
    assert marker.read_text() == "change"
    marker.unlink()
    git("remote", "set-url", "--add", "--push", "origin", "https://example.org/other.git")
    with pytest.raises(ValueError):
        source.clean_head(repo)


def test_update_requires_proven_ancestry_and_verifies_the_checkout(monkeypatch, tmp_path):
    from hermes_cli.body import source

    calls = []
    base, tip = "1" * 40, "2" * 40
    monkeypatch.setattr(source, "clean_head", lambda repo: base)
    monkeypatch.setattr(source, "remote_tip", lambda repo: tip)
    monkeypatch.setattr(source, "fast_forward", lambda *args: False)
    monkeypatch.setattr(source, "apply_update", lambda *args: calls.append("update"))
    monkeypatch.setattr(source, "checkpoint", lambda *args: calls.append("save") or {})
    assert source.update(tmp_path, tmp_path, False)["target"] == tip
    with pytest.raises(ValueError):
        source.update(tmp_path, tmp_path, True)
    assert not calls
    monkeypatch.setattr(source, "fast_forward", lambda *args: True)
    with pytest.raises(ValueError):
        source.update(tmp_path, tmp_path, True)
    assert calls == ["save", "update"]


def test_clean_uses_only_the_pm_cache_and_reports_measured_bytes(tmp_path, monkeypatch):
    from hermes_cli.body import maintenance
    import pm

    cache = tmp_path / "cache" / "uv"
    cache.mkdir(parents=True)
    (cache / "unused").write_bytes(b"abc")
    (tmp_path / "config.yaml").write_text("private")
    monkeypatch.setattr(pm, "prune_cache", lambda path: (path / "unused").unlink())
    assert maintenance.clean(tmp_path, False)["before_bytes"] == 3
    assert (cache / "unused").exists()
    assert maintenance.clean(tmp_path, True)["reclaimed_bytes"] == 3
    assert (tmp_path / "config.yaml").exists()
    cache.rmdir()
    cache.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        maintenance.clean(tmp_path, True)


def test_alert_sensitivity_is_persistent_without_replacing_active_incidents(tmp_path):
    from hermes_cli.body import maintenance, store

    folder = tmp_path / "body"
    folder.mkdir()
    incident = {"auth": {"since": 90, "value": 5}}
    store.save(folder, {"active": incident})
    maintenance.alerts(tmp_path, False, "sensitive")
    assert "sensitivity" not in store.load(folder)
    maintenance.alerts(tmp_path, True, "sensitive")
    assert store.load(folder) == {"active": incident, "sensitivity": "sensitive"}
    assert "private" not in json.dumps(store.history(folder, 5))


def test_refresh_waits_for_verified_idle_work_and_checks_the_new_gateway(monkeypatch, tmp_path):
    from hermes_cli.body import runtime

    old, tip = "1" * 40, "2" * 40
    current = {"pid": 71, "code_sha": old, "active_agents": 0, "active_work": None, "restart_requested": False}
    events = []
    monkeypatch.setattr(runtime.source, "clean_head", lambda repo: tip)
    monkeypatch.setattr(runtime, "worker", lambda home: current)
    monkeypatch.setattr(runtime, "drain", lambda pid: events.append(pid))
    monkeypatch.setattr(runtime, "verify", lambda *args: events.append("verified") or 73)
    assert runtime.refresh(tmp_path, tmp_path, False)["action"] == "drain"
    for changes in ({"active_agents": 1}, {"active_work": ["cron"]}, {"restart_requested": True},
                    {"active_agents": None}, {"active_work": [], "active_agents": -1}):
        with monkeypatch.context() as m:
            m.setattr(runtime, "worker", lambda home: {**current, **changes})
            with pytest.raises(ValueError):
                runtime.refresh(tmp_path, tmp_path, True)
    assert not events
    assert runtime.refresh(tmp_path, tmp_path, True)["pid"] == 73
    assert events == [71, "verified"]
    current["code_sha"] = tip
    assert runtime.refresh(tmp_path, tmp_path, True)["action"] == "none"
    assert len(events) == 2


def test_gateway_replacement_requires_new_pid_expected_code_and_listener(monkeypatch, tmp_path):
    from hermes_cli.body import runtime

    states = iter([{"pid": 7, "code_sha": "tip"}, {"pid": 8, "code_sha": "old"},
                   {"pid": 8, "code_sha": "tip"}, {"pid": 8, "code_sha": "tip"}])
    probes = iter([False, True])
    monkeypatch.setattr(runtime, "worker", lambda home: next(states))
    monkeypatch.setattr(runtime, "web_ready", lambda home: next(probes))
    monkeypatch.setattr(runtime.time, "sleep", lambda seconds: None)
    assert runtime.verify(tmp_path, 7, "tip") == 8
