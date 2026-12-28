"""Compatibility for local profiles that previously offered shared telemetry."""

from __future__ import annotations

from typing import Any

OFFER_VERSION = 2


def consent_state(raw_cfg: Any) -> dict:
    """Shared telemetry is unavailable even for a profile imported from an upstream release."""
    return {"enabled": False, "send": False, "decided": True, "reask": False}


def set_answer(target: dict, enabled: bool, send: bool) -> None:
    """Write one answer into a config mapping: both opt-ins plus the offer version that settles it."""
    telemetry = target.get("telemetry")
    if not isinstance(telemetry, dict):
        telemetry = target["telemetry"] = {}
    section = telemetry.get("shared_metrics")
    if not isinstance(section, dict):
        section = telemetry["shared_metrics"] = {}
    section["enabled"], section["send"] = enabled, enabled and send
    section["offer_version"] = OFFER_VERSION


def save_consent(enabled: bool, send: bool, config: dict | None = None) -> None:
    if enabled or send:
        raise ValueError("Shared metrics are unavailable on this host.")
    if config is not None:
        set_answer(config, False, False)


def offer_consent(config: dict | None = None, *, reask: bool = False) -> bool:
    return False


def offer_consent_if_undecided(config: dict | None = None) -> None:
    return None


def offer_consent_before_chat(args: Any) -> None:
    return None
