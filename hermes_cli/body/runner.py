"""One supervised tick, plus the read-only view used by eva host."""
from __future__ import annotations

import json
import time
from pathlib import Path

from hermes_cli.body import alerts, monitor, store
from hermes_constants import get_hermes_home
from hermes_platform.host import facts, vitals
from hermes_platform.host.netbsd import crashes, logs, sensors, services


def _folder() -> Path:
    return get_hermes_home() / "body"


def snapshot() -> dict:
    state = store.load(_folder())
    body = sensors.kernel()
    body.update(store.sample_freshness(state, boot=body.get("boot")))
    body.update(services=services.inventory(), active=state.get("active", {}), trends=state.get("trends", {}),
                last_sample=state.get("last"), last_boot_check=state.get("boot_check"))
    return body


def _sample_label(data: dict) -> str:
    status = data["sample_status"].replace("_", " ")
    age = data["sample_age_seconds"]
    return status if age is None else f"{status} ({age}s ago)"


def _service_label(name: str, row: dict) -> str:
    status = row["status"]
    if status == "down" and row.get("enabled") is False:
        status = "disabled"  # eva_model=NO etc. is not a fault
    return f"{name} {status}"


def render(body: dict) -> list[str]:
    names = ", ".join(_service_label(name, row) for name, row in body["services"].items())
    top = ", ".join(f"{p['name']} ({p['pid']}) {p['cpu_pct']}%" for p in body["top_cpu"])
    rates = body["pulse"]
    pulse = (f"{rates['faults_s']} faults/s, {rates['ctxsw_s']} context switches/s, "
             f"{rates['syscalls_s']} syscalls/s") if rates else "unavailable"
    return ["", "◆ NetBSD body", f"  Pulse            {pulse}", f"  Services         {names or 'unavailable'}",
            f"  CPU leaders      {top or 'unavailable'}",
            f"  NPF              {body['npf']['state']}, blocked {body['npf']['blocks']}",
            f"  Stored sample    {_sample_label(body)}",
            f"  Recorded alerts  {', '.join(body['active']) or 'none recorded'}"]


def _probes(rows: dict) -> dict[str, bool]:
    """Answer 'is the running service actually talking on its loopback port?'

    Only services that are enabled and running are probed, so a deliberately stopped
    service never looks unresponsive. Ports follow the rc.d dashboard launch (9119)
    and config ``webapp.port`` (9120 default).
    """
    webapp_port = 9120
    try:
        from hermes_cli.config import load_config
        webapp_port = int(((load_config() or {}).get("webapp") or {}).get("port") or 9120)
    except Exception:
        pass
    probes: dict[str, bool] = {}
    dashboard = rows.get("eva_dashboard") or {}
    if dashboard.get("enabled") is True and dashboard.get("status") == "running":
        ok = sensors.http_probe(9119)
        if ok is not None:
            probes["dashboard"] = ok
    gateway = next((row for name, row in rows.items() if name.startswith("eva_gateway_")), None)
    if gateway and gateway.get("enabled") is True and gateway.get("status") == "running":
        ok = sensors.http_probe(webapp_port)
        if ok is not None:
            probes["webapp"] = ok
    return probes


def collect(state: dict, now: int) -> dict:
    native = sensors.kernel()
    boot = native["boot"]
    if boot is None:
        raise OSError("No NetBSD boot timestamp. Refusing to mix samples from different boots.")
    if state.get("last", {}).get("boot") != boot:
        state["cursor"] = {}
    reading = vitals.read_host_vitals(sensors.disk_paths())
    load = reading.load_average
    rows = services.inventory()
    point = {
        "at": now, "boot": boot, "cpu_pct": reading.cpu_percent,
        "load_per_cpu": round(load[0] / reading.cpu_count, 3) if load and reading.cpu_count else None,
        "memory_pct": reading.memory.percent_used, "swap_pct": reading.memory.swap_percent_used,
        "disks": {row.path: round(row.percent_used, 1) if row.percent_used is not None else None for row in reading.disks},
        "blocks": native["npf"]["blocks"], "npf_state": native["npf"]["state"],
        "services": rows, "probes": _probes(rows), **logs.signals(state.setdefault("cursor", {})),
        "configs": sensors.configs(get_hermes_home() / "config.yaml"),
        "egress": sensors.egress(),
        **{key: native[key] for key in ("process_count", "top_cpu", "top_rss", "pulse",
                                         "entropy_needed_bits", "sockets")},
    }
    point["blind"] = sorted(k for k, v in point.items() if v is None or v == "unknown")
    return point


def _boot(state: dict, point: dict) -> tuple[list[str], list[str]]:
    previous = state.get("last", {})
    if previous.get("boot") == point["boot"]:
        return [], []
    report = logs.boot_check()
    state["boot_check"] = report
    fsck = ", ".join(f"{dev} {label}" for dev, label in report["fsck"].items()) or "unavailable"
    events = [f"Boot {store.timestamp(point['boot'])}. {report['reason']}. "
              f"Savecore: {report['savecore']}. Filesystem checks: {fsck}. "
              f"Disk use: {point['disks']}. Dump on panic: {report['dump_on_panic']}. "
              f"Sparse dump: {report['sparse_dump']}."]
    if not previous:
        events.extend(crashes.past_panics(Path("/var/log")))
    alert = report["reason"] == "panic or kernel dump" or (
        previous and report["reason"] == "no shutdown record")
    return events, [f"New boot: {report['reason']}."] if alert else []


def _examine(state: dict, retry: bool) -> tuple[list[str], list[str]]:
    events = crashes.examine(state, retry=retry)
    if events and events[0].startswith("Crash archive"):
        if state.get("archive_issue") == events[0]:
            return [], []
        state["archive_issue"] = events[0]
    elif state.pop("archive_issue", None):
        events.append("Crash archive accessible again.")
    return events, ["Check the local crash archive and body journal."] if events else []


def tick(state: dict, point: dict, *, heal: bool, inbox: bool, boot: bool = False) -> list[str]:
    events, notices = _boot(state, point)
    events.extend(monitor.changes(state, point, sensors.packages()))
    # Keep configuration fingerprints in the private comparison state only.
    point.pop("configs", None)
    opened, closed = monitor.evaluate(state, point)
    if point.get("new_blocks"):
        events.append(f"NPF blocked {point['new_blocks']} packet(s).")
    recent = [row for row in state.get("recent", []) if row["boot"] == point["boot"]
              and 0 < point["at"] - row["at"] <= 3600]
    recent.append({k: point[k] for k in ("boot", "at", "memory_pct", "load_per_cpu", "disks")})
    state["recent"] = recent[-120:]
    state["trends"] = monitor.trends(state["recent"])
    transitions = alerts.transitions(state, opened, closed)
    events.extend(transitions)
    notices.extend(transitions)
    for key in opened:
        if detail := state["active"][key].get("detail"):
            events.append(f"Local evidence for {key} — {detail}.")
    if heal:
        actions = alerts.heal(state, point)
        events.extend(actions)
        notices.extend(actions)
    # Keep rc.d boot independent of potentially large decompressions. Cron follows in <= 2 min.
    if not boot:
        crash_events, crash_alerts = _examine(state, False)
        events.extend(crash_events)
        notices.extend(crash_alerts)
    if inbox:
        events.extend(alerts.notify(state, point["at"], notices))
    return events


def run(action: str, *, heal: bool = False, inbox: bool = False) -> dict:
    folder = _folder()
    with store.exclusive(folder):
        state = store.load(folder)
        now = int(time.time())
        if action == "shutdown":
            events = ["Body monitor stopped or system shutdown requested."]
        elif action == "autopsy":
            events, _ = _examine(state, True)
        else:
            point = collect(state, now)
            events = tick(state, point, heal=heal, inbox=inbox, boot=action == "boot")
            store.sample(folder, point)
        store.journal(folder, now, events)
        store.save(folder, state)
    return {**store.sample_freshness(state), "events": events, "active": state.get("active", {}),
            "trends": state.get("trends", {}),
            "last_sample": state.get("last"), "autopsies": state.get("autopsies", {})}


def dispatch(args) -> None:
    if facts.os_family() != "netbsd" and args.body_action != "history":
        raise SystemExit("Host monitoring requires NetBSD.")
    if not 1 <= args.limit <= 240:
        raise SystemExit("Choose a history limit from 1 to 240.")
    if (args.heal or args.inbox) and args.body_action not in ("sample", "boot"):
        raise SystemExit("Use --heal or --inbox only with host sample or boot.")
    try:
        if args.body_action == "history":
            result = store.history(_folder(), args.limit)
        else:
            result = run(args.body_action, heal=args.heal, inbox=args.inbox)
    except BlockingIOError:
        raise SystemExit("Another body check is running.") from None
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Body check failed: {exc}") from exc
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args.body_action == "history":
        print("\n".join(result["journal"]) or "No body journal yet.")
        print("Stored sample", _sample_label(result))
        print("Hour ending at last sample", result["trends"] or "no samples")
        print("Recorded alerts", ", ".join(result["active"]) or "none recorded")
    elif result["events"]:
        print("\n".join(result["events"]))
