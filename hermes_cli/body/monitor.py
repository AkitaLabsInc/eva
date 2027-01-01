"""Deterministic anomaly transitions. An unavailable sensor cannot establish recovery."""
from __future__ import annotations

from itertools import pairwise
from statistics import mean, median

from hermes_cli.body import learning
from hermes_platform.host.vitals import HOT_TEMPERATURE_C


def _timings(window: list[dict]) -> dict:
    intervals = [later["at"] - earlier["at"] for earlier, later in pairwise(window)]
    durations = [row["collection_ms"] for row in window if row.get("collection_ms") is not None]
    latency = {}
    for name in ("dashboard", "webapp", "egress"):
        good = []
        failures = 0
        for row in window:
            ok = row.get("egress") if name == "egress" else (row.get("probes") or {}).get(name)
            ms = (row.get("probe_ms") or {}).get(name)
            if ok is True and ms is not None:
                good.append(ms)
            elif ok is False:
                failures += 1
        if good or failures:
            latency[name] = {"median": round(median(good), 2) if good else None, "peak": max(good, default=None),
                             "successes": len(good), "failures": failures}
    return {"sampling_gaps": sum(n > learning.MAX_INTERVAL for n in intervals),
            "longest_interval_seconds": max(intervals, default=None),
            "peak_collection_ms": max(durations, default=None), "latency_ms": latency}


def trends(rows: list[dict]) -> dict:
    if not rows:
        return {}
    last = rows[-1]
    window = [row for row in rows if row["boot"] == last["boot"] and 0 <= last["at"] - row["at"] <= 3600]
    memory = [row["memory_pct"] for row in window if row.get("memory_pct") is not None]
    loads = [row["load_per_cpu"] for row in window if row.get("load_per_cpu") is not None]
    result = {**_timings(window), "samples": len(window), "seconds": last["at"] - window[0]["at"],
              "memory_change_pp": round(memory[-1] - memory[0], 2) if len(memory) >= 2 else None,
              "mean_load_per_cpu": round(mean(loads), 3) if loads else None,
              "peak_load_per_cpu": max(loads, default=None)}
    # A cautious capacity forecast: linear growth only, and only when the window
    # is long enough and the trend is clearly upward.
    forecast = {}
    for path, current in (last.get("disks") or {}).items():
        if current is None:
            continue
        series = [(row["at"], row["disks"][path]) for row in window
                  if row.get("disks") and row["disks"].get(path) is not None]
        if len(series) >= 4 and series[-1][0] - series[0][0] >= 1800:
            rate = (series[-1][1] - series[0][1]) / ((series[-1][0] - series[0][0]) / 86400)
            if rate > 0.05 and series[-1][1] < 90:
                forecast[path] = round((90 - series[-1][1]) / rate, 1)
    if forecast:
        result["disk_days_to_90"] = forecast
    return result


def unlogged_mounts(hardware: dict) -> list[str] | None:
    """Monitored ffs mounts running without WAPBL journaling; None when the read is unusable."""
    mounts = hardware.get("mounts")
    if not isinstance(mounts, dict) or not mounts or not all(isinstance(entry, dict) for entry in mounts.values()):
        return None
    return sorted(path for path, entry in mounts.items()
                  if entry.get("type") == "ffs" and entry.get("log") is not True)


def hardware_readings(hardware: dict) -> dict[str, tuple[float | None, float, float]]:
    readings = {"open-files": ((hardware.get("files") or {}).get("percent"), 90, 85)}
    for path, used in hardware.get("inodes_pct", {}).items():
        readings[f"inodes:{path}"] = (used, 90, 85)
    environment = hardware.get("environment") or {}
    for sensor, temperature in environment.get("temperature_c", {}).items():
        readings[f"temperature:{sensor}"] = (temperature, HOT_TEMPERATURE_C, HOT_TEMPERATURE_C - 5)
    return readings


def _auth_window(state: dict, point: dict, burst: int) -> int | None:
    # Retain missing intervals so a log rotation cannot clear an ongoing incident.
    now = point["at"]
    previous = state.get("last", {})
    if previous.get("boot") != point["boot"]:
        state["auth_window"] = []
    window = state["auth_window"] = [row for row in state.get("auth_window", []) if 0 < now - row[0] < 600][-63:]
    failures = point.get("auth_failures")
    interrupted = previous and not 0 < now - previous["at"] <= 300
    gap = bool(interrupted or point.get("auth_gap") or failures is None)
    window.append([now, failures or 0, gap])
    total = sum(row[1] for row in window)
    point["auth_10min"] = total
    # Bursts have their own immediate alert. Only quieter intervals can open a
    # second one, but a burst still prevents an existing alert from clearing.
    if "auth-window" not in state.get("active", {}):
        total = sum(row[1] for row in window if row[1] < burst)
    if total < 8 and any(row[2] for row in window):
        return None
    return total


def _visibility(state: dict, point: dict) -> int:
    missing = []
    if point.get("auth_failures") is None or point.get("auth_gap"):
        missing.append("authlog")
    if point.get("npf_state") == "unknown" or None in (point.get("npf_guard") or {}).values():
        missing.append("NPF policy")
    if point["services"].get("blocklistd", {}).get("enabled") is True and point.get("blocklistd") is None:
        missing.append("blocklistd")
    previous = state.get("last", {})
    contiguous = previous.get("boot") == point["boot"] and 0 < point["at"] - previous["at"] <= 300
    prior = previous.get("incomplete_checks", 0) if contiguous else 0
    point["security_gaps"] = missing
    point["incomplete_checks"] = min(3, prior + 1) if missing else 0
    return point["incomplete_checks"]


def _defence(state: dict, point: dict) -> dict:
    def observed(key: str, threshold: int) -> int | None:
        value = point.get(key)
        if point.get("auth_gap") and (value or 0) < threshold:
            return None
        return value

    burst = 3 if state.get("sensitivity") == "sensitive" else 5
    values = {
        "auth": (observed("auth_failures", burst), burst, burst),
        "auth-window": (_auth_window(state, point, burst), 8, 4),
        "ssh-after-failures": (observed("auth_after_failures", 1), 1, 1),
        "active-blocks": (point.get("blocklistd"), 1, 1),
        "security-visibility": (_visibility(state, point), 3, 1),
    }
    guard = point.get("npf_guard") or {}
    for key, name in (("hook", "blocklist-hook"), ("policy_match", "firewall-drift")):
        value = guard.get(key)
        if isinstance(value, bool):
            values[name] = (int(not value), 1, 1)
    return values


def _readings(state: dict, point: dict) -> dict[str, tuple[float | None, float, float]]:
    # (value, open at or above, clear below). Keep a margin on noisy gauges.
    previous = state.get("last", {})
    blocks, prior = point["blocks"], state.get("prior_blocks")
    same = previous.get("boot") == point["boot"]
    delta = max(0, blocks - prior) if same and blocks is not None and prior is not None else None
    if blocks is not None or not same:
        state["prior_blocks"] = blocks
    point["new_blocks"] = delta
    values = {
        "memory": (point["memory_pct"], 92, 88),
        "swap": (point.get("swap_pct"), 80, 70),
        "load": (point["load_per_cpu"], 1.0, .8),
        "npf": (delta, 100, 100),
        "kernel": (point["kernel_errors"], 1, 1),
    }
    values.update(_defence(state, point))
    values.update(learning.observations(state, point))
    values.update(hardware_readings(point.get("hardware", {})))
    for path, percent in point["disks"].items():
        values[f"disk:{path}"] = (percent, 90, 87)
    for name, service in point["services"].items():
        if service["enabled"] is True and service["status"] != "unknown":
            values[f"service:{name}"] = (int(service["status"] != "running"), 1, 1)
        elif service["enabled"] is False:
            values[f"service:{name}"] = (0, 1, 1)
    if point.get("npf_state") in ("active", "inactive"):
        values["filter-inactive"] = (int(point["npf_state"] == "inactive"), 1, 1)
    pulse = point.get("services", {}).get("pulse", {}).get("enabled")
    if pulse is not None:
        values["pulse-unavailable"] = (int(pulse and point.get("pulse") is None), 1, 1)
    values["proc-cpu"] = (_leader_cpu(state, point), 70, 50)
    unlogged = unlogged_mounts(point.get("hardware", {}))
    values["journaling"] = (None if unlogged is None else int(bool(unlogged)), 1, 1)
    # A process that is alive but no longer answering on its port is stalled, not healthy.
    probes = point.get("probes")
    if probes is not None:
        for name in ("dashboard", "webapp"):
            if isinstance(probes.get(name), bool):
                values[f"probe:{name}"] = (int(not probes[name]), 1, 1)
    values["egress"] = (_egress(state, point), 1, 1)
    return values


def _egress(state: dict, point: dict) -> int | None:
    """Open only after two consecutive failed TCP handshakes to the model endpoint."""
    ok = point.get("egress")
    if ok is True:
        return 0
    previous = state.get("last", {})
    if ok is False and previous.get("egress") is False and learning.consecutive(state, point):
        return 1
    return None


def _leader_cpu(state: dict, point: dict) -> float | None:
    """Require consecutive high readings for one leader. A missing sample proves no recovery."""
    top = point.get("top_cpu") or []
    active = "proc-cpu" in state.get("active", {})
    prior = state.get("hot", {})
    if not top or top[0].get("cpu_pct") is None:
        if not active:
            state.pop("hot", None)
        return None
    leader = top[0]
    cpu = float(leader["cpu_pct"])
    identity = {"pid": leader["pid"], "name": leader["name"], "boot": point["boot"]}
    prior_boot = prior.get("boot", state.get("last", {}).get("boot"))
    same = (prior_boot == point["boot"] and prior.get("name") == leader["name"]
            and prior.get("pid") == leader["pid"])
    if cpu >= 70 or (active and same and cpu >= 50):
        state["hot"] = identity
        if same and (active or learning.consecutive(state, point)):
            point["hot_proc"] = leader
            return cpu
    else:
        state.pop("hot", None)
    # The previous leader dropped below the clear threshold or lost the lead.
    return 0.0


def _track_absence(state: dict, point: dict) -> None:
    # The alert can outlive a blind interval. Only uninterrupted evidence authorizes a start.
    continuous = learning.consecutive(state, point)
    for key, incident in state["active"].items():
        if not key.startswith("service:"):
            continue
        row = point["services"].get(key.removeprefix("service:"), {})
        down = row.get("status") == "down" and row.get("enabled") is True
        if not continuous or not down:
            incident.pop("down_since", None)
        if down:
            incident.setdefault("down_since", point["at"])


def evaluate(state: dict, point: dict) -> tuple[list[str], list[str]]:
    active = state.setdefault("active", {})
    opened, closed = [], []
    for key, (value, threshold, clear) in _readings(state, point).items():
        if value is None:
            continue
        if value >= threshold and key not in active:
            entry = {"since": point["at"], "value": value}
            if key.startswith("unusual-"):
                metric = state["learning"][key.removeprefix("unusual-")]
                entry["detail"] = f"median {metric['median']}, alert threshold {metric['threshold']}"
                if key.endswith("-ms"):
                    name = key.removeprefix("unusual-").removesuffix("-ms")
                    entry["value"] = point["probe_ms"][name]
                    entry["detail"] += " ms"
            elif key == "ssh-after-failures":
                entry["detail"] = "SSH accepted after repeated failures from the same source. Review authlog locally"
            elif key == "active-blocks":
                entry["detail"] = "NetBSD is enforcing temporary blocks. Review blocklistd locally"
            elif key == "security-visibility":
                entry["detail"] = "Incomplete evidence from " + ", ".join(point["security_gaps"])
            elif key == "proc-cpu" and point.get("hot_proc"):
                entry["detail"] = f"{point['hot_proc']['name']} (pid {point['hot_proc']['pid']})"
            elif key == "journaling":
                entry["detail"] = "ffs mount without log: " + ", ".join(unlogged_mounts(point.get("hardware", {})) or [])
            elif key.startswith("probe:"):
                entry["detail"] = "no HTTP answer on its loopback port"
            elif key == "egress":
                entry["detail"] = "no TCP handshake to openrouter.ai:443"
            active[key] = entry
            opened.append(key)
        elif value < clear and key in active:
            del active[key]
            closed.append(key)
    if not active and not closed:
        learning.learn(state, point)
    _track_absence(state, point)
    state["last"] = point
    return opened, closed


def service_changes(previous: dict, current: dict) -> list[str]:
    events = []
    for name in sorted(previous.keys() | current.keys()):
        old, new = previous.get(name, {}), current.get(name, {})
        if any(old.get(key) != new.get(key) for key in ("enabled", "pid", "started", "status")):
            label = {True: "enabled", False: "disabled", None: "enablement unknown"}[new.get("enabled")]
            events.append(f"{name} {old.get('status', 'unseen')} → {new.get('status', 'absent')} "
                          f"({label}, worker {new.get('pid', '—')}).")
    return events


def _device_changes(state: dict, hardware: dict) -> list[str]:
    events = []
    if (disks := hardware.get("disks")) is not None:
        previous = state.get("disk_devices")
        if previous is None:
            events.append(f"Disk inventory recorded ({', '.join(disks)}).")
        else:
            for name in sorted(set(disks) - set(previous)):
                events.append(f"Disk device added to inventory ({name}).")
            for name in sorted(set(previous) - set(disks)):
                events.append(f"Disk device removed from inventory ({name}).")
        state["disk_devices"] = disks
    if links := hardware.get("links"):
        previous_links = state.setdefault("link_states", {})
        for name, status in links.items():
            prior = previous_links.get(name)
            if prior and prior != status:
                events.append(f"Link {name} changed from {prior} to {status}.")
            previous_links[name] = status
    return events


def _sampling_changes(state: dict, point: dict) -> list[str]:
    interval = learning.interval(state, point)
    if interval is None:
        return []
    point["interval_seconds"] = interval
    if interval > learning.MAX_INTERVAL:
        return [f"Sampling gap of {interval}s. Service health between readings is unknown."]
    if interval < 0:
        return [f"Sample clock moved back {-interval}s. Restarting continuity checks."]
    return []


def _sensor_changes(previous: dict, point: dict) -> list[str]:
    events = []
    before = set(previous.get("blind", []))
    missing = set(point.get("blind", []))
    environment = point.get("hardware", {}).get("environment_status")
    prior = previous.get("hardware", {}).get("environment_status")
    if environment == "no_drivers":
        before.discard("hardware.environment")
        if prior != environment:
            events.append("NetBSD reports no registered environmental drivers. Temperature and fan readings are unavailable.")
    elif prior == "no_drivers" and environment == "ok":
        events.append("NetBSD environmental sensor readings are available.")
    if missing != before:
        events.append("Unavailable sensors: " + (", ".join(sorted(missing)) or "none"))
    return events


def changes(state: dict, point: dict, packages: list[str] | None) -> list[str]:
    previous = state.get("last", {})
    events = service_changes(previous.get("services", {}), point["services"])
    events.extend(_sampling_changes(state, point))
    prior_time = previous.get("kernel_boot", previous.get("boot"))
    if (prior_time and point.get("kernel_boot") and previous.get("boot") == point["boot"]
            and prior_time != point["kernel_boot"]):
        events.append("Kernel boot timestamp adjusted. The same init process is running.")
    events.extend(_device_changes(state, point.get("hardware", {})))
    if packages is not None:
        prior = state.get("packages")
        if prior is None:
            events.append(f"Package baseline recorded ({len(packages)} packages).")
        else:
            for label, diff in (("Installed", set(packages) - set(prior)), ("Removed", set(prior) - set(packages))):
                if diff:
                    events.append(f"{label} {', '.join(sorted(diff))}.")
        state["packages"] = packages
    if point.get("auth_gap"):
        events.append("Authentication log rotated or exceeded the read limit. Counts may be incomplete.")
    configs = point.get("configs")
    if configs is not None:
        prior = state.get("configs")
        if prior is None:
            events.append(f"Configuration baseline recorded ({len(configs)} files).")
        else:
            for path in sorted(set(configs) | set(prior)):
                if path not in prior:
                    events.append(f"Configuration added: {path}.")
                elif path not in configs:
                    events.append(f"Configuration removed: {path}.")
                elif configs[path] != prior[path]:
                    events.append(f"Configuration changed: {path}.")
        state["configs"] = configs
    if point.get("auth_failures"):
        events.append(f"Authentication failure records: {point['auth_failures']}.")
    if point.get("auth_accepts"):
        events.append(f"Accepted logins: {point['auth_accepts']}.")
    blocked = point.get("blocklistd")
    if blocked is not None:
        prior = state.get("blocklistd")
        if not isinstance(prior, int):
            events.append(f"Blocklist baseline: {blocked} active block(s).")
        elif blocked != prior:
            events.append(f"Active blocklist entries: {prior} → {blocked}.")
        state["blocklistd"] = blocked
    events.extend(_sensor_changes(previous, point))
    return events
