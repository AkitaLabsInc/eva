"""``eva diagnose`` subcommand parser."""

from __future__ import annotations

from typing import Callable

from hermes_cli.subcommands._shared import add_json_flag


def cmd_diagnose_lazy(args):
    """``eva diagnose`` handler; diagnose_cmd imports only when the subcommand runs."""
    from hermes_cli.diagnose_cmd import cmd_diagnose

    return cmd_diagnose(args)


def build_diagnose_parser(subparsers, *, cmd_diagnose: Callable) -> None:
    """Attach the ``diagnose`` subcommand to ``subparsers``."""
    parser = subparsers.add_parser(
        "diagnose",
        help="Diagnose host logs, services, security signals and update state",
        description=(
            "Read-only diagnosis of collected host evidence (kernel/system logs, failed "
            "services, auth failures, firewall state, pending updates, security advisories and "
            "Eva logs). Findings are deterministic and log text is treated as untrusted data. "
            "--remember/--resolve write an opt-in per-profile incident ledger."
        ),
    )
    add_json_flag(parser, "Emit machine-readable JSON for scripts")
    parser.add_argument(
        "--since",
        default="24h",
        metavar="AGE",
        help="Evidence window for time-stamped sources (e.g. 30m, 1h, 2d; default: 24h)",
    )
    parser.add_argument(
        "--remember",
        action="store_true",
        help="Record this scan's findings in the active profile's diagnosis ledger",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        help="Show recorded incidents for the active profile instead of scanning",
    )
    parser.add_argument(
        "--resolve",
        metavar="FINGERPRINT",
        help="Mark a recorded incident resolved (optional --note stores sanitized context)",
    )
    parser.add_argument(
        "--note",
        metavar="TEXT",
        help="Resolution note for --resolve (sanitized, max 300 chars)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum incidents shown by --history (default: 20)",
    )
    parser.set_defaults(func=cmd_diagnose)
