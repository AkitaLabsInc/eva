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
        help="Emit machine-readable JSON (identity, vitals, telemetry, logs, watch) for scripts")
    host_parser.add_argument("body_action", nargs="?", choices=(
        "setup", "check", "maintain", "sample", "boot", "shutdown", "reboot", "history", "autopsy", "watch", "watchdog",
        "review", "selfcheck", "monitor"),
        help="Inspect the daily review, read the self-check note, watch live readings or record a host-watch sample (monitor). The watchdog runs under rc.d. Omit for current vitals.")
    host_parser.add_argument("--policy", choices=("observe", "heal", "inbox", "both"),
                             help="Setup policy. Preserve the installed policy or observe on a new system.")
    host_parser.add_argument("--stage", metavar="DIR", help="Preview or stage setup in a POSIX directory without live services")
    host_parser.add_argument("--limit", type=int, default=30, help="Samples for watch or history (1–240)")
    host_parser.add_argument("--heal", action="store_true", help="Start missing enabled Eva services after verification")
    host_parser.add_argument("--inbox", action="store_true", help="Queue a self-healing Inbox summary on alert changes")
    host_parser.add_argument("--task", choices=("alerts", "checkpoint", "clean", "firewall", "restrict", "gateway", "packages", "update"),
                             help="Preview an EvaOS maintenance task. Omit for local status.")
    host_parser.add_argument("--sensitivity", choices=("normal", "sensitive"), help="Set the alerts task's thresholds")
    host_parser.add_argument("--when-idle", dest="when_idle", action="store_true",
                             help="With maintain --task gateway: restart once the gateway has no active turn")
    host_parser.add_argument("--apply", action="store_true", help="Perform and verify setup or the selected maintenance task")
    host_parser.add_argument("--allow", action="store_true", help="With host reboot: allow Eva to restart this host")
    host_parser.add_argument("--revoke", action="store_true", help="With host reboot: withdraw that permission")
    host_parser.add_argument("--reason", metavar="TEXT", help="With host reboot: journal note for the reboot")
    host_parser.set_defaults(func=cmd_host)
