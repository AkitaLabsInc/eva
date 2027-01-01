"""Peer selection criteria and result checks shared by direct and planned dispatch."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

MODES = ("first", "all", "best", "failover", "agree")
POLICY_PROPERTIES = {
    "mode": {
        "type": "string", "enum": list(MODES),
        "description": "Race for first, collect all, pick longest (best), try in order (failover), "
        "or require matching answers from a strict majority of distinct peers (agree, minimum two).",
    },
    "quorum": {"type": "integer", "minimum": 0, "maximum": 100,
               "description": "Minimum successful replies, or matching replies for agree."},
    "limit": {"type": "integer", "minimum": 0, "maximum": 100,
              "description": "Maximum peers to try in ranked order. Zero means no cap."},
    "peers": {"type": "array", "items": {"type": "string"}, "minItems": 1,
              "description": "Restrict recipients to these configured peer names."},
    "requires": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                 "description": "Require every additional capability, skill tag, role or host term."},
    "json_keys": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                  "description": "Require a JSON object with these non-null top-level fields."},
}


def _terms(args: dict, key: str) -> tuple[str, ...]:
    if key not in args:
        return ()
    raw = args[key]
    if isinstance(raw, str):
        raw = raw.split(",")
    if not isinstance(raw, list) or not raw or not all(isinstance(x, str) and x.strip() for x in raw):
        raise ValueError(f"'{key}' must be a non-empty list of names")
    return tuple(dict.fromkeys(x.strip() for x in raw))


def bounded_int(value: Any, name: str, low: int, high: int) -> int:
    if isinstance(value, str) and value.strip().isdecimal():
        value = int(value)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"'{name}' must be an integer from {low} to {high}")
    return value


@dataclass(frozen=True)
class DispatchPolicy:
    mode: str = "all"
    quorum: int = 0
    limit: int = 0
    peers: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    json_keys: tuple[str, ...] = ()

    @classmethod
    def parse(cls, args: dict, default_mode: str = "all") -> DispatchPolicy:
        mode = str(args.get("mode", default_mode)).strip().lower()
        if mode not in MODES:
            raise ValueError(f"'mode' must be one of {', '.join(MODES)}")
        quorum = bounded_int(args.get("quorum", 0), "quorum", 0, 100)
        limit = bounded_int(args.get("limit", 0), "limit", 0, 100)
        if mode == "failover" and quorum > 1:
            raise ValueError("failover stops at one valid reply, use quorum 0 or 1")
        if limit and limit < max(quorum, 2 if mode == "agree" else 1):
            raise ValueError("'limit' is too small to reach the required number of replies")
        keys = _terms(args, "json_keys")
        if any(not re.fullmatch(r"[a-zA-Z0-9_-]+", key) for key in keys):
            raise ValueError("'json_keys' allows letters, digits, underscores and hyphens")
        return cls(mode, quorum, limit, _terms(args, "peers"),
                   tuple(term.lower() for term in _terms(args, "requires")), keys)

    def task_fields(self) -> dict:
        # Preserve saved plan identities when all optional controls are absent.
        fields = {"mode": self.mode, "quorum": self.quorum}
        if self.limit:
            fields["limit"] = self.limit
        for key in ("peers", "requires", "json_keys"):
            values = getattr(self, key)
            if values:
                fields[key] = list(values)
        return fields

    def required(self, selected: int) -> int:
        if self.mode == "agree":
            return max(2, selected // 2 + 1, self.quorum)
        return max(self.quorum, 1)

    def prompt(self, message: str) -> str:
        if not self.json_keys:
            return message
        return message + "\n\nReply with only a JSON object containing the fields: " + ", ".join(self.json_keys)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def _checked_json(text: str, keys: tuple[str, ...]) -> str:
    try:
        obj = json.loads(text, object_pairs_hook=_unique_object)
        if not isinstance(obj, dict):
            raise ValueError("expected an object")
        canonical = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
        # A string field may later be substituted into an outgoing UTF-8 message.
        json.dumps(obj, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid JSON object") from exc
    for key in keys:
        value = obj.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"missing or empty JSON field '{key}'")
    return canonical


@dataclass(frozen=True)
class Reply:
    peer: str
    text: str
    error: str = ""

    @classmethod
    def check(cls, name: str, text: str, policy: DispatchPolicy) -> Reply:
        if text.startswith("Error:"):
            return cls(name, "", text)
        if not text.strip():
            return cls(name, "", "Error: empty reply")
        if policy.json_keys:
            try:
                text = _checked_json(text, policy.json_keys)
            except ValueError as exc:
                return cls(name, "", f"Error: {exc}")
        return cls(name, text)


@dataclass(frozen=True)
class Decision:
    replies: tuple[Reply, ...]
    selected: tuple[str, ...] = ()
    result: str = ""
    error: str = ""

    def evidence(self, attempt: int) -> list[dict]:
        rows = []
        for reply in self.replies:
            status = "selected" if reply.peer in self.selected else "valid"
            row = {"peer": reply.peer, "attempt": attempt, "status": status}
            if reply.error:
                row.update(status="error", detail=reply.error[:240])
            elif reply.peer not in self.selected:
                row["detail"] = reply.text[:240]
            rows.append(row)
        return rows


def decide(policy: DispatchPolicy, replies: tuple[Reply, ...]) -> Decision:
    """Resolve one attempt. A timeout or invalid answer never lowers the agreement threshold."""
    valid = [item for item in replies if not item.error]
    required = policy.required(len(replies))
    if policy.mode == "agree":
        groups: dict[str, list[str]] = {}
        for item in valid:
            groups.setdefault(item.text.strip(), []).append(item.peer)
        result, peers = max(groups.items(), key=lambda pair: len(pair[1]), default=("", []))
        if len(peers) < required:
            return Decision(replies, error=f"no agreement: {len(peers)}/{required} matching replies")
        return Decision(replies, tuple(peers), result)
    if not valid:
        errors = "; ".join(f"{r.peer}: {r.error}" for r in replies)
        return Decision(replies, error=f"all peers failed — {errors}")
    if len(valid) < required:
        return Decision(replies, error=f"quorum not reached: {len(valid)}/{required} successful reply(ies)")
    if policy.mode == "all" and len(valid) > 1:
        result = "\n".join(f"--- {r.peer} ---\n{r.text}" for r in valid)
        return Decision(replies, tuple(r.peer for r in valid), result)
    # Existing plans use longest valid reply when requesting multiple successes.
    longest = policy.mode == "best" or policy.quorum > 1
    pick = max(valid, key=lambda r: len(r.text)) if longest else valid[0]
    return Decision(replies, (pick.peer,), pick.text)
