"""Shared argparse helpers for the ``hermes_cli/subcommands/*`` builders.

Import-cycle-free (no ``main`` import); ``main.py`` re-exports for compatibility.
"""

from __future__ import annotations

import argparse
import sys

from hermes_cli._parser import command_argv


def add_plugin_children(name: str, parser: argparse.ArgumentParser, commands=None) -> None:
    """Only discover extensions for group help or a new subcommand, keeping setup lazy."""
    argv = command_argv(sys.argv[1:])
    if len(argv) < 2 or argv[0] != name:
        return
    word = argv[1]
    if word.startswith("-") and word not in ("-h", "--help"):
        return
    if commands is not None and word in commands.choices:
        return

    from hermes_cli import plugins
    from hermes_cli.plugin_sdk.cli import extend_group

    plugins.discover_plugins()
    entry = plugins.get_plugin_manager()._cli_commands.get(name)
    if entry and entry.get("actions"):
        extend_group(parser, commands, entry["actions"])


def add_accept_hooks_flag(parser: argparse.ArgumentParser) -> None:
    """Attach ``--accept-hooks`` (shared by every agent subparser so it works in any position)."""
    parser.add_argument(
        "--accept-hooks", action="store_true", default=argparse.SUPPRESS,
        help="Auto-approve unseen shell hooks without a TTY prompt "
            "(equivalent to HERMES_ACCEPT_HOOKS=1 / hooks_auto_accept: true).")


def add_yes_flag(parser: argparse.ArgumentParser, help: str = "Skip confirmation prompt") -> None:
    """Attach ``--yes/-y`` (store_true) with the given help text."""
    parser.add_argument("--yes", "-y", action="store_true", help=help)


def add_json_flag(parser: argparse.ArgumentParser, help: str) -> None:
    """Attach ``--json`` (store_true) with the given help text."""
    parser.add_argument("--json", action="store_true", help=help)
