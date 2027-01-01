"""One supervised tick, plus the read-only view used by eva host."""
from __future__ import annotations

import json
import time
from pathlib import Path

from gateway.webapp_listener import webapp_settings
from hermes_cli import rcd
from hermes_cli.body import alerts, live, monitor, readiness, review, selfcheck, store
from hermes_cli.config import load_config_readonly
from hermes_cli.runtime_provider_backends import _openrouter_endpoint
from hermes_constants import OPENROUTER_BASE_URL, get_hermes_home
from hermes_platform.host import facts, vitals
from hermes_platform.host.netbsd import appliance, crashes, logs, sensors, services
from utils.urls import same_base_url_origin


def _folder() -> Path:
    return get_hermes_home() / "body"


def snapshot() -> dict:
    state = store.load(_folder())
    body = sensors.kernel()
    body.update(sensors.boot_identity(body, state.get("last", {})))
    body.update(store.sample_freshness(state, boot=body.get("boot")))
    body.update(watch=live.read(_folder(), body.get("boot"), int(time.time())), review=state.get("review"))
    body.update(learning=state.get("learning", {}), services=services.inventory(), active=state.get("active", {}), trends=state.get("trends", {}),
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


def _timing_lines(trends: dict) -> list[str]:
    if "sampling_gaps" not in trends:
        return []
    lines = ["", "◆ Monitoring · hour ending at last sample"]
    gaps = trends["sampling_gaps"]
    longest = trends.get("longest_interval_seconds")
    if longest is not None:
        lines.append(f"  Sampling         {gaps} gap{'s' if gaps != 1 else ''}, longest interval {longest}s")
    if (peak := trends.get("peak_collection_ms")) is not None:
        lines.append(f"  Slowest scan     {peak} ms")
    for name, timing in trends.get("latency_ms", {}).items():
        label = {"dashboard": "Dashboard", "webapp": "Web app", "egress": "OpenRouter TCP"}[name]
        stats = f"{timing['successes']} timed, {timing['failures']} failed"
        if timing["successes"]:
            stats += f", median {timing['median']} ms, peak {timing['peak']} ms"
        lines.append(f"  {label:<16} {stats}")
    if gaps:
        lines.append("  Coverage was incomplete. Check the journal and host storage before attributing a slowdown.")
    return lines


def _learning_lines(learned: dict, pending: list[str]) -> list[str]:
    lines = ["", "◆ Learned baselines and repairs"]
    for key, label, unit in (("load", "Load per CPU", ""), ("memory", "Memory", "%"),
                             ("webapp-ms", "Web app", " ms"), ("dashboard-ms", "Dashboard", " ms")):
        if key not in learned:
            continue
        metric = learned[key]
        if "threshold" in metric:
            lines.append(f"  {label:<16} median {metric['median']}{unit}, alert at {metric['threshold']}{unit}"
                         f" for 3 readings ({metric['samples']} learned)")
        else:
            lines.append(f"  {label:<16} learning · {metric.get('samples', 0)} of 30 readings")
    for name, record in learned.get("repairs", {}).items():
        lines.append(f"  {name:<16} {record['verified']} verified, {record['failed']} failed,"
                     f" minimum interval {record['cooldown_seconds'] // 3600}h")
    if pending:
        lines.append("  Awaiting verification · " + ", ".join(pending))
    return lines if len(lines) > 2 else []


def _continuity_lines(body: dict) -> list[str]:
    watch = body.get("watch", {})
    active = ", ".join(watch.get("active", [])) or "none"
    status = watch.get("status", "unavailable")
    if status == "fresh":
        status = f"watching every 0.5s · heartbeat {watch['age_seconds']}s ago · active alerts {active}"
    daily = body.get("review")
    day = (f"{store.timestamp(daily['at'])} · {len(daily['decisions'])} proposals"
           if daily else "awaiting first scheduled sample")
    return [f"  Live monitor     {status}", f"  Daily review     {day} · eva host review"]


def render(body: dict) -> list[str]:
    names = ", ".join(_service_label(name, row) for name, row in body["services"].items())
    top = ", ".join(f"{p['name']} ({p['pid']}) {p['cpu_pct']}%" for p in body["top_cpu"])
    rates = body["pulse"]
    pulse = (f"{rates['faults_s']} faults/s, {rates['ctxsw_s']} context switches/s, "
             f"{rates['syscalls_s']} syscalls/s") if rates else "unavailable"
    capture = (body.get("last_sample") or {}).get("npflog_status")
    capture_label = {"ok": "readable", "awaiting_header": "waiting for a header after rotation",
                     "unavailable": "unavailable"}.get(capture, "no status recorded")
    return ["", "◆ EvaOS · NetBSD body", *readiness.hardware_lines(body.get("hardware", {})),
            f"  Pulse            {pulse}", f"  Services         {names or 'unavailable'}",
            f"  CPU leaders      {top or 'unavailable'}",
            f"  NPF              {body['npf']['state']}, blocked {body['npf']['blocks']}",
            f"  Stored sample    {_sample_label(body)}",
            f"  Last packet log  {capture_label}",
            *_continuity_lines(body),
            f"  Recorded alerts  {', '.join(body['active']) or 'none recorded'}",
            *_timing_lines(body.get("trends", {}))]


def _probes(rows: dict, *, external: bool = False) -> dict:
    """Only check enabled, running services that should answer on IPv4 loopback."""
    ports: dict[str, int] = {}
    dashboard = rows.get("eva_dashboard") or {}
    if dashboard.get("enabled") is True and dashboard.get("status") == "running":
        ports["dashboard"] = 9119

    home = get_hermes_home()
    gateway = rows.get(rcd.service(home).name) or {}
    required = False
    if gateway.get("enabled") is True:
        settings = webapp_settings(home)
        # A broken or unprobeable configuration cannot prove a listener has recovered.
        required = settings.enabled or settings.reason is not None
        if (gateway.get("status") == "running" and settings.enabled
                and settings.host in {"127.0.0.1", "localhost", "0.0.0.0"}):
            ports["webapp"] = settings.port
    return {**sensors.probe_all(ports, external=external), "webapp_required": required}


def _direct_openrouter() -> bool:
    """Never send a background probe to a hosted provider on local or mirrored setups."""
    config = load_config_readonly()
    model = config.get("model")
    if not isinstance(model, dict) or str(model.get("provider", "")).strip().lower() != "openrouter":
        return False
    providers = config.get("providers")
    override = providers.get("openrouter") if isinstance(providers, dict) else None
    if isinstance(override, dict) and override.get("base_url"):
        if not same_base_url_origin(str(override["base_url"]), OPENROUTER_BASE_URL):
            return False
    endpoint, *_ = _openrouter_endpoint("openrouter", model, None)
    return same_base_url_origin(endpoint, OPENROUTER_BASE_URL)


def _blind(point: dict) -> list[str]:
    missing = [k for k, v in point.items() if v is None or v == "unknown"]
    if point.get("npflog_status") == "awaiting_header" and "npflog" in missing:
        missing.remove("npflog")
    missing.extend(f"npf.{key}" for key, value in point["npf_guard"].items() if value is None)
    hardware = point["hardware"]
    for name, value in hardware.items():
        if name == "environment" and hardware.get("environment_status") == "no_drivers":
            continue
        if value is None:
            missing.append(f"hardware.{name}")
    return sorted(missing)


def collect(state: dict, now: int) -> dict:
    native = sensors.kernel()
    identity = sensors.boot_identity(native, state.get("last", {}))
    boot = identity["boot"]
    if boot is None:
        raise OSError("No NetBSD boot timestamp. Refusing to mix samples from different boots.")
    if state.get("last", {}).get("boot") != boot:
        state["cursor"] = {}
    reading = vitals.read_host_vitals(sensors.disk_paths())
    load = reading.load_average
    rows = services.inventory()
    point = {
        "at": now, **identity, "cpu_pct": reading.cpu_percent,
        "load_per_cpu": round(load[0] / reading.cpu_count, 3) if load and reading.cpu_count else None,
        "memory_pct": reading.memory.percent_used, "swap_pct": reading.memory.swap_percent_used,
        "disks": {row.path: round(row.percent_used, 1) if row.percent_used is not None else None for row in reading.disks},
        "blocks": native["npf"]["blocks"], "npf_state": native["npf"]["state"],
        "hardware": native.get("hardware", {}), "npf_guard": native["npf"].get("guard", {}),
        "services": rows, **_probes(rows, external=_direct_openrouter()), **logs.signals(state.setdefault("cursor", {})),
        "configs": sensors.configs(get_hermes_home() / "config.yaml"),
        **{key: native[key] for key in ("process_count", "top_cpu", "top_rss", "pulse",
                                         "entropy_needed_bits", "sockets")},
    }
    point["watch"] = live.read(_folder(), boot, int(time.time()))
    point["blind"] = _blind(point)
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
    recent.append({k: point[k] for k in ("boot", "at", "memory_pct", "load_per_cpu", "disks",
                                         "probes", "probe_ms", "collection_ms", "egress") if k in point})
    state["recent"] = recent[-120:]
    state["trends"] = monitor.trends(state["recent"])
    transitions = alerts.transitions(state, opened, closed)
    events.extend(transitions)
    notices.extend(transitions)
    for key in opened:
        if detail := state["active"][key].get("detail"):
            events.append(f"Local evidence for {key} — {detail}.")
    actions = alerts.heal(state, point, allow_start=heal)
    events.extend(actions)
    notices.extend(actions)
    # Keep rc.d boot independent of potentially large decompressions. Cron follows in <= 2 min.
    if not boot:
        crash_events, crash_alerts = _examine(state, False)
        events.extend(crash_events)
        notices.extend(crash_alerts)
        try:
            notes, proposals = review.update(_folder(), state, point)
            events.extend(notes)
            notices.extend(proposals)
        except (ValueError, OSError) as exc:
            events.append(f"Daily review unavailable ({type(exc).__name__}). Will retry on the next sample.")
    if point.get("watch", {}).get("status") == "fresh":
        notices.extend(live.notices(state, point["watch"]))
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
            started = time.monotonic()
            point = collect(state, now)
            point["collection_ms"] = round((time.monotonic() - started) * 1000)
            events = tick(state, point, heal=heal, inbox=inbox, boot=action == "boot")
            store.sample(folder, point)
        store.journal(folder, now, events)
        store.save(folder, state)
    if action == "sample":
        # The boot itself can race the listeners, so the first scheduled sample refreshes a note
        # that still describes the previous boot.
        try:
            selfcheck.refresh_if_stale(folder, (state.get("last") or {}).get("boot"))
        except (OSError, ValueError):
            pass
    return {**store.sample_freshness(state), "events": events, "active": state.get("active", {}),
            "trends": state.get("trends", {}), "learning": state.get("learning", {}),
            "last_sample": state.get("last"), "autopsies": state.get("autopsies", {})}


def _check(as_json: bool) -> None:
    body = snapshot()
    home = get_hermes_home()
    rows = body["services"]
    measurements = _probes(rows)
    result = readiness.report(body, rcd.service(home).name, measurements["probes"], appliance.inspect(home, rows))
    result["probe_ms"] = measurements["probe_ms"]
    print(json.dumps(result, indent=2, sort_keys=True) if as_json else "\n".join(readiness.render(result)))
    if not result["ready"]:
        raise SystemExit(1)


def _history_lines(result: dict) -> list[str]:
    trends = result["trends"]
    lines = [*(result["journal"] or ["No body journal yet."]), "", "Stored sample · " + _sample_label(result)]
    if trends:
        lines.append(f"  {trends['samples']} samples over {trends['seconds']}s")
        if trends.get("mean_load_per_cpu") is not None:
            lines.append(f"  Load per CPU     mean {trends['mean_load_per_cpu']}, peak {trends['peak_load_per_cpu']}")
        if trends.get("memory_change_pp") is not None:
            lines.append(f"  Memory change    {trends['memory_change_pp']:+g} percentage points")
        for path, days in trends.get("disk_days_to_90", {}).items():
            lines.append(f"  Disk {path:<11} estimated {days:g} days to 90% at recent growth")
    lines.extend(_timing_lines(trends))
    lines.extend(_learning_lines(result["learning"], result["pending_repairs"]))
    lines.append("Recorded alerts · " + (", ".join(result["active"]) or "none recorded"))
    return lines


def dispatch(args) -> None:
    if facts.os_family() != "netbsd" and args.body_action not in ("history", "review", "setup"):
        raise SystemExit("Host monitoring requires NetBSD.")
    if not 1 <= args.limit <= 240:
        raise SystemExit("Choose a sample limit from 1 to 240.")
    if (args.heal or args.inbox) and args.body_action not in ("sample", "boot"):
        raise SystemExit("Use --heal or --inbox only with host sample or boot.")
    try:
        if args.body_action == "setup":
            from hermes_cli.body import setup
            return setup.dispatch(args)
        if args.body_action == "maintain":
            from hermes_cli.body import maintenance
            return maintenance.dispatch(args)
        if args.body_action == "check":
            return _check(args.json)
        if args.body_action == "watchdog":
            return live.supervise(_folder())
        if args.body_action == "watch":
            return live.follow(_folder(), args.limit, args.json)
        if args.body_action == "review":
            report = store.load(_folder()).get("review") or {}
            print(json.dumps(report, indent=2, sort_keys=True) if args.json else "\n".join(review.render(report)))
            return
        if args.body_action == "selfcheck":
            from hermes_cli.body import selfcheck
            selfcheck.run(as_json=args.json)
            return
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
        print("\n".join(_history_lines(result)))
    elif result["events"]:
        print("\n".join(result["events"]))
