"""``eva host`` subcommand parser."""

from __future__ import annotations

from typing import Callable


def build_host_parser(subparsers, *, cmd_host: Callable) -> None:
    """Attach the ``host`` subcommand to ``subparsers``."""
    host_parser = subparsers.add_parser(
        "host", help="Show this machine's body: identity and live vitals",
        description="Read-only report of this host's hardware identity and live CPU, memory, "
                    "disk, battery, thermal and network vitals")
    host_parser.add_argument(
        "--json", dest="json", action="store_true",
        help="Emit machine-readable JSON (identity + vitals) for scripts")
    host_parser.set_defaults(func=cmd_host)
