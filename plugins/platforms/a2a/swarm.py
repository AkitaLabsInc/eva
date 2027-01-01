"""Swarm layer for the A2A platform plugin: multi-node membership, health-aware dispatch and
peer voting over the A2A client transport.

Configured ``a2a_agents`` peers form a swarm. Each peer's Agent Card is probed for liveness
and latency, its advertised skills join the capability match, and dispatch/vote rank online
peers ahead of offline ones. Stdlib only; transport, card trust, redaction and audit stay in
``tools``/``security``.
"""

from __future__ import annotations

import http.client
import re
import threading
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from . import host_info, node_identity, security, swarm_discovery, swarm_health, swarm_trust

_PROBE_TIMEOUT = 5
_MEMBERSHIP_TTL = 30.0
_MAX_WORKERS = 6
_OFFLINE_LATENCY = 10**9


def _tools():
    """Resolve the sibling ``tools`` module lazily (tools imports this module for registration)."""
    from . import tools

    return tools


def _str(description: str) -> dict:
    return {"type": "string", "description": description}


_lock = threading.Lock()
_cache: dict[str, Any] = {"signature": None, "at": 0.0, "nodes": {}}


def _error_text(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return str(exc.reason)
    return str(exc) or type(exc).__name__


def _skill_entries(card: dict) -> list[dict]:
    entries = []
    for raw in card.get("skills") or []:
        if not isinstance(raw, dict):
            continue
        entries.append(
            {
                "id": str(raw.get("id") or ""),
                "name": str(raw.get("name") or raw.get("id") or ""),
                "description": str(raw.get("description") or ""),
                "tags": [str(t) for t in (raw.get("tags") or [])],
            }
        )
    return entries


def _probe(name: str, entry: dict, timeout: float = _PROBE_TIMEOUT) -> dict:
    """Probe one peer's Agent Card -> node record (never raises for transport/trust failures)."""
    tools = _tools()
    url = str(entry.get("url") or "")
    node: dict[str, Any] = {
        "name": name,
        "url": url,
        "configured_capabilities": [str(c) for c in (entry.get("capabilities") or [])],
        "online": False,
        "latency_ms": None,
        "description": "",
        "skills": [],
        "host": {},
        "swarm": {},
        "node_id": "",
        "pinned": False,
        "error": "",
        "rejected": False,
    }
    if not url:
        node["error"] = "missing url"
        return node
    started = time.monotonic()
    try:
        card = tools._fetch_card(url, tools._auth_header(entry.get("auth") or {}), timeout)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        node["error"] = _error_text(exc)
        return node
    node["latency_ms"] = round((time.monotonic() - started) * 1000)
    trusted, reason = security.verify_peer_card(card)
    if trusted:
        trusted, reason = swarm_trust.check_for_url(card, url)
    if not trusted:
        node["rejected"] = True
        node["error"] = f"card rejected: {reason}"
        return node
    node["online"] = True
    if isinstance(card, dict):
        node["description"] = str(card.get("description") or "")
        node["skills"] = _skill_entries(card)
        host = card.get("host")
        node["host"] = host if isinstance(host, dict) else {}
        swarm = card.get("swarm")
        node["swarm"] = swarm if isinstance(swarm, dict) else {}
        block = card.get("node")
        if isinstance(block, dict):
            node_id = str(block.get("id") or "")
            node["node_id"] = node_id
            node["pinned"] = bool(node_id) and node_id in swarm_trust.load_pins()
    return node


def _signature(peers: dict) -> tuple:
    return tuple(
        (
            name,
            str(entry.get("url") or ""),
            tuple(sorted(str(c) for c in (entry.get("capabilities") or []))),
        )
        for name, entry in peers.items()
    )


def _membership(
    *, refresh: bool = False, timeout: float = _PROBE_TIMEOUT, extra_urls: list[str] | None = None
) -> dict[str, dict]:
    """Probe configured peers concurrently -> name -> node record, cached for _MEMBERSHIP_TTL.

    Extra URLs are probed alongside configured peers but never cached or added to config."""
    peers = dict(_tools()._configured_peers() or {})
    signature = _signature(peers)
    with _lock:
        fresh = (
            not refresh
            and not extra_urls
            and _cache["signature"] == signature
            and time.monotonic() - _cache["at"] < _MEMBERSHIP_TTL
        )
        cached = dict(_cache["nodes"]) if fresh else None
    if cached is not None:
        return cached
    items = list(peers.items())
    known_urls = {str(entry.get("url") or "") for _, entry in items}
    for raw_url in extra_urls or []:
        url = str(raw_url or "").strip()
        if url and url not in known_urls:
            items.append((f"url:{url}", {"url": url}))
            known_urls.add(url)
    ordered: dict[str, dict] = {}
    if items:
        with ThreadPoolExecutor(max_workers=min(len(items), _MAX_WORKERS)) as pool:
            futures = [(name, pool.submit(_probe, name, entry, timeout)) for name, entry in items]
        ordered = {name: future.result() for name, future in futures}
    if not extra_urls:
        with _lock:
            _cache["signature"] = signature
            _cache["at"] = time.monotonic()
            _cache["nodes"] = ordered
    return ordered


def _ranked(nodes: dict[str, dict]) -> list[tuple[str, dict]]:
    """Online peers first, then advertised health tier, then lowest latency, then name."""

    def key(item: tuple[str, dict]) -> tuple[int, int, int, str]:
        name, node = item
        latency = node.get("latency_ms")
        return (
            0 if node.get("online") else 1,
            swarm_health.health_rank(node.get("swarm")),
            latency if isinstance(latency, int) else _OFFLINE_LATENCY,
            name,
        )

    return sorted(nodes.items(), key=key)


def _node_terms(node: dict) -> set[str]:
    terms = {str(c).strip().lower() for c in node.get("configured_capabilities") or []}
    for skill in node.get("skills") or []:
        terms.add(str(skill.get("id") or "").lower())
        terms.add(str(skill.get("name") or "").lower())
        terms.update(str(t).strip().lower() for t in skill.get("tags") or [])
    host = node.get("host")
    if isinstance(host, dict):
        for key in ("os_family", "arch", "machine_kind", "gpu_class"):
            value = str(host.get(key) or "").strip().lower()
            if value and value not in ("none", "unknown"):
                terms.add(value)
    swarm = node.get("swarm")
    if isinstance(swarm, dict):
        role = str(swarm.get("role") or "").strip().lower()
        if role:
            terms.add(role)
    terms.discard("")
    return terms


def _node_matches(node: dict, capability: str) -> bool:
    cap = capability.strip().lower()
    if cap in ("", "*"):
        return True
    return cap in _node_terms(node)


def _int_arg(value: Any, default: int, low: int, high: int) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, num))


def _flag_arg(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _targets(
    capability: str, limit: int = 0
) -> tuple[list[tuple[str, dict]], list[tuple[str, dict]]]:
    """(targets to call with raw peer entries, all matched nodes) in health-ranked order.

    Online matched peers win; if none probed online the matched peers are still attempted so a
    transient probe failure cannot make an otherwise configured swarm unreachable. A peer whose
    Agent Card failed trust verification is never a target — trust is not retried as reachability."""
    peers = dict(_tools()._configured_peers() or {})
    matched = [
        (name, node) for name, node in _ranked(_membership()) if _node_matches(node, capability)
    ]
    online = [(name, node) for name, node in matched if node.get("online")]
    reachable = [(name, node) for name, node in matched if not node.get("rejected")]
    selected = online or reachable
    if limit > 0:
        selected = selected[:limit]
    targets = [(name, peers.get(name) or {"url": node.get("url", "")}) for name, node in selected]
    return targets, matched


def _no_targets_error(capability: str, matched: list[tuple[str, dict]]) -> str:
    if matched:
        detail = "; ".join(
            f"{name}: {node.get('error') or 'unavailable'}" for name, node in matched
        )
        return (
            f"Error: {len(matched)} peer(s) match '{capability}' but none are callable — {detail}."
        )
    return f"Error: no configured peers advertise capability '{capability}'."


def _run_dispatch(
    targets: list[tuple[str, dict]], message: str, context_id: str, mode: str
) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    call_peer = _tools()._call_peer_sync
    with ThreadPoolExecutor(max_workers=min(len(targets), _MAX_WORKERS)) as pool:
        futures = {
            pool.submit(call_peer, name, entry, message, context_id): name
            for name, entry in targets
        }
        for future in as_completed(futures):
            if future.cancelled():
                continue
            results.append(future.result())
            if mode == "first" and not results[-1][1].startswith("Error:"):
                for pending in futures:
                    pending.cancel()
                break
    order = {name: index for index, (name, _) in enumerate(targets)}
    results.sort(key=lambda item: order.get(item[0], len(order)))
    return results


def _format_node(node: dict) -> str:
    status = (
        f"online {node.get('latency_ms', 0)}ms"
        if node.get("online")
        else f"offline ({node.get('error') or 'unreachable'})"
    )
    extras = []
    caps = sorted(set(node.get("configured_capabilities") or []))
    if caps:
        extras.append(f"caps: {', '.join(caps)}")
    skills = [s.get("name") or s.get("id") for s in node.get("skills") or []]
    skills = [s for s in skills if s]
    if skills:
        extras.append(f"skills: {', '.join(skills)}")
    host_text = host_info.host_summary(node.get("host"))
    if host_text:
        extras.append(host_text)
    if node.get("node_id"):
        extras.append(
            f"node {node['node_id']}" + (" (pinned)" if node.get("pinned") else "")
        )
    health_text = swarm_health.health_summary(node.get("swarm"))
    if health_text:
        extras.append(health_text)
    if node.get("description") and node.get("online"):
        extras.append(str(node["description"]))
    suffix = f" — {'; '.join(extras)}" if extras else ""
    return f"  - {node.get('name')}: {status}{suffix}"


def _membership_report(nodes: dict[str, dict], title: str) -> str:
    if not nodes:
        return (
            "No A2A peers configured. Add peers under 'a2a_agents' in config.yaml "
            "(name -> {url, auth, capabilities})."
        )
    online = sum(1 for node in nodes.values() if node.get("online"))
    lines = [f"{title}: {len(nodes)} peer(s), {online} online"]
    lines.extend(_format_node(node) for _, node in _ranked(nodes))
    return "\n".join(lines)


def swarm_nodes(args: dict | None = None, **_: Any) -> str:
    """List swarm peers with liveness, latency and advertised capabilities (cached ~30s)."""
    return _membership_report(_membership(), "Swarm nodes")


def swarm_discover(args: dict | None = None, **_: Any) -> str:
    """Probe configured peers (plus optional extra URLs) now and list their advertised skills."""
    args = args or {}
    raw_urls = args.get("urls")
    if isinstance(raw_urls, str):
        extra = [url.strip() for url in raw_urls.split(",") if url.strip()]
    elif isinstance(raw_urls, (list, tuple)):
        extra = [str(url).strip() for url in raw_urls if str(url).strip()]
    else:
        extra = []
    notes = []
    if _flag_arg(args.get("tailnet")):
        port = _int_arg(args.get("port"), swarm_discovery.default_port(), 1, 65535)
        tailnet_urls, note = swarm_discovery.tailnet_urls(port)
        notes.append(note)
        seen = set(extra)
        for url in tailnet_urls:
            if url not in seen:
                extra.append(url)
                seen.add(url)
    timeout = _int_arg(args.get("timeout"), _PROBE_TIMEOUT, 1, 60)
    nodes = _membership(refresh=True, timeout=timeout, extra_urls=extra)
    lines = [_membership_report(nodes, "Swarm discovery")]
    skills_lines = []
    for _peer, node in _ranked(nodes):
        for skill in node.get("skills") or []:
            label = skill.get("name") or skill.get("id") or "?"
            desc = skill.get("description") or ""
            skills_lines.append(f"  {node.get('name')} / {label}: {desc}".rstrip(": "))
    if skills_lines:
        lines.append("Advertised skills:")
        lines.extend(skills_lines)
    lines.extend(notes)
    return "\n".join(lines)


def swarm_dispatch(args: dict, **_: Any) -> str:
    """Fan-out a task to capability-matched peers ranked online-first then by latency.

    Modes: ``all``, ``first`` (first successful), ``best`` (longest successful). ``quorum``
    requires N successful replies and the reply says whether the quorum was reached."""
    capability = str(args.get("capability") or "*").strip() or "*"
    message = str(args.get("message") or args.get("task") or "").strip()
    if not message:
        return "Error: 'message' is required."
    mode = str(args.get("mode") or "all").strip().lower()
    mode = mode if mode in ("all", "first", "best") else "all"
    quorum = _int_arg(args.get("quorum"), 0, 0, 100)
    limit = _int_arg(args.get("limit"), 0, 0, 100)
    context_id = str(args.get("context_id") or "").strip()
    targets, matched = _targets(capability, limit)
    if not targets:
        return _no_targets_error(capability, matched)
    results = _run_dispatch(targets, message, context_id, mode)
    successes = [(name, reply) for name, reply in results if not reply.startswith("Error:")]
    header = f"Dispatched '{capability}' to {len(results)} of {len(matched)} matched peer(s)"
    if quorum:
        verdict = "quorum reached" if len(successes) >= quorum else "quorum NOT reached"
        header += f" — {verdict}: {len(successes)}/{quorum} successful reply(ies)"
        if len(successes) < quorum:
            return "\n".join(
                [header]
                + [line for name, reply in results for line in (f"\n--- {name} ---", reply)]
            )
    if mode in ("best", "first"):
        if not successes:
            return "\n".join(
                [header, "All peers failed:"]
                + [f"  {name}: {reply}" for name, reply in results]
            )
        pick = max(successes, key=lambda item: len(item[1])) if mode == "best" else successes[0]
        return f"{header}\n[{mode}: {pick[0]}]\n{pick[1]}"
    return "\n".join(
        [header] + [line for name, reply in results for line in (f"\n--- {name} ---", reply)]
    )


def _options_arg(raw: Any) -> list[str]:
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",")]
    if not isinstance(raw, (list, tuple)):
        return []
    options: list[str] = []
    seen: set[str] = set()
    for item in raw:
        text = str(item).strip()
        if text and text.lower() not in seen:
            options.append(text)
            seen.add(text.lower())
    return options


def _vote_prompt(question: str, options: list[str]) -> str:
    choices = "\n".join(f"- {option}" for option in options)
    return (
        f"{question}\n\nChoices:\n{choices}\n\n"
        "Reply with exactly one choice from the list and nothing else."
    )


def _parse_vote(reply: str, options: list[str]) -> str | None:
    text = (reply or "").strip()
    if not text:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for candidate in lines[:2]:
        normalized = candidate.strip("\"'`*_ .").lower()
        for option in options:
            if normalized == option.lower():
                return option
    lowered = text.lower()
    for option in sorted(options, key=len, reverse=True):
        pattern = r"(?<![a-z0-9])" + re.escape(option.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            return option
    return None


def _tally_votes(
    results: list[tuple[str, str]], options: list[str]
) -> tuple[dict[str, list[str]], list[str]]:
    tally: dict[str, list[str]] = {option: [] for option in options}
    invalid: list[str] = []
    for name, reply in results:
        if reply.startswith("Error:"):
            continue
        choice = _parse_vote(reply, options)
        if choice is None:
            invalid.append(name)
        else:
            tally[choice].append(name)
    return tally, invalid


def swarm_vote(args: dict, **_: Any) -> str:
    """Ask capability-matched peers to choose one option; tally votes and name the winner."""
    question = str(args.get("question") or args.get("message") or "").strip()
    if not question:
        return "Error: 'question' is required."
    options = _options_arg(args.get("options"))
    if len(options) < 2:
        return "Error: 'options' must list at least two choices."
    capability = str(args.get("capability") or "*").strip() or "*"
    quorum = _int_arg(args.get("quorum"), 0, 0, 100)
    limit = _int_arg(args.get("limit"), 0, 0, 100)
    context_id = str(args.get("context_id") or "").strip()
    targets, matched = _targets(capability, limit)
    if not targets:
        return _no_targets_error(capability, matched)
    results = _run_dispatch(targets, _vote_prompt(question, options), context_id, "all")
    tally, invalid = _tally_votes(results, options)
    votes_by_peer = {name: option for option, names in tally.items() for name in names}
    detail = []
    for name, reply in results:
        if name in votes_by_peer:
            shown = votes_by_peer[name]
        elif name in invalid:
            shown = "unrecognised reply"
        else:
            shown = reply
        detail.append(f"  - {name}: {shown}")
    valid = sum(len(names) for names in tally.values())
    lines = [f"Vote: {question}", f"Turnout: {valid} valid of {len(results)} peer(s)"]
    lines.extend(detail)
    if valid:
        ordered = sorted(tally, key=lambda option: (-len(tally[option]), option))
        lines.append(
            "Tally: "
            + ", ".join(
                f"{option}: {len(tally[option])}"
                + (f" ({', '.join(tally[option])})" if tally[option] else "")
                for option in ordered
            )
        )
    if quorum and valid < quorum:
        lines.append(f"No quorum: {valid} valid vote(s), quorum {quorum} not met.")
    elif not valid:
        lines.append("No valid votes.")
    else:
        top = max(len(names) for names in tally.values())
        leaders = [option for option, names in tally.items() if len(names) == top]
        if len(leaders) == 1:
            kind = "majority" if top * 2 > valid else "plurality"
            lines.append(f"Winner: {leaders[0]} ({top}/{valid} valid votes, {kind})")
        else:
            lines.append("No winner: tie between " + ", ".join(sorted(leaders)))
    return "\n".join(lines)


_CONSENSUS_RE = re.compile(
    r"(?<![a-z])(approve|approved|approval|reject|rejected|rejection)(?![a-z])", re.IGNORECASE
)


def _brief(text: Any, limit: int = 160) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def _parse_consensus(reply: str) -> tuple[str, str]:
    """'approve' | 'reject' | '' from a peer reply, plus its one-line reason."""
    text = (reply or "").strip()
    if not text:
        return "", ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    head = "\n".join(lines[:2])
    match = _CONSENSUS_RE.search(head) or _CONSENSUS_RE.search(text)
    if match is None:
        return "", ""
    word = match.group(1).lower()
    verdict = "approve" if word.startswith("approv") else "reject"
    rest = (text[: match.start()] + " " + text[match.end():]).strip(" \n\t:—-–.,")
    return verdict, _brief(rest)


def _consensus_prompt(action: str, evidence: str) -> str:
    lines = [
        "Swarm health-correction consensus check from a peer Eva node.",
        f"Proposed host action: {action}",
    ]
    if evidence:
        lines.append(f"Evidence reported: {evidence}")
    lines.append(
        "Should the node proceed? Reply with APPROVE or REJECT on the first line, then one short reason."
    )
    return "\n".join(lines)


def swarm_consensus(args: dict, **_: Any) -> str:
    """Body-consensus gate before a disruptive host action: peers APPROVE or REJECT.

    Any REJECT is a veto; otherwise the action is APPROVED only when the approval count reaches
    ``quorum`` (default: strict majority of valid votes). No reply, an unrecognised reply or a
    failed peer never counts as approval."""
    action = str(args.get("action") or "").strip()
    if not action:
        return "Error: 'action' is required."
    evidence = str(args.get("evidence") or args.get("symptom") or "").strip()
    capability = str(args.get("capability") or "*").strip() or "*"
    quorum = _int_arg(args.get("quorum"), 0, 0, 100)
    context_id = str(args.get("context_id") or "").strip()
    targets, matched = _targets(capability, 0)
    if not targets:
        return f"{_no_targets_error(capability, matched)} No peer corroboration — treat as NOT approved."
    results = _run_dispatch(targets, _consensus_prompt(action, evidence), context_id, "all")
    approvals: list[tuple[str, str]] = []
    rejections: list[tuple[str, str]] = []
    invalid: list[str] = []
    failures: list[str] = []
    for name, reply in results:
        if reply.startswith("Error:"):
            failures.append(f"{name}: {_brief(reply)}")
            continue
        verdict, reason = _parse_consensus(reply)
        if verdict == "approve":
            approvals.append((name, reason))
        elif verdict == "reject":
            rejections.append((name, reason))
        else:
            invalid.append(name)
    valid = len(approvals) + len(rejections)
    required = quorum if quorum else (valid // 2 + 1 if valid else 1)
    if rejections:
        decision = "REJECTED"
        detail = f"vetoed by {rejections[0][0]} ({len(approvals)} approve, {len(rejections)} reject)"
    elif valid and len(approvals) >= required:
        decision = "APPROVED"
        detail = f"{len(approvals)}/{required} approval(s) of {valid} valid vote(s)"
    else:
        decision = "NO CONSENSUS"
        detail = f"{len(approvals)} approve, {len(rejections)} reject, {required} required"
    lines = [
        f"Consensus on '{_brief(action)}': {decision} — {detail} ({len(results)} peer(s) asked)"
    ]
    for name, reason in approvals:
        lines.append(f"  - {name}: APPROVE" + (f" — {reason}" if reason else ""))
    for name, reason in rejections:
        lines.append(f"  - {name}: REJECT" + (f" — {reason}" if reason else ""))
    for name in invalid:
        lines.append(f"  - {name}: unrecognised reply (not counted as approval)")
    lines.extend(f"  - {line}" for line in failures)
    return "\n".join(lines)


# name -> (handler, description, properties, required)
SWARM_TOOLS: dict[str, tuple[Any, str, dict, list[str]]] = {
    "swarm_nodes": (
        swarm_nodes,
        "List the A2A swarm's peer nodes with liveness, latency, configured capabilities and "
        "skills advertised on their Agent Cards (probed and cached ~30s).",
        {},
        [],
    ),
    "swarm_discover": (
        swarm_discover,
        "Probe configured A2A peers' Agent Cards now (optionally extra URLs) to refresh swarm "
        "membership and list every peer's advertised skills.",
        {
            "urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional extra agent base URLs to probe alongside configured peers.",
            },
            "timeout": {
                "type": "integer",
                "description": "Per-peer probe timeout in seconds (default 5, max 60).",
            },
            "tailnet": {
                "type": "boolean",
                "description": (
                    "Also probe online peers on the local tailnet (tailscale status --json) "
                    "at this host's A2A port; they are probed but never cached or saved."
                ),
            },
            "port": {
                "type": "integer",
                "description": "Port for tailnet peer candidates (default: A2A_PORT, else 9900).",
            },
        },
        [],
    ),
    "swarm_dispatch": (
        swarm_dispatch,
        "Fan-out a task to swarm peers that advertise a capability (config a2a_agents.*.capabilities "
        "or their Agent Card skills), ranked online-first then by lowest latency. Modes: 'all', "
        "'first', 'best'; optional 'quorum' requires N successful replies and reports whether reached.",
        {
            "capability": _str("Capability to match (e.g. 'research', 'code') or '*' for all peers."),
            "message": _str("The task to send to the selected peers."),
            "mode": {
                "type": "string",
                "enum": ["all", "first", "best"],
                "description": "How to aggregate results. Default: 'all'.",
            },
            "quorum": {
                "type": "integer",
                "description": "Optional: require this many successful replies.",
            },
            "limit": {
                "type": "integer",
                "description": "Optional: call at most this many peers (best-ranked first).",
            },
            "context_id": _str("Optional: shared context id for all peers."),
        },
        ["capability", "message"],
    ),
    "swarm_vote": (
        swarm_vote,
        "Ask swarm peers to choose one of the given options and tally their votes (majority or "
        "plurality winner; ties and quorum shortfalls are reported). For consensus across nodes.",
        {
            "question": _str("The question to put to the peers."),
            "options": {
                "type": "array",
                "items": {"type": "string"},
                "description": "The choices; each peer replies with exactly one.",
            },
            "capability": _str("Optional: only ask peers advertising this capability (default '*')."),
            "quorum": {
                "type": "integer",
                "description": "Optional: minimum valid votes for a conclusive result.",
            },
            "limit": {
                "type": "integer",
                "description": "Optional: ask at most this many peers (best-ranked first).",
            },
            "context_id": _str("Optional: shared context id for all peers."),
        },
        ["question", "options"],
    ),
    "swarm_identity": (
        node_identity.swarm_identity,
        "Show this Eva node's swarm identity (node id + public key fingerprint; the Agent Card "
        "is signed with its private key). rotate=true replaces the key, which invalidates "
        "every peer's pin of this node; output ends with the public JWKS.",
        {
            "rotate": {
                "type": "boolean",
                "description": "Generate a new key pair (peers must re-pin this node).",
            },
        },
        [],
    ),
    "swarm_trust": (
        swarm_trust.swarm_trust,
        "Manage pinned peer node identities: list pins, pin a peer from its Agent Card "
        "(fetched from a URL or a configured peer name, after verifying its signature), or "
        "unpin a node. A pinned node id must sign its future cards with the pinned key, and a "
        "card served at the pinned peer's URL must present that identity, or it is refused.",
        {
            "action": {
                "type": "string",
                "enum": ["list", "pin", "unpin"],
                "description": "Trust store operation. Default: 'list'.",
            },
            "url": _str("For pin: agent base URL, or a configured a2a_agents peer name."),
            "node": _str("For unpin: the node id (swarm-...) to remove from the trust store."),
        },
        [],
    ),
    "swarm_health": (
        swarm_health.swarm_health,
        "Show this node's live swarm health (health tier, CPU load, memory, uptime, temperature, "
        "role) and the 'swarm' block its Agent Card advertises (A2A_ADVERTISE_HEALTH=false hides "
        "it). Peers' health shows in swarm_nodes; dispatch, vote and planning rank healthier "
        "peers first.",
        {},
        [],
    ),
    "swarm_consensus": (
        swarm_consensus,
        "Body-consensus gate before a disruptive host action (restarting a service, firewall or "
        "package changes, reboot): asks capability-matched peers to APPROVE or REJECT the action "
        "with a reason. Any REJECT vetoes; otherwise it is APPROVED only when approvals reach "
        "'quorum' (default: strict majority of valid votes). Silence or an unrecognised reply "
        "never counts as approval.",
        {
            "action": _str("The proposed host action to corroborate, e.g. 'restart npfd and reload npf.conf'."),
            "evidence": _str("Optional: the observed evidence/symptom the peers should judge."),
            "capability": _str("Optional: only ask peers advertising this capability (default '*')."),
            "quorum": {
                "type": "integer",
                "description": "Optional: approvals required (default: strict majority of valid votes).",
            },
            "context_id": _str("Optional: shared context id for all peers."),
        },
        ["action"],
    ),
}
