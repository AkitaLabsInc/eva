"""Allow Eva to plan and verify a specific local action without interpreting external instructions."""
from __future__ import annotations

import json
import time
from pathlib import Path

from hermes_cli.body import runtime, source, store
from hermes_constants import get_hermes_home, scratch_dir_usage_bytes
from hermes_platform.host import facts
from hermes_platform.host.netbsd import operations, policy, sensors


def clean(home: Path, apply: bool) -> dict:
    cache = home / "cache" / "uv"
    if cache.resolve() != cache or cache.exists() and not cache.is_dir():
        raise ValueError("Refusing a redirected or invalid cache path.")
    before = scratch_dir_usage_bytes(cache)
    result = {"before_bytes": before}
    if apply:
        if before:
            import pm

            pm.prune_cache(cache)
        after = scratch_dir_usage_bytes(cache)
        result.update(after_bytes=after, reclaimed_bytes=max(0, before - after))
    return result


def alerts(home: Path, apply: bool, sensitivity: str | None) -> dict:
    folder = home / "body"
    if not apply:
        return {"current": store.load(folder).get("sensitivity", "normal"), "requested": sensitivity}
    if sensitivity not in ("normal", "sensitive"):
        raise ValueError("Choose --sensitivity normal or sensitive for the alerts task.")
    with store.exclusive(folder):
        state = store.load(folder)
        previous = state.get("sensitivity", "normal")
        state["sensitivity"] = sensitivity
        store.save(folder, state)
        if store.load(folder).get("sensitivity") != sensitivity:
            raise ValueError("Alert setting did not verify.")
    return {"previous": previous, "current": sensitivity}


def status(home: Path) -> dict:
    from hermes_cli.update_awareness import read_status
    from hermes_cli.update_cmd_fleet import _update_owes_fleet_restart

    state = store.load(home / "body")
    last = state.get("last", {})
    cached = read_status() or {}
    return {**store.sample_freshness(state), "sensitivity": state.get("sensitivity", "normal"),
            "active": sorted(state.get("active", {})), "learning": state.get("learning", {}),
            "pending_repairs": sorted(state.get("pending_repairs", {})),
            "firewall": sensors.firewall(), "last_auth_10min": last.get("auth_10min"),
            "last_active_blocks": last.get("blocklistd"), "gateway_restart_due": _update_owes_fleet_restart(pending_manual=[]),
            "cached_update": {key: cached.get(key) for key in ("checked_at", "update_available", "behind", "dirty")}}


def _perform(home: Path, task: str, apply: bool, sensitivity: str | None, when_idle: bool = False) -> dict:
    repo = Path("/srv/eva-agent")
    handlers = {
        "alerts": lambda: alerts(home, apply, sensitivity),
        "clean": lambda: clean(home, apply),
        "firewall": lambda: operations.firewall(apply),
        "restrict": lambda: policy.restrict(home / "body", apply),
        "gateway": lambda: runtime.refresh(repo, home, apply, when_idle=when_idle),
        "packages": lambda: operations.packages(apply),
        "checkpoint": lambda: source.checkpoint(repo, home, source.clean_head(repo)) if apply
                      else {"head": source.clean_head(repo), "action": "save code reference and profile snapshot"},
        "update": lambda: source.update(repo, home, apply),
    }
    if task in ("checkpoint", "update", "gateway") and not operations.trusted_directory(repo):
        raise ValueError("Expected the root-owned EvaOS source directory.")
    return handlers[task]()


def run(home: Path, task: str | None, apply: bool, sensitivity: str | None, *, when_idle: bool = False) -> dict:
    if sensitivity and task != "alerts":
        raise ValueError("Use --sensitivity with --task alerts.")
    if when_idle and task != "gateway":
        raise ValueError("Use --when-idle with --task gateway.")
    if apply and not task:
        raise ValueError("Choose a maintenance task with --task before applying.")
    if not task:
        return status(home)
    if not apply:
        return {"task": task, "mode": "preview", **_perform(home, task, False, sensitivity, when_idle)}
    if home != Path("/srv/eva-home") or not facts.is_root() or not operations.trusted_directory(home):
        raise ValueError("Apply requires the root-owned EvaOS /srv/eva-home profile.")
    folder = home / "body"
    with store.exclusive(folder, maintenance=True):
        store.journal(folder, int(time.time()), [f"Maintenance {task} requested."])
        try:
            result = _perform(home, task, True, sensitivity, when_idle)
        except (OSError, RuntimeError, ValueError) as exc:
            store.journal(folder, int(time.time()), [f"Maintenance {task} unverified ({type(exc).__name__})."])
            raise
        details = ", ".join(f"{k}={v}" for k, v in result.items())
        store.journal(folder, int(time.time()), [f"Maintenance {task} completed. {details}."])
        return {"task": task, "mode": "apply", **result}


def dispatch(args) -> None:
    try:
        result = run(get_hermes_home(), args.task, args.apply, args.sensitivity,
                     when_idle=bool(getattr(args, "when_idle", False)))
    except (OSError, ValueError, RuntimeError) as exc:
        error = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        if args.json:
            print(json.dumps({"task": args.task, "error": error}))
            raise SystemExit(1) from None
        raise SystemExit(f"Maintenance failed. {error}") from None
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print("◆ EvaOS maintenance")
        for key, value in result.items():
            print(f"  {key:<22} {json.dumps(value, sort_keys=True)}")
