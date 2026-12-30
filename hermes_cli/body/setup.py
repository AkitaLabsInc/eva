"""Preview, install and verify the EvaOS monitor with an explicit policy change."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ruamel.yaml.error import YAMLError

from hermes_cli import gateway_setup_service, rcd
from hermes_cli._startup_fast import project_root_str
from hermes_cli.body import store
from hermes_constants import get_hermes_home
from hermes_platform.host import facts
from hermes_platform.host.netbsd import appliance, operations

_TARGETS = {
    "gateway": "register and start the missing gateway at boot",
    "policy": "monitor policy in /etc/rc.conf.d/eva_body",
    "service": "startup order, live watchdog and daily review in /etc/rc.d/eva_body",
    "savecore": "compressed dumps in /etc/rc.conf.d/savecore",
    "archive": "private /srv/crash directory and space reserve",
    "schedule": "one two-minute entry in the root crontab",
}


def _installer(stage: str | None) -> appliance.Installer:
    if stage is not None:
        if not stage.strip() or facts.os_family() == "win32":
            raise ValueError("Use --stage with an existing POSIX staging directory.")
        target = Path(stage).resolve(strict=True)
        if not target.is_dir() or target == target.parent:
            raise ValueError("Choose an existing staging directory other than the filesystem root.")
        script = Path(project_root_str()) / "scripts/netbsd_body.sh"
        if not script.is_file():
            raise ValueError("Staging requires the Eva source checkout with scripts/netbsd_body.sh.")
        return appliance.Installer(script, target)

    if facts.os_family() != "netbsd":
        raise ValueError("Live setup requires NetBSD. Use --stage DIR for a local preview.")
    home = get_hermes_home()
    if home != Path("/srv/eva-home") or not facts.is_root() or not operations.trusted_directory(home):
        raise ValueError("Run as root with HERMES_HOME=/srv/eva-home on the prepared NetBSD appliance.")
    scripts = Path("/srv/eva-agent/scripts")
    for path in (home, scripts / "netbsd_body.sh", scripts / "netbsd/eva_body", scripts / "netbsd_tor.sh"):
        if path.resolve() != path:
            raise ValueError(f"Review the redirected appliance path {path}.")
        rcd._check_root_path(path)
    return appliance.Installer(scripts / "netbsd_body.sh", None)


def _gateway_status() -> str:
    service = rcd.installed_service(get_hermes_home())
    if service.installed():
        return "enabled" if service.enabled() else "disabled"
    try:
        choice = gateway_setup_service._recorded_choice()
    except YAMLError as exc:
        raise ValueError("Cannot read the saved gateway choice. Check the appliance profile.") from exc
    return "declined" if choice == "decline" else "missing"


def _apply(installer: appliance.Installer, policy: str, previous: str | None) -> None:
    if installer.stage is not None:
        installer.install(policy)
        return
    folder = get_hermes_home() / "body"
    with store.exclusive(folder, maintenance=True):
        if installer.policy() != previous:
            raise ValueError("The monitoring policy changed during preview. Run eva host setup again.")
        store.journal(folder, int(time.time()), [f"EvaOS setup requested with policy {policy}."])
        try:
            installer.install(policy)
            if _gateway_status() == "missing":
                raise ValueError("Gateway registration did not verify. Check eva gateway service-status --json.")
        except (OSError, ValueError, rcd.ServiceError):
            store.journal(folder, int(time.time()), ["EvaOS setup unverified. Inspect the installation."])
            raise
        store.journal(folder, int(time.time()), [f"EvaOS monitor files and schedule verified with policy {policy}."])


def configure(stage: str | None, policy: str | None, apply: bool) -> dict:
    installer = _installer(stage)
    previous = installer.policy()
    selected = policy or previous or "observe"
    changes = installer.changes(selected)
    gateway = _gateway_status() if installer.stage is None else None
    if gateway == "missing":
        changes.append("gateway")
    result = {"mode": "apply" if apply else "preview", "stage": str(installer.stage) if installer.stage else None,
              "previous_policy": previous, "policy": selected, "changes": changes, "verified": not changes,
              "gateway": gateway}
    if changes and apply:
        _apply(installer, selected, previous)
        result["verified"] = True
        if gateway == "missing":
            result["gateway"] = _gateway_status()
    return result


def _render(result: dict) -> list[str]:
    destination = result["stage"] or "NetBSD appliance"
    policy = result["policy"]
    lines = [f"◆ EvaOS setup · {result['mode']} · {destination}",
             f"  Monitoring       {result['previous_policy'] or 'new installation'} → {policy}"]
    if result["gateway"]:
        lines.append(f"  Gateway at boot  {result['gateway']}")
    if policy in ("inbox", "both"):
        lines.append("  Inbox summaries use the configured provider and may incur charges.")
    if policy in ("heal", "both"):
        lines.append("  Recovery can start an enabled service after two confirmed absences.")
    lines.extend(f"  • {_TARGETS[key]}" for key in result["changes"])
    if result["verified"]:
        lines.append("  Monitor files and schedule verified.")
        if not result["stage"]:
            lines.append("  Run eva host check to verify the running services.")
    else:
        if not result["stage"]:
            lines.append("  Apply runs gateway registration if missing, optional Tor setup and monitor startup.")
        lines.append("  Preview only. Repeat with --apply to install and verify.")
    return lines


def dispatch(args) -> None:
    try:
        result = configure(args.stage, args.policy, args.apply)
    except (OSError, ValueError, rcd.ServiceError) as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}))
            raise SystemExit(1) from None
        raise SystemExit(f"EvaOS setup failed. {exc}") from None
    print(json.dumps(result, indent=2, sort_keys=True) if args.json else "\n".join(_render(result)))
