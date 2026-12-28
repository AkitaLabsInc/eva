"""Eva's GitHub self-update awareness: cadence gating, status receipts, safe self-apply."""

from __future__ import annotations

import os

import pytest

from hermes_cli import update_awareness as awareness

NOW = 1_700_000_000.0


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    import threading

    monkeypatch.setattr(awareness, "_tick_lock", threading.Lock())
    return tmp_path


def _config(values: dict[tuple[str, str], object] | None = None):
    values = values or {}

    def get(section: str, key: str):
        return values.get((section, key))

    return get


def _available(**overrides):
    result = {
        "supported": True,
        "updateAvailable": True,
        "behind": 2,
        "currentSha": "a" * 40,
        "targetSha": "b" * 40,
        "currentBranch": "main",
        "branch": "main",
        "dirty": False,
        "held": None,
        "commits": [{"sha": "b" * 40, "subject": "fix: one"}, {"subject": "fix: two"}],
    }
    result.update(overrides)
    return result


def _check(result):
    calls = []

    def check_fn(**kwargs):
        calls.append(kwargs)
        return result

    check_fn.calls = calls
    return check_fn


@pytest.mark.parametrize(
    "values,expected",
    [
        ({}, (True, True, 24.0)),
        ({("updates", "check"): False}, (False, True, 24.0)),
        ({("updates", "auto_apply"): False}, (True, False, 24.0)),
        ({("updates", "check_interval_hours"): 0}, (True, True, 0.0)),
        ({("updates", "check_interval_hours"): "bad"}, (True, True, 24.0)),
    ],
)
def test_config_defaults_and_overrides(home, values, expected):
    config = _config(values)
    assert (
        awareness.updates_check_enabled(config),
        awareness.auto_apply_enabled(config),
        awareness.check_interval_hours(config),
    ) == expected


def test_an_unreadable_config_never_opts_in(home):
    (home / "config.yaml").write_text("updates: [unclosed\n", encoding="utf-8")
    assert awareness.updates_check_enabled() is False
    assert awareness.auto_apply_enabled() is False


def test_cadence_uses_the_last_run_marker(home):
    marker = awareness._marker_path()
    marker.parent.mkdir(parents=True)
    marker.write_text("x\n", encoding="utf-8")
    os.utime(marker, (NOW - 23 * 3600, NOW - 23 * 3600))
    assert awareness.check_due(now=NOW, config_get=_config()) is False
    assert awareness.check_due(now=NOW + 2 * 3600, config_get=_config()) is True
    assert awareness.check_due(now=NOW + 2 * 3600, interval_hours=0) is False


def test_disabled_check_and_not_due_ticks_do_nothing(home):
    check = _check(_available())
    assert awareness.run_scheduled_check(
        check_fn=check, now=NOW, config_get=_config({("updates", "check"): False})
    ) is None
    assert check.calls == []

    marker = awareness._marker_path()
    marker.parent.mkdir(parents=True)
    marker.write_text("x\n", encoding="utf-8")
    os.utime(marker, (NOW, NOW))
    assert awareness.run_scheduled_check(check_fn=check, now=NOW + 60, config_get=_config()) is None
    assert check.calls == []
    assert awareness.read_status() is None


def test_interval_zero_disables_scheduled_checks(home):
    check = _check(_available())
    config = _config({("updates", "check_interval_hours"): 0})
    assert awareness.run_scheduled_check(check_fn=check, now=NOW, config_get=config) is None
    assert check.calls == []


def test_available_update_is_normalised_persisted_and_auto_applied(home):
    spawned = []
    check = _check(_available())

    def spawn(output_path, exit_code_path):
        spawned.append((output_path, exit_code_path))

    status = awareness.run_scheduled_check(
        check_fn=check,
        spawn_update_fn=spawn,
        now=NOW,
        config_get=_config({("updates", "check_interval_hours"): 1}),
    )
    assert check.calls == [{"passive": True, "force": True}]
    assert spawned and spawned[0][0].name == "update-output.txt"
    assert spawned[0][1].name == "update-exit-code"
    assert status["update_available"] is True
    assert status["apply"] == "spawned"
    assert status["output_path"] == str(spawned[0][0])
    assert status["exit_code_path"] == str(spawned[0][1])
    assert status["behind"] == 2
    assert status["commits"] == ["fix: one", "fix: two"]
    assert status["checked_ts"] == NOW

    persisted = awareness.read_status()
    assert persisted == status
    assert awareness._claim_path().exists()


@pytest.mark.parametrize(
    "overrides,values,apply_state",
    [
        ({"dirty": True}, {}, "dirty-tree"),
        ({"held": "release downgrade guard"}, {}, "held"),
        ({}, {("updates", "auto_apply"): False}, "disabled"),
    ],
)
def test_unsafe_or_disabled_auto_apply_never_spawns(home, overrides, values, apply_state):
    spawned = []
    status = awareness.run_scheduled_check(
        check_fn=_check(_available(**overrides)),
        spawn_update_fn=lambda *paths: spawned.append(paths),
        now=NOW,
        config_get=_config(values),
    )
    assert spawned == []
    assert status["apply"] == apply_state
    assert awareness.read_status()["apply"] == apply_state


def test_update_in_progress_defers_auto_apply(home, monkeypatch):
    monkeypatch.setattr(awareness, "_update_busy", lambda: True)
    spawned = []
    status = awareness.run_scheduled_check(
        check_fn=_check(_available()),
        spawn_update_fn=lambda *paths: spawned.append(paths),
        now=NOW,
        config_get=_config(),
    )
    assert spawned == []
    assert status["apply"] == "update-in-progress"


def test_up_to_date_check_records_a_none_receipt(home):
    spawned = []
    status = awareness.run_scheduled_check(
        check_fn=_check({"supported": True, "updateAvailable": False}),
        spawn_update_fn=lambda *paths: spawned.append(paths),
        now=NOW,
        config_get=_config(),
    )
    assert spawned == []
    assert status["update_available"] is False
    assert status["apply"] == "none"
    assert awareness.read_status()["supported"] is True


def test_spawn_failure_releases_the_claim_and_is_recorded(home):
    def spawn(*_paths):
        raise RuntimeError("detached launch failed")

    status = awareness.run_scheduled_check(
        check_fn=_check(_available()),
        spawn_update_fn=spawn,
        now=NOW,
        config_get=_config(),
    )
    assert status["apply"] == "spawn-failed"
    assert "detached launch failed" in status["apply_error"]
    assert not awareness._claim_path().exists()
    assert awareness.read_status()["apply"] == "spawn-failed"


def test_state_dir_failure_releases_the_claim(home, monkeypatch):
    def fail_dir():
        raise OSError("read-only home")

    monkeypatch.setattr(awareness, "_state_dir_write", fail_dir)
    status = awareness.run_scheduled_check(
        check_fn=_check(_available()),
        spawn_update_fn=lambda *_paths: None,
        now=NOW,
        config_get=_config(),
    )
    assert status["apply"] == "spawn-failed"
    assert "read-only home" in status["apply_error"]
    assert not awareness._claim_path().exists()


def test_a_fresh_claim_blocks_until_it_expires(home):
    first = awareness._claim_spawn(NOW)
    assert first is not None
    assert awareness._claim_spawn(NOW + 10) is None
    assert awareness._claim_spawn(NOW + awareness._SPAWN_CLAIM_SECONDS + 1) is not None


def test_check_failure_is_persisted_without_raising(home):
    def fail(**_kwargs):
        raise OSError("GitHub unreachable")

    status = awareness.run_scheduled_check(
        check_fn=fail, now=NOW, config_get=_config()
    )
    assert status["apply"] == "check-failed"
    assert "GitHub unreachable" in status["error"]
    assert awareness.read_status()["apply"] == "check-failed"
    assert awareness._marker_path().exists()


def test_gateway_entry_point_never_raises(home, monkeypatch):
    def fail(**_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(awareness, "run_scheduled_check", fail)
    assert awareness.maybe_run_gateway_check() is None


def test_read_status_ignores_corrupt_receipts(home):
    directory = awareness._status_path().parent
    directory.mkdir(parents=True)
    awareness._status_path().write_text("{not json", encoding="utf-8")
    assert awareness.read_status() is None


def test_spawn_self_update_passes_yes_to_the_gateway_updater(monkeypatch):
    from gateway import slash_commands

    calls = []
    monkeypatch.setattr(
        slash_commands,
        "_spawn_detached_update",
        lambda hermes_cmd, output_path, exit_code_path, extra_args=(): calls.append(
            (hermes_cmd, output_path, exit_code_path, extra_args)
        ),
    )
    slash_commands.spawn_self_update(
        ["python", "-m", "hermes_cli.main"], "/tmp/out", "/tmp/code"
    )
    assert calls[0][3] == ("--yes",)
