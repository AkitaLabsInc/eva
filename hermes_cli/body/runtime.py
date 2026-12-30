"""Refresh only an idle, supervised gateway whose recorded code predates the checkout."""
from __future__ import annotations

import re
import time
from pathlib import Path

from gateway import status
from gateway.webapp_listener import webapp_settings
from hermes_cli import rcd
from hermes_cli.body import source
from hermes_platform.host.netbsd import sensors, services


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


def refresh(repo: Path, home: Path, apply: bool) -> dict:
    tip = source.clean_head(repo)
    current = worker(home)
    if not current or not re.fullmatch("[0-9a-f]{40}", current.get("code_sha") or ""):
        raise ValueError("Expected a fresh, single-profile rc.d gateway with a known revision.")
    result = {"pid": current["pid"], "head": tip, "running": current["code_sha"]}
    if current["code_sha"] == tip:
        return {**result, "action": "none"}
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
