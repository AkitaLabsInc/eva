"""The top-level parser's help text must not trip the wrong-profile fallback warning.

``main._apply_profile_override`` builds the parser (``top_level_value_flag_sets``) before it
re-homes the process to the sticky ``active_profile``; a help string that resolved the home through
``get_hermes_home()`` printed ``[HERMES_HOME fallback] ... wrong profile`` on every ``hermes``
command for users of ``hermes profile use`` (#112319, also reported in #112839).
"""

from pathlib import Path

import pytest

from hermes_cli._parser import build_top_level_parser
from hermes_cli.subcommands.checkpoints import build_checkpoints_parser
from hermes_cli.subcommands.cron import build_cron_parser
from hermes_cli.subcommands.hooks import build_hooks_parser


@pytest.fixture
def sticky_profile_home(monkeypatch, tmp_path):
    import hermes_constants

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("HERMES_HOME", raising=False)
    root = tmp_path / ".hermes"
    (root / "profiles" / "coder").mkdir(parents=True)
    (root / "active_profile").write_text("coder\n", encoding="utf-8")
    monkeypatch.setattr(hermes_constants, "_profile_fallback_warned", False)
    return root


def test_building_the_parser_before_the_profile_override_stays_silent(sticky_profile_home, capsys):
    build_top_level_parser()

    assert "HERMES_HOME fallback" not in capsys.readouterr().err


def test_help_text_names_the_profile_config_once_the_process_is_re_homed(sticky_profile_home, monkeypatch):
    from hermes_cli._parser import _cfg_path

    monkeypatch.setenv("HERMES_HOME", str(sticky_profile_home / "profiles" / "coder"))

    assert _cfg_path() == "~/.hermes/profiles/coder/config.yaml"


@pytest.mark.parametrize("folder", [".eva", ".hermes", "profiles/ops%20team"])
def test_help_points_to_the_selected_home(folder, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / folder))
    parser, sub, _chat = build_top_level_parser()
    build_checkpoints_parser(sub)
    build_cron_parser(sub, cmd_cron=lambda _: None)
    build_hooks_parser(sub, cmd_hooks=lambda _: None)

    for args, path in (
        ([], "checkpoints/"),
        (["chat"], "config.yaml"),
        (["cron", "create"], "scripts/"),
        (["hooks"], "config.yaml"),
    ):
        with pytest.raises(SystemExit) as result:
            parser.parse_args([*args, "--help"])
        assert result.value.code == 0
        assert f"~/{folder}/{path}" in capsys.readouterr().out
