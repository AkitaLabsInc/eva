"""Ordering for skill lists: skills authored by Akita Labs / Eva lead every list."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, TypeVar

T = TypeVar("T")

_EVA_MARKERS = ("akita labs", "akita labs inc", "eva")


def is_eva_author(author: Any) -> bool:
    """True when an ``author`` string names Akita Labs or Eva (our own skills)."""
    text = str(author or "").lower()
    return any(marker in text for marker in _EVA_MARKERS)


def eva_first(rows: Iterable[T], author_of=lambda row: None) -> list[T]:
    """Stable partition: rows authored by Akita Labs / Eva first, everything else after."""
    rows = list(rows)
    return [r for r in rows if is_eva_author(author_of(r))] + [
        r for r in rows if not is_eva_author(author_of(r))
    ]
