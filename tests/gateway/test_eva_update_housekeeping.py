"""Gateway housekeeping wires Eva's self-update awareness to the detached CLI updater."""

import pytest

from gateway import code_skew, run
from gateway import slash_commands
from hermes_cli import update_awareness


def test_housekeeping_runs_update_check_with_the_gateway_updater(monkeypatch):
    calls = []
    monkeypatch.setattr(code_skew, "detect_code_skew", lambda: None)
    monkeypatch.setattr(update_awareness, "maybe_run_gateway_check", lambda **kwargs: calls.append(kwargs))
    run._housekeeping_eva_update_check()
    assert len(calls) == 1
    assert calls[0]["spawn_update_fn"] is run._spawn_gateway_self_update
    assert calls[0]["log"] is run.logger


def test_housekeeping_skips_while_the_checkout_moved_under_the_gateway(monkeypatch):
    calls = []
    monkeypatch.setattr(code_skew, "detect_code_skew", lambda: "HEAD moved")
    monkeypatch.setattr(update_awareness, "maybe_run_gateway_check", lambda **kwargs: calls.append(kwargs))
    run._housekeeping_eva_update_check()
    assert calls == []


def test_gateway_updater_passes_the_cli_and_output_paths(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(run, "_resolve_hermes_bin", lambda: ["python", "-m", "hermes_cli.main"])
    monkeypatch.setattr(
        slash_commands,
        "spawn_self_update",
        lambda hermes_cmd, output_path, exit_code_path: calls.append(
            (hermes_cmd, output_path, exit_code_path)
        ),
    )
    out, code = tmp_path / "out", tmp_path / "code"
    run._spawn_gateway_self_update(out, code)
    assert calls == [(["python", "-m", "hermes_cli.main"], out, code)]


def test_gateway_updater_refuses_when_the_cli_cannot_be_resolved(monkeypatch, tmp_path):
    monkeypatch.setattr(run, "_resolve_hermes_bin", lambda: None)
    with pytest.raises(RuntimeError, match="Eva CLI"):
        run._spawn_gateway_self_update(tmp_path / "out", tmp_path / "code")
