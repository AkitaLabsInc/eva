"""Local baselines and recovery outcomes. No model calls, log text or generated policy."""
from __future__ import annotations

from statistics import median


def _deviation(state: dict, point: dict, key: str, field: str, margin: float, ceiling: float) -> int | None:
    """Require three sustained readings outside a robust, bounded normal range."""
    memory = state.setdefault("learning", {}).setdefault(key, {})
    history = state.setdefault("baseline", {}).setdefault(key, [])
    prior = state.get("last") or {}
    elapsed = point["at"] - prior.get("at", 0)
    if point["boot"] != prior.get("boot") or not 0 < elapsed <= 300:
        memory["consecutive"] = 0
    value = point.get(field)
    if value is None:
        memory["consecutive"] = 0
        return None
    active = "unusual-" + key in state.get("active", {})
    if len(history) >= 30:
        center = median(history)
        spread = median(abs(v - center) for v in history)
        limit = center + max(margin, 6 * spread)
        memory.update(median=round(center, 3), threshold=round(limit, 3))
        if value >= limit or active and value >= limit - margin / 3:
            memory["consecutive"] = min(memory.get("consecutive", 0) + 1, 3)
            return 1 if memory["consecutive"] == 3 else None
    memory["consecutive"] = 0
    if value < ceiling and not active and not state.get("active"):
        history.append(value)
        del history[:-120]
    memory["samples"] = len(history)
    return 0 if len(history) >= 30 else None


def observations(state: dict, point: dict) -> dict:
    sensitive = state.get("sensitivity") == "sensitive"
    load = _deviation(state, point, "load", "load_per_cpu", .2 if sensitive else .35, .8)
    memory = _deviation(state, point, "memory", "memory_pct", 10 if sensitive else 15, 88)
    return {"unusual-load": (load, 1, 1), "unusual-memory": (memory, 1, 1)}


def _confirmed(name: str, point: dict, row: dict) -> bool | None:
    if row.get("status") == "down":
        return False
    if row.get("status") != "running":
        return None
    probes = point.get("probes", {})
    if name == "eva_dashboard":
        return probes.get("dashboard")
    if name == "pulse":
        return point.get("pulse") is not None
    if name.startswith("eva_gateway_") and "webapp" in probes:
        return probes["webapp"]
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
        result = _confirmed(name, point, row)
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
