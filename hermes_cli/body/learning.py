"""Local baselines and recovery outcomes. No model calls, log text or generated policy."""
from __future__ import annotations

from statistics import median

# Two-minute cron, with one minute of scheduling tolerance.
MAX_INTERVAL = 180


def interval(state: dict, point: dict) -> int | None:
    prior = state.get("last") or {}
    if point.get("boot") is None or prior.get("boot") != point["boot"]:
        return None
    if type(prior.get("at")) is not int or type(point.get("at")) is not int:
        return None
    return point["at"] - prior["at"]


def consecutive(state: dict, point: dict) -> bool:
    elapsed = interval(state, point)
    return elapsed is not None and 0 < elapsed <= MAX_INTERVAL


def _metrics(state: dict, point: dict) -> dict:
    """Observed value, smallest meaningful change and maximum value eligible for training."""
    sensitive = state.get("sensitivity") == "sensitive"
    metrics = {
        "load": (point.get("load_per_cpu"), .2 if sensitive else .35, .8),
        "memory": (point.get("memory_pct"), 10 if sensitive else 15, 88),
    }
    for name in ("dashboard", "webapp"):
        key = name + "-ms"
        elapsed = (point.get("probe_ms") or {}).get(name)
        if elapsed is None and key not in state.get("learning", {}):
            continue
        # A timeout measures the probe budget. It cannot establish normal response time.
        value = elapsed if (point.get("probes") or {}).get(name) is True else None
        metrics[key] = (value, 125 if sensitive else 250, 1000)
    return metrics


def _threshold(memory: dict, history: list, margin: float) -> float:
    center = median(history)
    spread = median(abs(v - center) for v in history)
    limit = center + max(margin, 6 * spread)
    memory.update(median=round(center, 3), threshold=round(limit, 3))
    return limit


def _deviation(state: dict, point: dict, key: str, value: float | None, margin: float) -> int | None:
    """Require three sustained readings outside a robust, bounded normal range."""
    memory = state.setdefault("learning", {}).setdefault(key, {})
    history = state.setdefault("baseline", {}).setdefault(key, [])
    memory["samples"] = len(history)
    if not consecutive(state, point):
        memory["consecutive"] = 0
    if value is None or len(history) < 30:
        memory["consecutive"] = 0
        return None
    limit = _threshold(memory, history, margin)
    active = "unusual-" + key in state.get("active", {})
    if value >= limit or active and value >= limit - margin / 3:
        memory["consecutive"] = min(memory.get("consecutive", 0) + 1, 3)
        return 1 if memory["consecutive"] == 3 else None
    memory["consecutive"] = 0
    return 0


def observations(state: dict, point: dict) -> dict:
    return {"unusual-" + key: (_deviation(state, point, key, value, margin), 1, 1)
            for key, (value, margin, _) in _metrics(state, point).items()}


def learn(state: dict, point: dict) -> None:
    """Commit eligible readings only after all sensors agree this sample is incident-free."""
    for key, (value, margin, ceiling) in _metrics(state, point).items():
        memory = state["learning"][key]
        if value is None or value >= ceiling or memory["consecutive"]:
            continue
        history = state["baseline"][key]
        history.append(value)
        del history[:-120]
        memory["samples"] = len(history)
        if len(history) == 30:
            _threshold(memory, history, margin)


def _confirmed(name: str, point: dict, row: dict, attempt: dict) -> bool | None:
    if row.get("status") == "down":
        return False
    if row.get("status") != "running":
        return None
    probes = point.get("probes", {})
    if name == "eva_dashboard":
        return probes.get("dashboard")
    if name == "pulse":
        return point.get("pulse") is not None
    if name.startswith("eva_gateway_"):
        if "webapp" in probes or attempt.get("webapp_required") or point.get("webapp_required") is not False:
            return probes.get("webapp")
    return True


def verify(state: dict, point: dict) -> list[str]:
    """Do not take a start command's exit code as proof of a repair."""
    events = []
    pending = state.get("pending_repairs", {})
    for name, attempt in list(pending.items()):
        row = point["services"].get(name, {})
        age = point["at"] - attempt["at"]
        if point["boot"] != attempt["boot"] or age > 900 or row.get("enabled") is False:
            del pending[name]
            events.append(f"Recovery {name} unverified. No comparable follow-up.")
            continue
        if age < 60 or row.get("enabled") is not True:
            continue
        result = _confirmed(name, point, row, attempt)
        if result is None:
            continue
        del pending[name]
        record = state.setdefault("learning", {}).setdefault("repairs", {}).setdefault(
            name, {"failed": 0, "verified": 0, "cooldown_seconds": 3600})
        outcome = "verified" if result else "failed"
        record[outcome] += 1
        record["cooldown_seconds"] = 3600 if result else min(86400, 2 * record["cooldown_seconds"])
        record.update(last=outcome, at=point["at"])
        events.append(f"Recovery {name} {outcome} on follow-up. Cooldown {record['cooldown_seconds'] // 3600}h.")
    return events


def cooldown(state: dict, name: str) -> int:
    return state.get("learning", {}).get("repairs", {}).get(name, {}).get("cooldown_seconds", 3600)
