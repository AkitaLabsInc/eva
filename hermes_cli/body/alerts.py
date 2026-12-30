"""Report only threshold crossings and verified recoveries, independent of interactive sessions."""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from hermes_cli import rcd
from hermes_cli.body import learning
from hermes_cli.diagnose_cmd import Finding, record_findings, resolve_incident
from hermes_platform.host import facts
from hermes_platform.host.netbsd import services

logger = logging.getLogger(__name__)


def transitions(state: dict, opened: list[str], closed: list[str]) -> list[str]:
    events = []
    for key in opened:
        incident = state["active"][key]
        events.append(f"Alert {key} ({incident['value']}).")
    for key in closed:
        events.append(f"Cleared {key} on a fresh reading.")
    if not events:
        return []
    findings = [Finding(f"body:{key}", "warning", "body", f"Host alert {key}", events[n],
                        suggestion="Use self-healing with eva host history --json and eva diagnose --json.")
                for n, key in enumerate(opened)]
    try:
        record_findings(findings, hostname=facts.machine_name())
        for key in closed:
            resolve_incident(f"body:{key}", "Verified by the body watcher on a later reading.")
    except (OSError, TimeoutError, ValueError) as exc:
        events.append(f"Incident ledger unavailable ({type(exc).__name__}).")
    return events


def _owned_gateway(name: str) -> bool:
    owner = rcd.service()
    try:
        return name == owner.name and owner.enabled()
    except (rcd.ServiceError, OSError):
        return False


def heal(state: dict, point: dict, *, allow_start: bool = True) -> list[str]:
    """One attempt per incident. Learn from the next observed worker and service probe."""
    events = learning.verify(state, point)
    if not allow_start:
        return events
    for name, row in point["services"].items():
        incident = state["active"].get(f"service:{name}")
        if not incident or name == "eva_model" or row["status"] != "down" or row["enabled"] is not True:
            continue
        if name.startswith("eva_gateway_") and not _owned_gateway(name):
            continue
        if incident.get("attempted") or point["at"] - incident.get("down_since", point["at"]) < 60:
            continue
        previous = state.setdefault("starts", {}).get(name)
        if previous is not None and point["at"] - previous < learning.cooldown(state, name):
            continue
        incident["attempted"] = True
        state["starts"][name] = point["at"]
        result = services.start_missing(name)
        if result in {"worker verified", "worker unverified", "start failed"}:
            attempt = {"at": point["at"], "boot": point["boot"]}
            if name.startswith("eva_gateway_"):
                attempt["webapp_required"] = point.get("webapp_required", True)
            state.setdefault("pending_repairs", {})[name] = attempt
            events.append(f"Recovery {name}: {result}. Awaiting next sample.")
        else:
            events.append(f"Recovery {name} skipped. {result}.")
    return events


def enqueue(events: list[str]) -> str:
    # A scheduled run has a real Inbox session. Only send fixed transition summaries.
    # Raw logs, host names, process names, packet data and crash contents stay local.
    from cron.scheduler import create_job_with_scheduler_registration

    scheduled = (datetime.now(UTC) + timedelta(minutes=1)).isoformat()
    job = create_job_with_scheduler_registration(
        name="Eva body alert", schedule=scheduled, repeat=1, deliver="inbox",
        skills=["self-healing"], enabled_toolsets=[],
        prompt=("Summarize this NetBSD host alert in the local Inbox. No tools are enabled. "
                "Report the observed change, any verified action and the next check. "
                "Do not infer a cause or claim a fix without verification. "
                "Local evidence is in eva host history and eva diagnose --history. "
                + " ".join(events)),
    )
    return job["id"]


def notify(state: dict, at: int, alerts: list[str]) -> list[str]:
    pending = state.setdefault("pending", [])
    pending.extend(alerts)
    state["pending"] = pending = list(dict.fromkeys(pending))[-24:]
    if not pending or at < state.get("next_delivery", 0):
        return []
    from cron.scheduler import CronSchedulerRegistrationError

    try:
        job = enqueue(pending)
    except CronSchedulerRegistrationError as exc:
        state["delivery"] = {"at": at, "job": exc.job["id"], "registered": False}
        state["next_delivery"] = at + 900
        state["pending"] = []
        return [f"Inbox job {exc.job['id']} saved but unregistered. Resume it to retry."]
    except (OSError, TimeoutError, RuntimeError, ValueError) as exc:
        state["next_delivery"] = at + 300
        logger.warning("Body alert enqueue failed (%s)", type(exc).__name__)
        return ["Inbox alert pending. Retrying in five minutes."]
    state["delivery"] = {"at": at, "job": job}
    state["next_delivery"] = at + 900
    state["pending"] = []
    return [f"Self-healing summary queued for Eva Inbox ({job})."]
