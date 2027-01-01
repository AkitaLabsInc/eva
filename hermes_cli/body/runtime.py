"""Refresh only an idle, supervised gateway whose recorded code predates the checkout."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

from gateway import status
from gateway.webapp_listener import webapp_settings
from hermes_cli import rcd
from hermes_cli.body import source
from hermes_platform.host.netbsd import sensors, services

IDLE_GRACE = 20.0
IDLE_INTERVAL = 2.0
IDLE_MAX_WAIT = 1800.0


def worker(home: Path) -> dict | None:
    unit = rcd.service(home)
    if not unit.enabled():
        return None
    row = services.inspect_service(unit.script)
    if row["status"] != "running" or row["enabled"] is not True:
        return None
    record = status.read_runtime_status(home / "gateway_state.json")
    if not record or record.get("gateway_state") != "running" or status.runtime_status_is_stale(record):
        return None
    if status.get_runtime_status_running_pid(record, expected_home=home) != row["pid"]:
        return None
    argv = record.get("argv")
    if not isinstance(argv, list) or "--external-supervisor" not in argv or record.get("served_profiles"):
        return None
    return record


def web_ready(home: Path) -> bool:
    settings = webapp_settings(home)
    if not settings.enabled:
        return True
    return settings.host in {"127.0.0.1", "localhost", "0.0.0.0"} and sensors.http_probe(settings.port) is True


def drain(pid: int) -> None:
    from hermes_cli.gateway import _get_restart_exit_wait_budget, _graceful_restart_via_sigusr1

    if not _graceful_restart_via_sigusr1(pid, _get_restart_exit_wait_budget()):
        raise ValueError("Gateway drain unconfirmed. Inspect status before retrying.")


def verify(home: Path, previous: int, tip: str) -> int:
    for _ in range(60):
        time.sleep(1)
        current = worker(home)
        if current and current["pid"] != previous and current.get("code_sha") == tip and web_ready(home):
            return current["pid"]
    raise ValueError("Replacement gateway or web listener unverified. Check rc.d and the local gateway log.")


def _idle(current: dict) -> bool:
    return (type(current.get("active_agents")) is int and current["active_agents"] == 0
            and current.get("restart_requested") is False and "active_work" in current
            and current["active_work"] in (None, []))


def refresh(repo: Path, home: Path, apply: bool, *, when_idle: bool = False) -> dict:
    tip = source.clean_head(repo)
    current = worker(home)
    if not current or not re.fullmatch("[0-9a-f]{40}", current.get("code_sha") or ""):
        raise ValueError("Expected a fresh, single-profile rc.d gateway with a known revision.")
    result = {"pid": current["pid"], "head": tip, "running": current["code_sha"]}
    if current["code_sha"] == tip:
        return {**result, "action": "none"}
    if when_idle:
        if os.name != "posix":
            raise ValueError("Deferred gateway restart needs a POSIX host.")
        if not apply:
            return {**result, "action": "defer"}
        return {**result, "action": "deferred", "waiter_pid": _spawn_idle_waiter(repo, home)}
    if not _idle(current):
        raise ValueError("Gateway has active or unknown work. Wait for an idle maintenance window.")
    if not apply:
        return {**result, "action": "drain"}
    # Never signal a replacement that arrived while inspecting the checkout.
    checked = worker(home)
    if not checked or checked["pid"] != current["pid"] or not _idle(checked):
        raise ValueError("Gateway state changed. Recheck before retrying.")
    drain(current["pid"])
    pid = verify(home, current["pid"], tip)
    return {"previous_pid": current["pid"], "pid": pid, "running": tip, "action": "restarted"}


def _journal(home: Path, message: str) -> None:
    from hermes_cli.body import store

    store.journal(home / "body", int(time.time()), [message])


def _live_work(home: Path) -> dict | None:
    from hermes_cli.gateway_lifecycle_guards import live_work

    return live_work(home)


def wait_idle_and_restart(repo: Path, home: Path, *, grace: float = IDLE_GRACE,
                          max_wait: float = IDLE_MAX_WAIT, interval: float = IDLE_INTERVAL) -> int:
    """Wait for an idle gateway, then drain and verify its replacement.

    Runs detached from the turn that asked for the restart: a tool call belongs to the gateway
    process, so a restart fired mid-turn would kill its own caller.
    """
    started = time.monotonic()
    idle_streak = 0
    while time.monotonic() - started < max_wait:
        time.sleep(interval)
        if time.monotonic() - started < grace:
            continue
        work = _live_work(home)
        if not isinstance(work, dict) or work.get("active_work") or work.get("active_agents"):
            idle_streak = 0
            continue
        idle_streak += 1
        if idle_streak < 3:
            continue
        try:
            result = refresh(repo, home, True)
        except (OSError, ValueError):
            idle_streak = 0
            continue
        if result.get("action") == "restarted":
            _journal(home, f"Gateway restarted when idle (pid {result['previous_pid']} → "
                           f"{result['pid']}, code {result['running'][:8]}).")
            return 0
        if result.get("action") == "none":
            return 0
    _journal(home, f"Deferred gateway restart timed out after {int(max_wait)}s.")
    return 1


def _spawn_idle_waiter(repo: Path, home: Path) -> int:
    """Start the detached waiter that outlives both this CLI process and the gateway."""
    log = home / "logs" / "gateway-idle-restart.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-m", "hermes_cli.body.runtime", "--when-idle",
            "--home", str(home), "--checkout", str(repo)]
    with log.open("a", encoding="utf-8") as handle:
        child = subprocess.Popen(
            argv, cwd=str(repo), stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT,
            close_fds=True, start_new_session=True,  # detached-spawn: ok — deferred restart must outlive the CLI and the gateway it replaces
        )
    return child.pid


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="EvaOS deferred gateway refresh waiter.")
    parser.add_argument("--when-idle", action="store_true", help="Wait for an idle gateway, then restart it")
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--grace", type=float, default=IDLE_GRACE)
    parser.add_argument("--max-wait", type=float, default=IDLE_MAX_WAIT)
    args = parser.parse_args(argv)
    if not args.when_idle:
        parser.error("Nothing to do without --when-idle.")
    return wait_idle_and_restart(args.checkout, args.home, grace=args.grace, max_wait=args.max_wait)


if __name__ == "__main__":
    raise SystemExit(main())
