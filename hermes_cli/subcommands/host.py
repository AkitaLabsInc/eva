"""``eva host`` subcommand parser."""

from __future__ import annotations

from typing import Callable


def build_host_parser(subparsers, *, cmd_host: Callable) -> None:
    """Attach the ``host`` subcommand to ``subparsers``."""
    host_parser = subparsers.add_parser(
        "host", help="Show this machine's body: identity and live vitals",
        description="Show live vitals. On NetBSD, check EvaOS readiness, record samples or inspect history and crashes.")
    host_parser.add_argument(
        "--json", dest="json", action="store_true",
        help="Emit machine-readable JSON (identity + vitals) for scripts")
    host_parser.add_argument("body_action", nargs="?", choices=("check", "sample", "boot", "shutdown", "history", "autopsy"),
                             help="Use check for read-only EvaOS diagnostics. Omit for live vitals.")
    host_parser.add_argument("--limit", type=int, default=30, help="Recent events and samples for history (1–240)")
    host_parser.add_argument("--heal", action="store_true", help="Start missing enabled Eva services after verification")
    host_parser.add_argument("--inbox", action="store_true", help="Queue a self-healing Inbox summary on alert changes")
    host_parser.set_defaults(func=cmd_host)
