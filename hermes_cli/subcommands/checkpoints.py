"""``eva checkpoints`` subcommand parser."""

from __future__ import annotations

from hermes_cli.subcommands._shared import home_for_help


def build_checkpoints_parser(subparsers) -> None:
    """Attach the ``checkpoints`` subcommand to ``subparsers``."""
    checkpoints_parser = subparsers.add_parser(
        "checkpoints", help=f"Inspect, prune, or clear {home_for_help()}/checkpoints/",
        description="Manage the snapshots Eva takes before file edits and terminal commands. "
        "Check disk usage, prune old checkpoints, or clear the checkpoint store.")
    from hermes_cli.checkpoints import register_cli as _register_checkpoints_cli
    _register_checkpoints_cli(checkpoints_parser)
