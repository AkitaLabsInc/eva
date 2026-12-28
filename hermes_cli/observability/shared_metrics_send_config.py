"""Configuration for shared-metrics transmission."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SendConfig:
    """Resolved transmission settings."""

    #: Collection is on. Nothing is packaged or sent without it.
    enabled: bool
    #: Transmission is on AND permitted (that is, collection is also on).
    send: bool
    #: Where packages are POSTed.
    endpoint: str


def resolve_send_config(config: dict | None) -> SendConfig:
    """Only local diagnostics are available in this build."""
    return SendConfig(enabled=False, send=False, endpoint="")
