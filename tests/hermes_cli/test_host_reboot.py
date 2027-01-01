"""Behaviour contract for ``eva host reboot``: the operator-permitted self-reboot.

Permission lives in the profile (``body/reboot.allow``), granted with ``--allow`` and withdrawn
with ``--revoke``. A request is refused without it or while the gateway is running live work, and
otherwise journals the reason before running the platform's own shutdown command.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hermes_cli import host_cmd, host_reboot


def _args(**overrides) -> SimpleNamespace:
    defaults = {"body_action": "reboot", "json": False, "allow": False, "revoke": False, "reason": None}
    return SimpleNamespace(**{**defaults, **overrides})


def test_cli_reboot_refuses_without_the_operators_permission(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    with pytest.raises(SystemExit) as exc:
        host_cmd.cmd_host(_args())
    assert "eva host reboot --allow" in str(exc.value)


def test_allow_permits_and_revoke_withdraws(tmp_path):
    home = tmp_path
    assert not host_reboot.permitted(home)
    host_reboot.allow(home, now=1)
    assert host_reboot.permitted(home)
    assert (home / "body" / "reboot.allow").stat().st_mode & 0o077 == 0
    assert host_reboot.revoke(home) is True
    assert not host_reboot.permitted(home)
    assert host_reboot.revoke(home) is False


def test_request_journals_and_runs_the_platform_shutdown(tmp_path, monkeypatch):
    host_reboot.allow(tmp_path, now=1)
    monkeypatch.setattr(host_reboot, "live_sessions", lambda home: 0)
    monkeypatch.setattr(host_reboot, "shutdown_command", lambda: ["/sbin/shutdown", "-r", "now"])
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0)

    result = host_reboot.request("root filesystem needs journaling", home=tmp_path, run=fake_run)

    assert [command for command, _ in calls] == [["/sbin/shutdown", "-r", "now"]]
    assert calls[0][1]["check"] is False
    assert result["returncode"] == 0
    journal = (tmp_path / "body" / "journal.md").read_text(encoding="utf-8")
    assert "Reboot requested: root filesystem needs journaling." in journal


def test_request_refuses_while_the_gateway_has_live_work(tmp_path, monkeypatch):
    host_reboot.allow(tmp_path, now=1)
    monkeypatch.setattr(host_reboot, "live_sessions", lambda home: 2)
    calls = []

    with pytest.raises(ValueError, match="2 live session"):
        host_reboot.request("", home=tmp_path, run=lambda *a, **k: calls.append(a))

    assert calls == []
    assert not (tmp_path / "body" / "journal.md").exists()


def test_cli_allow_then_reboot_prints_the_result(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    host_cmd.cmd_host(_args(allow=True))
    assert "Self-reboot permitted" in capsys.readouterr().out

    calls = []
    monkeypatch.setattr(host_reboot, "request", lambda reason, **kwargs: calls.append(reason) or {
        "command": ["/sbin/shutdown", "-r", "now"], "reason": reason, "at": 1, "returncode": 0})
    host_cmd.cmd_host(_args(reason="kernel upgrade"))
    assert calls == ["kernel upgrade"]
    assert "Rebooting now: /sbin/shutdown -r now" in capsys.readouterr().out


def test_reboot_only_flags_are_refused_on_other_host_actions(capsys, monkeypatch):
    with pytest.raises(SystemExit, match="with host reboot"):
        host_cmd.cmd_host(_args(body_action="check", allow=True))
