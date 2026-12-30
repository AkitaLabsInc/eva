"""Deterministic anomaly transitions. An unavailable sensor cannot establish recovery."""
from __future__ import annotations

from statistics import mean


def trends(rows: list[dict]) -> dict:
    if not rows:
        return {}
    last = rows[-1]
    window = [row for row in rows if row["boot"] == last["boot"] and 0 <= last["at"] - row["at"] <= 3600]
    memory = [row["memory_pct"] for row in window if row.get("memory_pct") is not None]
    loads = [row["load_per_cpu"] for row in window if row.get("load_per_cpu") is not None]
    result = {"samples": len(window), "seconds": last["at"] - window[0]["at"],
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
        "auth": (point["auth_failures"], 5, 5),
        "kernel": (point["kernel_errors"], 1, 1),
    }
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
    # A process that is alive but no longer answering on its port is stalled, not healthy.
    probes = point.get("probes")
    if probes is not None:
        for name in ("dashboard", "webapp"):
            values[f"probe:{name}"] = (int(probes.get(name) is False), 1, 1)
    values["egress"] = (_egress(state, point), 1, 1)
    return values


def _egress(state: dict, point: dict) -> int | None:
    """Open only after two consecutive failed TCP handshakes to the model endpoint."""
    ok = point.get("egress")
    if ok is None:
        return None
    if ok:
        state.pop("egress_down", None)
        return 0
    state["egress_down"] = state.get("egress_down", 0) + 1
    return 1 if state["egress_down"] >= 2 else 0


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
        if same:
            point["hot_proc"] = leader
            return cpu
    else:
        state.pop("hot", None)
    # The previous leader dropped below the clear threshold or lost the lead.
    return 0.0


def evaluate(state: dict, point: dict) -> tuple[list[str], list[str]]:
    active = state.setdefault("active", {})
    opened, closed = [], []
    for key, (value, threshold, clear) in _readings(state, point).items():
        if value is None:
            continue
        if value >= threshold and key not in active:
            entry = {"since": point["at"], "value": value}
            if key == "proc-cpu" and point.get("hot_proc"):
                entry["detail"] = f"{point['hot_proc']['name']} (pid {point['hot_proc']['pid']})"
            elif key.startswith("probe:"):
                entry["detail"] = "no HTTP answer on its loopback port"
            elif key == "egress":
                entry["detail"] = "no TCP handshake to openrouter.ai:443"
            elif key == "auth":
                sources = (point.get("auth_events") or {}).get("failed", [])
                if sources:
                    entry["detail"] = "failed from " + ", ".join(
                        f"{row['ip']} ×{row['count']}" for row in sources[:3])
            active[key] = entry
            opened.append(key)
        elif value < clear and key in active:
            del active[key]
            closed.append(key)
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


def changes(state: dict, point: dict, packages: list[str] | None) -> list[str]:
    previous = state.get("last", {})
    events = service_changes(previous.get("services", {}), point["services"])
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
    details = point.get("auth_events") or {}
    for row in details.get("failed", []):
        events.append(f"Authentication failures: {row['count']} from {row['ip']} (user {row['user']}).")
    for row in details.get("accepted", []):
        events.append(f"Login accepted: {row['user']} from {row['ip']} ({row['method']}, {row['count']}x).")
    blocked = point.get("blocklistd")
    if blocked is not None:
        prior = state.get("blocklistd")
        if prior is None:
            events.append(f"Blocklist baseline: {len(blocked)} active block(s).")
        else:
            now = {(row["address"], row["port"]) for row in blocked}
            before = {(row["address"], row["port"]) for row in prior}
            for address, port in sorted(now - before):
                row = next(r for r in blocked if (r["address"], r["port"]) == (address, port))
                events.append(f"Blocked {address} port {port} ({row.get('nfail', '?')} failures).")
            for address, port in sorted(before - now):
                events.append(f"Block released: {address} port {port}.")
        state["blocklistd"] = blocked
    if point.get("blind") != previous.get("blind") and (point.get("blind") or previous):
        events.append("Unavailable sensors: " + (", ".join(point["blind"]) or "none"))
    return events
