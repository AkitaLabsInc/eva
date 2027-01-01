"""Live swarm health: a node's body readings advertised on its Agent Card.

Each Eva node advertises a ``swarm`` block on its Agent Card — the health tier plus the live
readings behind it: 1-minute load as a percentage of CPU capacity, memory in use, uptime, the
hottest readable sensor, active inbound A2A tasks, and the optional ``A2A_SWARM_ROLE``. The
readings come from ``hermes_platform.host.vitals`` (the host as Eva's body) and are ints and short
strings only: Agent Card signatures canonicalise the card as JCS (RFC 8785), which refuses
floats. No hostname, path or environment input is included. ``A2A_ADVERTISE_HEALTH=false`` keeps
the block off the public card.

Peers use the block for health-aware routing: ``swarm_nodes`` shows it, dispatch/plan/vote rank a
healthier online peer ahead of a more loaded one (and never skip a peer that is the only match),
and capability matching accepts ``A2A_SWARM_ROLE`` as a token (e.g. ``capability="worker"``).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from gateway.platforms._shared import get_scoped_secret as _get_scoped_secret

logger = logging.getLogger(__name__)

_ROLES = frozenset({"coordinator", "worker", "leaf"})
# Health tiers, worst last. The degraded thresholds mirror hermes_platform.host.vitals warnings.
_LOAD_BUSY_PCT = 100
_LOAD_DEGRADED_PCT = 200
_LOAD_CRITICAL_PCT = 300
_MEM_BUSY_PCT = 75
_MEM_DEGRADED_PCT = 90
_MEM_CRITICAL_PCT = 95
_TIER_RANK = {"ok": 0, "busy": 1, "degraded": 2, "critical": 3}


def advertise_enabled() -> bool:
    """False only when ``A2A_ADVERTISE_HEALTH`` is explicitly false-y (default: advertise)."""
    raw = str(_get_scoped_secret("A2A_ADVERTISE_HEALTH", "") or "").strip().lower()
    return raw not in ("0", "false", "no", "off")


def swarm_role() -> str:
    """``A2A_SWARM_ROLE`` (coordinator|worker|leaf), or "" when unset or unrecognised."""
    raw = str(_get_scoped_secret("A2A_SWARM_ROLE", "") or "").strip().lower()
    return raw if raw in _ROLES else ""


def _tier(load_pct: int | None, mem_pct: int | None) -> str:
    if (load_pct is not None and load_pct >= _LOAD_CRITICAL_PCT) or (
        mem_pct is not None and mem_pct >= _MEM_CRITICAL_PCT
    ):
        return "critical"
    if (load_pct is not None and load_pct >= _LOAD_DEGRADED_PCT) or (
        mem_pct is not None and mem_pct >= _MEM_DEGRADED_PCT
    ):
        return "degraded"
    if (load_pct is not None and load_pct >= _LOAD_BUSY_PCT) or (
        mem_pct is not None and mem_pct >= _MEM_BUSY_PCT
    ):
        return "busy"
    return "ok"


def _collect(active_tasks: int | None = None) -> dict[str, Any]:
    from hermes_platform.host import facts, vitals

    block: dict[str, Any] = {}
    load_pct: int | None = None
    load = vitals.load_average()
    cpu_count = facts.cpu_count()
    if load is not None and isinstance(cpu_count, int) and cpu_count > 0:
        load_pct = max(0, min(999, round(load[0] * 100 / cpu_count)))
        block["load_pct"] = load_pct
    mem_pct: int | None = None
    mem = vitals.memory().percent_used
    if mem is not None:
        mem_pct = max(0, min(100, round(mem)))
        block["mem_pct"] = mem_pct
    uptime = vitals.uptime_seconds()
    if uptime is not None:
        block["uptime_s"] = max(0, int(uptime))
    temp = vitals.temperature_celsius()
    if temp is not None:
        block["temp_c"] = round(temp)
    if isinstance(active_tasks, int) and not isinstance(active_tasks, bool) and active_tasks >= 0:
        block["active_tasks"] = active_tasks
    role = swarm_role()
    if role:
        block["role"] = role
    block["health"] = _tier(load_pct, mem_pct)
    return block


def _uptime_text(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        hours, minutes = divmod(seconds // 60, 60)
        return f"{hours}h" if minutes == 0 else f"{hours}h{minutes}m"
    days, hours = divmod(seconds // 3600, 24)
    return f"{days}d" if hours == 0 else f"{days}d{hours}h"


def health_summary(block: Any) -> str:
    """One-line display, e.g. ``worker · health ok · load 12% · mem 41% · up 2h``; "" when absent."""
    if not isinstance(block, dict) or not block:
        return ""
    parts: list[str] = []
    role = str(block.get("role") or "").strip()
    if role:
        parts.append(role)
    tier = str(block.get("health") or "").strip()
    if tier:
        parts.append(f"health {tier}")
    load_pct = block.get("load_pct")
    if isinstance(load_pct, int) and not isinstance(load_pct, bool):
        parts.append(f"load {load_pct}%")
    mem_pct = block.get("mem_pct")
    if isinstance(mem_pct, int) and not isinstance(mem_pct, bool):
        parts.append(f"mem {mem_pct}%")
    active = block.get("active_tasks")
    if isinstance(active, int) and not isinstance(active, bool):
        parts.append(f"tasks {active}")
    temp_c = block.get("temp_c")
    if isinstance(temp_c, int) and not isinstance(temp_c, bool):
        parts.append(f"temp {temp_c}°C")
    uptime = block.get("uptime_s")
    if isinstance(uptime, int) and not isinstance(uptime, bool):
        parts.append(f"up {_uptime_text(uptime)}")
    return " · ".join(parts)


def health_rank(block: Any) -> int:
    """Routing rank: 0 for ok or unknown, 1 busy, 2 degraded, 3 critical."""
    if not isinstance(block, dict):
        return 0
    return _TIER_RANK.get(str(block.get("health") or "").strip().lower(), 0)


def health_block(*, active_tasks: int | None = None) -> dict[str, Any]:
    """The advertizable ``swarm`` block, or ``{}`` when advertising is off or unavailable."""
    if not advertise_enabled():
        return {}
    try:
        return _collect(active_tasks)
    except Exception:
        logger.warning("A2A: swarm health unavailable", exc_info=True)
        return {}


def swarm_health(args: dict | None = None, **_: Any) -> str:
    """Show this node's live swarm health and the ``swarm`` block its Agent Card advertises."""
    try:
        block = _collect(None)
    except Exception:
        logger.warning("A2A: swarm health unavailable", exc_info=True)
        block = {}
    lines = [f"Swarm health: {health_summary(block) or 'unavailable'}"]
    if advertise_enabled():
        lines.append(
            "Agent Card: advertises this block as 'swarm' (A2A_ADVERTISE_HEALTH=false hides it)."
        )
        if block:
            lines.append("Card block: " + json.dumps(block, sort_keys=True, ensure_ascii=False))
    else:
        lines.append("Agent Card: swarm block hidden (A2A_ADVERTISE_HEALTH=false).")
    lines.append("swarm_nodes shows peer health; dispatch, vote and planning prefer healthier peers.")
    return "\n".join(lines)
