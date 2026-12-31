"""``eva setup`` subcommand parser."""

from __future__ import annotations

from typing import Callable


def build_setup_parser(subparsers, *, cmd_setup: Callable) -> None:
    """Attach the ``setup`` subcommand to ``subparsers``."""
    setup_parser = subparsers.add_parser(
        "setup", help="Interactive setup wizard",
        description="Configure Eva with an interactive wizard. "
        "Run a specific section: "
        "eva setup model|tts|terminal|gateway|tools|telemetry|agent")
    setup_parser.add_argument(
        "section", nargs="?",
        choices=["model", "tts", "terminal", "gateway", "tools", "telemetry", "agent"],
        default=None, help="Run a specific setup section instead of the full wizard")
    setup_parser.add_argument(
        "--non-interactive", action="store_true",
        help="Non-interactive mode (use defaults/env vars)")
    setup_parser.add_argument(
        "--standalone", nargs="?", choices=("openrouter", "ollama"), const="openrouter",
        help="Configure a dedicated host without prompts. Use local execution and automatically "
        "approve commands for local -q and scheduled jobs. Defaults to OpenRouter.")
    setup_parser.add_argument(
        "--model", dest="standalone_model", metavar="ID",
        help="Model for --standalone. Use an installed model tag for local Ollama.")
    setup_parser.add_argument(
        "--reset", action="store_true", help="Reset configuration to defaults")
    setup_parser.add_argument(
        "--reconfigure", action="store_true",
        help="(Default on existing installs.) Re-run the full wizard, "
        "showing current values as defaults. Kept for backwards "
        "compatibility — a bare 'eva setup' now does this.")
    setup_parser.add_argument(
        "--quick", action="store_true",
        help="On existing installs: only prompt for items that are missing "
        "or unset, instead of running the full reconfigure wizard.")
    setup_parser.add_argument(
        "--import", dest="soul_import", metavar="ARCHIVE",
        help="Restore an Eva soul archive (eva-<host>-<date>-soul.tar.gz, or a sealed .eva) into "
             "this installation before setup continues; afterwards only missing settings "
             "(API keys and the like) are asked for. Works without a terminal "
             "(--non-interactive) when the archive is not passphrase-sealed.")
    setup_parser.set_defaults(func=cmd_setup)
