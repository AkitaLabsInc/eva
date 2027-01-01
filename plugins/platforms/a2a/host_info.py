"""Host facts for the A2A Agent Card and swarm node records (EvaOS body awareness).

Machine facts come from ``hermes_platform.host`` — the one answer for OS family, native
architecture, CPU identity and RAM — and carry no hostname, username or path. Values are
strings, ints and bools only: Agent Card signatures canonicalise the card as JCS (RFC 8785),
which refuses floats. ``A2A_ADVERTISE_HOST=false`` keeps the block off the public card.
"""

from __future__ import annotations

import logging
from typing import Any

from gateway.platforms._shared import get_scoped_secret as _get_scoped_secret

logger = logging.getLogger(__name__)

_OS_NAMES = {
    "darwin": "macOS",
    "win32": "Windows",
    "linux": "Linux",
    "freebsd": "FreeBSD",
    "netbsd": "NetBSD",
    "adamantium": "Adamantium",
}
_CPU_MODEL_LIMIT = 120


def advertise_enabled() -> bool:
    """False only when ``A2A_ADVERTISE_HOST`` is explicitly false-y (default: advertise)."""
    raw = str(_get_scoped_secret("A2A_ADVERTISE_HOST", "") or "").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _collect() -> dict[str, Any]:
    from hermes_platform.host import facts, summary

    block = summary.machine_facts()
    machine = block.get("machine") or {}
    host: dict[str, Any] = {}
    os_family = str(machine.get("os_family") or "")
    if os_family:
        host["os_family"] = os_family
    release = str(machine.get("os_release") or "").strip()
    if release:
        host["os_release"] = release
    label = " ".join(part for part in (_OS_NAMES.get(os_family, ""), release) if part)
    if machine.get("os_distribution") == "adamantium" and machine.get("os_edition"):
        host["os_distribution"] = "adamantium"
        host["os_edition"] = machine["os_edition"]
        label = f"Adamantium {host['os_edition']} ({label})"
    if label:
        host["os"] = label
    for key, source in (
        ("arch", machine.get("native_arch")),
        ("cpu_model", machine.get("cpu_model")),
        ("ram_gb", machine.get("ram_gb")),
        ("gpu_class", machine.get("gpu_class")),
        ("machine_kind", block.get("machine_kind")),
    ):
        if source not in (None, ""):
            host[key] = source
    if isinstance(host.get("cpu_model"), str):
        host["cpu_model"] = host["cpu_model"][:_CPU_MODEL_LIMIT]
    cpu_count = facts.cpu_count()
    if isinstance(cpu_count, int) and cpu_count > 0:
        host["cpu_count"] = cpu_count
    host["has_nvidia_gpu"] = bool(block.get("has_nvidia_gpu"))
    return host


def host_facts() -> dict[str, Any]:
    """Advertisable host facts, or ``{}`` when disabled or unavailable (never raises)."""
    if not advertise_enabled():
        return {}
    try:
        return _collect()
    except Exception:
        logger.warning("A2A: host facts unavailable", exc_info=True)
        return {}


def host_summary(host: Any) -> str:
    """One-line display for a card's ``host`` block, e.g. ``NetBSD 10.0 · x86_64 · 4 CPU · 8 GB``."""
    if not isinstance(host, dict):
        return ""
    parts: list[str] = []
    label = str(host.get("os") or "").strip() or " ".join(
        str(host.get(key) or "").strip() for key in ("os_family", "os_release")
    ).strip()
    if label:
        parts.append(label)
    if host.get("arch"):
        parts.append(str(host["arch"]))
    if host.get("cpu_count"):
        parts.append(f"{host['cpu_count']} CPU")
    if host.get("ram_gb"):
        parts.append(f"{host['ram_gb']} GB")
    if host.get("gpu_class"):
        parts.append(str(host["gpu_class"]))
    if host.get("machine_kind"):
        parts.append(str(host["machine_kind"]))
    return " · ".join(parts)
