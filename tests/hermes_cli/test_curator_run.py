"""Tests for the Eva curator CLI."""

from __future__ import annotations

from types import SimpleNamespace

from hermes_cli import curator as curator_cli


def _args(**kwargs):
    values = {
        "dry_run": False,
        "synchronous": False,
        "background": False,
    }
    values.update(kwargs)
    return SimpleNamespace(**values)


def test_run_defaults_to_synchronous(monkeypatch, capsys):
    import agent.curator as curator_state

    calls = []
    monkeypatch.setattr(curator_state, "is_enabled", lambda: True)
    monkeypatch.setattr(
        curator_state,
        "run_curator_review",
        lambda **kwargs: calls.append(kwargs) or {"auto_transitions": {}},
    )

    assert curator_cli._cmd_run(_args()) == 0

    assert calls[0]["synchronous"] is True
    assert calls[0]["dry_run"] is False
    assert "background" not in capsys.readouterr().out


def test_backup_and_restore_preview_point_to_the_active_skills(monkeypatch, tmp_path, capsys):
    home = tmp_path / "Eva profile"
    skills = home / "skills"
    skills.mkdir(parents=True)
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setattr(curator_cli, "_confirm", lambda prompt: False)

    assert curator_cli._cmd_backup(_args()) == 0
    (snapshot,) = (skills / ".curator_backups").iterdir()
    assert str(snapshot) in capsys.readouterr().out
    assert curator_cli._cmd_rollback(_args()) == 1
    assert str(skills) in capsys.readouterr().out
