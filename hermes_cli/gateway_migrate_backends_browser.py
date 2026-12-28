"""Browser access for a backend move.

After a move the old backend's address is served by the gateway's Webapp (the browser version of Hermes
Desktop), so the Web Dashboard's own pages are not served there. On a loopback address that asks for no
sign-in the Webapp opens only through the one-use link ``hermes webapp`` hands the browser. Each line says
only what the plan's fields make certain for this plan.
"""

from __future__ import annotations

from pathlib import Path

# Old manifests can contain a local registration file in their rollback set.
REGISTRATION = "webapp/sign-in-registration.json"

#: The Web Dashboard's main pages, named as its navigation labels them (``web/src/App.tsx``).
DASHBOARD_PAGES = ("Sessions", "Analytics", "Logs", "Cron", "Skills", "Plugins", "MCP", "Channels",
                   "Pairing", "Config", "Keys", "System")


def launch_link_only(plan) -> bool:
    """Whether the address the Webapp takes will open only through ``hermes webapp``: that bind (with the
    public URL the move copies, if any) leaves the gateway's sign-in gate off. Decided from the address
    the Webapp will serve, never from the old backend's sign-in state. False without an address."""
    from hermes_cli.web_server_boundary import public_hosts_engage_gate, public_url_hosts, should_require_auth
    if plan.new_host is None:
        return False
    return not (should_require_auth(plan.new_host) or public_hosts_engage_gate(public_url_hosts(plan.public_url or "")))


def _way_in(plan, hermes: str) -> list[str]:
    """How a browser gets in afterwards, or nothing where the plan cannot tell (no address)."""
    if plan.new_host is None:
        return []
    if launch_link_only(plan):
        return [f"No sign-in is set up on this loopback address, so typing or reloading it does not open the "
                f"Webapp: run `{hermes} webapp` on this computer, which opens it through a one-use link."]
    return ["Each browser signs in once more (new cookies)."]


def after_move_lines(plan, hermes: str, old: str) -> list[str]:
    """The plan text's closing lines: what a browser gets at the address afterwards, what is not served
    there, how to get in, and how to keep the Web Dashboard. *hermes* is the command typed for this home,
    *old* the address the Webapp takes. The restore command is named only for a
    move this command carries out and records, never beside steps to follow by hand."""
    pages = f"the Web Dashboard's pages ({', '.join(DASHBOARD_PAGES)} and its other pages)"
    first = (f"{old} serves the Webapp (the browser version of Hermes Desktop); {pages} are not served at "
             f"that address.")
    if plan.unsupported:
        keep = "To keep the Web Dashboard at this address, do not carry out the move."
    else:
        keep = (f"To keep the Web Dashboard at this address, do not move it. After a finished move, "
                f"`{hermes} gateway migrate --backends --restore` puts the old backend back on its address.")
    return ["  After a move, in the browser:",
            *[f"    • {line}" for line in (first, *_way_in(plan, hermes))],
            "    • Old-protocol WebSocket clients and loopback page-token clients stop working.", f"    • {keep}"]


def register_sign_in(home: Path, callback: str) -> str:
    return "Use hermes webapp password to set up local sign-in."
