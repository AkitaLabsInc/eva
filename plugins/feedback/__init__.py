"""feedback plugin — record whether Eva's last answer helped, and review the patterns.

``/feedback up [why]`` / ``/feedback down [why]`` store one line in ``$HERMES_HOME/feedback.jsonl``
(verdict, the user's reason, excerpts of what was asked and answered, session, platform, model).
``/feedback list`` and ``/feedback summary [days]`` read it back in-session; ``eva feedback summary
--days 30`` is the headless form a scheduled review runs, so the review reads the user's own words
about what missed ("too long", "hedged when I wanted a call") instead of guessing.
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Optional

from . import feedback as fb

_VERB_TO_VERDICT = {
    "up": "up", "good": "up", "👍": "up", "+1": "up",
    "down": "down", "bad": "down", "👎": "down", "-1": "down",
}

_HELP_TEXT = """\
/feedback — tell future-Eva whether an answer was right

  up [why]         this answer helped
  down [why]       this answer missed — say why
  list [n]         last n verdicts (default 10)
  summary [days]   tallies + notes over the last days (default 30)

Verdicts go to $HERMES_HOME/feedback.jsonl; scheduled reviews read them.
"""


def _positive_int(text: str, default: int) -> Optional[int]:
    if not text:
        return default
    try:
        value = int(text)
    except ValueError:
        return None
    return value if value > 0 else None


def _record_verdict(
    verdict: str, note: str, session_id: str, platform: Optional[str], session_agent: Any
) -> str:
    messages = getattr(session_agent, "_session_messages", None) or []
    entry = fb.record(
        verdict,
        note=note,
        asked=fb.last_message_excerpt(messages, "user"),
        answer=fb.last_message_excerpt(messages, "assistant"),
        session_id=session_id,
        platform=platform or "",
        model=str(getattr(session_agent, "model", "") or ""),
    )
    glyph = "👍" if verdict == "up" else "👎"
    if entry["note"]:
        return f"{glyph} recorded — {entry['note']}"
    return f"{glyph} recorded. Add a reason next time: `/feedback {verdict} <why>`"


def _list_text(arg: str) -> str:
    limit = _positive_int(arg, 10)
    if limit is None:
        return "usage: /feedback list [n]"
    entries = fb.load(limit=limit)
    if not entries:
        return "No feedback recorded yet. After an answer: `/feedback up [why]` or `/feedback down [why]`."
    return fb.format_list(entries)


def _summary_text(arg: str) -> str:
    days = _positive_int(arg, 30)
    if days is None:
        return "usage: /feedback summary [days]"
    return fb.format_summary(fb.summarize(days))


def _handle_slash(
    raw_args: str,
    session_id: str = "",
    platform: Optional[str] = None,
    session_agent: Any = None,
) -> str:
    parts = raw_args.strip().split(None, 1)
    verb = parts[0].lower() if parts else ""
    rest = parts[1].strip() if len(parts) > 1 else ""
    if verb in _VERB_TO_VERDICT:
        return _record_verdict(_VERB_TO_VERDICT[verb], rest, session_id, platform, session_agent)
    if verb == "list":
        return _list_text(rest)
    if verb == "summary":
        return _summary_text(rest)
    if verb in {"", "help", "-h", "--help"}:
        return _HELP_TEXT
    return f"Unknown subcommand: {verb}\n\n{_HELP_TEXT}"


def _cli_register(parser: argparse.ArgumentParser) -> None:
    subs = parser.add_subparsers(dest="feedback_command")
    subs.add_parser("review", help="Seven days of feedback and host event counts as JSON")
    p_list = subs.add_parser("list", help="Show recent verdicts")
    p_list.add_argument("-n", "--limit", type=int, default=10, help="How many entries (default 10)")
    p_summary = subs.add_parser("summary", help="Tallies and notes over a time window")
    p_summary.add_argument("--days", type=int, default=30, help="Window in days (default 30)")


def _cli_dispatch(args: argparse.Namespace) -> int:
    sub = getattr(args, "feedback_command", None)
    if sub == "list":
        print(_list_text(str(args.limit)))
    elif sub == "summary":
        print(_summary_text(str(args.days)))
    elif sub == "review":
        print(json.dumps(fb.weekly_review()))
    else:
        print(_HELP_TEXT)
    return 0


def register(ctx) -> None:
    ctx.register_command(
        "feedback",
        handler=_handle_slash,
        description="Record whether Eva's last answer helped and review the patterns.",
        args_hint="up|down [why] | list [n] | summary [days]",
    )
    ctx.register_cli_command(
        name="feedback",
        help="Record and review feedback on answers",
        setup_fn=_cli_register,
        handler_fn=_cli_dispatch,
    )
