"""Tests for the feedback plugin (``plugins/feedback/``).

Covers the JSONL store and review summaries, the ``/feedback`` slash command, the
``eva feedback`` CLI subcommand, and bundled-plugin opt-in discovery.
"""

import importlib
import importlib.util
import sys
import types
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path, monkeypatch):
    hermes_home = tmp_path / ".hermes"
    hermes_home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(hermes_home))
    yield hermes_home


def _load_lib():
    repo_root = Path(__file__).resolve().parents[2]
    lib_path = repo_root / "plugins" / "feedback" / "feedback.py"
    spec = importlib.util.spec_from_file_location("feedback_lib_under_test", lib_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["feedback_lib_under_test"] = mod  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


def _load_plugin_init():
    repo_root = Path(__file__).resolve().parents[2]
    plugin_dir = repo_root / "plugins" / "feedback"
    spec = importlib.util.spec_from_file_location(
        "hermes_plugins.feedback",
        plugin_dir / "__init__.py",
        submodule_search_locations=[str(plugin_dir)],
    )
    if "hermes_plugins" not in sys.modules:
        ns = types.ModuleType("hermes_plugins")
        ns.__path__ = []
        sys.modules["hermes_plugins"] = ns
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "hermes_plugins.feedback"
    mod.__path__ = [str(plugin_dir)]
    sys.modules["hermes_plugins.feedback"] = mod
    # Drop the cached submodule from any earlier load so `from . import feedback` binds to this mod.
    sys.modules.pop("hermes_plugins.feedback.feedback", None)
    spec.loader.exec_module(mod)
    return mod


def test_weekly_feedback_limits_the_window_and_omits_chat_and_journal_content(_isolate_env):
    lib = _load_lib()
    now = datetime(2026, 12, 30, 12, tzinfo=UTC)
    lib.record("up", note="too old", now=now - timedelta(days=8))
    lib.record("down", note="missed the deadline", asked="private question", answer="private answer", now=now)
    body = _isolate_env / "body"
    body.mkdir()
    (body / "journal.md").write_text(
        "- 2026-12-10T11:00:00+00:00  Alert disk:/ (91).\n"
        "- 2026-12-29T11:00:00+00:00  Alert load (1.7). private evidence\n"
        "- 2026-12-29T12:00:00+00:00  Cleared load on a fresh reading.\n"
    )
    result = lib.weekly_review(now)
    assert result["feedback"] == {"up": 0, "down": 1}
    assert result["events"] == {"alerts": 1, "cleared": 1}
    assert "missed the deadline" in str(result) and "private" not in str(result)
    assert result["wakeAgent"] is True


def test_weekly_review_skips_empty_weeks_and_future_notes():
    lib = _load_lib()
    now = datetime(2026, 12, 30, 12, tzinfo=UTC)
    lib.record("up", note="from the future", now=now + timedelta(days=1))
    assert lib.weekly_review(now)["wakeAgent"] is False


class _FakeAgent:
    model = "deepseek/deepseek-chat"

    def __init__(self, messages):
        self._session_messages = messages


# ---------------------------------------------------------------------------
# Store
# ---------------------------------------------------------------------------


class TestStore:
    def test_record_then_load_roundtrip(self, _isolate_env):
        fb = _load_lib()
        fb.record("up", note="spot on", asked="why?", answer="because", session_id="s1", model="m")
        fb.record("down", note="too long")

        entries = fb.load()
        assert [e["verdict"] for e in entries] == ["up", "down"]
        assert entries[0]["note"] == "spot on"
        assert entries[0]["asked"] == "why?"
        assert entries[1]["model"] == ""
        assert (_isolate_env / "feedback.jsonl").exists()

    def test_record_rejects_unknown_verdict(self):
        fb = _load_lib()
        with pytest.raises(ValueError):
            fb.record("meh")

    def test_load_reads_after_torn_line(self, _isolate_env):
        fb = _load_lib()
        fb.record("up", note="kept")
        path = fb.feedback_path()
        path.write_text(path.read_text(encoding="utf-8") + '{"verdict": "down"\n', encoding="utf-8")
        assert [e["note"] for e in fb.load()] == ["kept"]

    def test_load_limit_returns_newest(self):
        fb = _load_lib()
        for i in range(5):
            fb.record("up", note=f"n{i}")
        assert [e["note"] for e in fb.load(limit=2)] == ["n3", "n4"]

    def test_summarize_filters_window_and_groups_models(self):
        fb = _load_lib()
        now = datetime(2026, 6, 1, tzinfo=UTC)
        old = now - timedelta(days=40)
        fb.record("down", note="stale", model="old-model", now=old)
        fb.record("up", model="a", now=now - timedelta(days=2))
        fb.record("down", note="too long", model="a", now=now - timedelta(days=1))

        summary = fb.summarize(days=30, now=now)
        assert (summary.up, summary.down) == (1, 1)
        assert [e["note"] for e in summary.notes] == ["too long"]
        assert summary.models == (("a", 1, 1),)

        text = fb.format_summary(summary)
        assert "1 👍 / 1 👎" in text
        assert "too long" in text
        assert "old-model" not in text

    def test_format_summary_when_empty(self):
        fb = _load_lib()
        text = fb.format_summary(fb.summarize())
        assert "0 👍 / 0 👎" in text
        assert "/feedback up" in text

    def test_format_list_shows_note_or_question(self):
        fb = _load_lib()
        fb.record("up", note="clear", now=datetime(2026, 6, 1, 12, tzinfo=UTC))
        fb.record("down", asked="what is the port?", now=datetime(2026, 6, 2, 12, tzinfo=UTC))
        lines = fb.format_list(fb.load()).splitlines()
        assert "2026-06-01 12:00" in lines[0] and "👍" in lines[0] and "clear" in lines[0]
        assert "👎" in lines[1] and "what is the port?" in lines[1]


class TestExcerpt:
    def test_takes_newest_matching_role_and_flattens_blocks(self):
        fb = _load_lib()
        messages = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": [{"type": "text", "text": "block one"}, {"type": "text", "text": "two"}]},
            {"role": "assistant", "content": "the\n  answer"},
        ]
        assert fb.last_message_excerpt(messages, "user") == "first"
        assert fb.last_message_excerpt(messages, "assistant") == "the answer"
        assert fb.last_message_excerpt([], "assistant") == ""

    def test_redacts_secrets_and_truncates(self):
        fb = _load_lib()
        secret = "sk-" + "proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz" + "0123456789"
        messages = [{"role": "user", "content": f"my key is {secret} " + "x" * 600}]
        out = fb.last_message_excerpt(messages, "user", limit=60)
        assert secret not in out
        assert len(out) == 60


# ---------------------------------------------------------------------------
# Slash command
# ---------------------------------------------------------------------------


class TestSlash:
    def test_up_records_note_and_session_context(self):
        pi = _load_plugin_init()
        agent = _FakeAgent([
            {"role": "user", "content": "what is left to do?"},
            {"role": "assistant", "content": "the cron job"},
        ])
        reply = pi._handle_slash("up saved me an hour", session_id="s9", platform="tui", session_agent=agent)
        assert "👍" in reply and "saved me an hour" in reply

        entry = pi.feedback.load()[-1]
        assert entry["verdict"] == "up"
        assert entry["note"] == "saved me an hour"
        assert entry["session_id"] == "s9"
        assert entry["platform"] == "tui"
        assert entry["model"] == "deepseek/deepseek-chat"
        assert entry["asked"] == "what is left to do?"
        assert entry["answer"] == "the cron job"

    @pytest.mark.parametrize("verb", ("bad", "👎", "-1"))
    def test_down_synonyms(self, verb):
        pi = _load_plugin_init()
        reply = pi._handle_slash(f"{verb} hedged")
        assert "👎" in reply
        assert pi.feedback.load()[-1]["verdict"] == "down"

    def test_bare_verdict_prompts_for_reason(self):
        pi = _load_plugin_init()
        reply = pi._handle_slash("down")
        assert "/feedback down <why>" in reply
        assert pi.feedback.load()[-1]["note"] == ""

    def test_unknown_subcommand_returns_help(self):
        pi = _load_plugin_init()
        reply = pi._handle_slash("shrug")
        assert "Unknown subcommand: shrug" in reply
        assert "up [why]" in reply

    def test_empty_args_returns_help(self):
        pi = _load_plugin_init()
        assert "up [why]" in pi._handle_slash("")

    def test_list_empty_and_populated(self):
        pi = _load_plugin_init()
        assert "No feedback recorded yet" in pi._handle_slash("list")
        pi._handle_slash("up good call")
        listed = pi._handle_slash("list 5")
        assert "👍" in listed and "good call" in listed
        assert "usage:" in pi._handle_slash("list nope")

    def test_summary_days_arg(self):
        pi = _load_plugin_init()
        pi._handle_slash("up great")
        out = pi._handle_slash("summary 7")
        assert "last 7 day(s)" in out
        assert "1 👍 / 0 👎" in out
        assert "usage:" in pi._handle_slash("summary zero")


# ---------------------------------------------------------------------------
# CLI subcommand
# ---------------------------------------------------------------------------


class TestCli:
    def _parse(self, argv):
        import argparse
        pi = _load_plugin_init()
        parser = argparse.ArgumentParser(prog="eva feedback")
        pi._cli_register(parser)
        args = parser.parse_args(argv)
        return pi, args

    def test_summary_dispatches(self, capsys):
        pi = _load_plugin_init()
        pi.feedback.record("down", note="wrong on pricing")

        parsed, args = self._parse(["summary", "--days", "3"])
        assert parsed._cli_dispatch(args) == 0
        out = capsys.readouterr().out
        assert "last 3 day(s)" in out and "wrong on pricing" in out

    def test_list_dispatches(self, capsys):
        pi = _load_plugin_init()
        pi.feedback.record("up", note="nice")

        parsed, args = self._parse(["list", "-n", "1"])
        assert parsed._cli_dispatch(args) == 0
        assert "nice" in capsys.readouterr().out

    def test_no_subcommand_prints_help(self, capsys):
        parsed, args = self._parse([])
        assert parsed._cli_dispatch(args) == 0
        assert "up [why]" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Bundled-plugin discovery
# ---------------------------------------------------------------------------


class TestBundledDiscovery:
    def _write_enabled_config(self, hermes_home, names):
        import hermes_yaml as yaml
        (hermes_home / "config.yaml").write_text(yaml.safe_dump({"plugins": {"enabled": list(names)}}))

    def test_discovered_but_not_loaded_by_default(self, _isolate_env):
        from hermes_cli import plugins as pmod
        mgr = pmod.PluginManager()
        mgr.discover_and_load()
        loaded = mgr._plugins["feedback"]
        assert loaded.manifest.source == "bundled"
        assert not loaded.enabled
        assert "feedback" not in mgr._plugin_commands

    def test_enabled_registers_slash_and_cli_commands(self, _isolate_env):
        from hermes_cli import plugins as pmod
        self._write_enabled_config(_isolate_env, ["feedback"])
        mgr = pmod.PluginManager()
        mgr.discover_and_load()
        loaded = mgr._plugins["feedback"]
        assert loaded.enabled, loaded.error
        assert "feedback" in mgr._plugin_commands
        assert mgr._plugin_commands["feedback"]["args_hint"].startswith("up|down")
        assert "feedback" in mgr._cli_commands
