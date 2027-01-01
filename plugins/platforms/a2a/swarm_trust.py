"""Swarm trust store: pin peer node identities (node id + public JWK) and enforce them.

Pins live in ``a2a_swarm/trust.json`` under Eva's home. ``swarm_trust`` pins a peer by fetching
its Agent Card and verifying that the card's ``node`` block (id + public JWK) signs it; from then
on ``security.verify_peer_card`` requires any card claiming that node id to verify against the
pinned key, so a forged or swapped card for a pinned peer is refused everywhere (discover, call,
dispatch, probe). A pin also binds the URL it was taken from: a card fetched from a pinned URL
must present that node id (closing the ``node``-block-dropping bypass), and re-pinning a URL
replaces the pin it had (e.g. after the node rotated its key). Unpinning revokes trust.

Peers that are not pinned are unaffected: ``A2A_TRUSTED_SIGNERS`` / ``A2A_REQUIRE_CARD_SIGNATURE``
apply to them exactly as before.
"""

from __future__ import annotations

import http.client
import json
import time
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home, mkdir_under_hermes_home

from . import node_identity


def trust_path() -> Path:
    return get_hermes_home() / "a2a_swarm" / "trust.json"


def load_pins() -> dict[str, dict]:
    """``{node_id: pin}`` from the trust store; ``{}`` when absent or unreadable."""
    try:
        data = json.loads(trust_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    pins = data.get("pins") if isinstance(data, dict) else None
    if not isinstance(pins, dict):
        return {}
    return {str(key): value for key, value in pins.items() if isinstance(value, dict)}


def _save_pins(pins: dict[str, dict]) -> None:
    path = trust_path()
    mkdir_under_hermes_home(path.parent)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps({"version": 1, "pins": pins}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def _normalize_url(url: Any) -> str:
    return str(url or "").strip().rstrip("/")


def check_for_url(card: Any, url: Any) -> tuple[bool, str]:
    """A card fetched from a pinned peer's URL must present that pinned node identity."""
    target = _normalize_url(url)
    if not target:
        return True, ""
    matched = [
        pin
        for pin in load_pins().values()
        if _normalize_url(pin.get("url")) == target
    ]
    if not matched:
        return True, ""
    for pin in matched:
        node_id = str(pin.get("node_id") or "")
        if not isinstance(card, dict):
            return False, f"this URL is pinned to node '{node_id}' but the Agent Card could not be fetched"
        block = card.get("node")
        claimed = str(block.get("id") or "") if isinstance(block, dict) else ""
        if claimed != node_id:
            shown = f"node '{claimed}'" if claimed else "no node identity"
            return (
                False,
                f"this URL is pinned to node '{node_id}' but the card declares {shown}",
            )
        if not node_identity.verify_node_card(card, pin.get("jwk") or {}):
            return False, f"card claims pinned node '{node_id}' but its signature does not verify"
    return True, f"pinned node '{matched[0].get('node_id')}' signature verified"


def check_pinned(card: Any) -> tuple[bool, str]:
    """``(trusted, reason)`` for the pin the card's declared node id is bound to (if any)."""
    block = card.get("node") if isinstance(card, dict) else None
    node_id = str(block.get("id") or "") if isinstance(block, dict) else ""
    if not node_id:
        return True, ""
    pin = load_pins().get(node_id)
    if pin is None:
        return True, ""
    jwk = pin.get("jwk")
    if not isinstance(jwk, dict) or node_identity.node_id_for(jwk) != node_id:
        return False, f"the trust store's pin for '{node_id}' is corrupt; re-pin that node"
    if not node_identity.verify_node_card(card, jwk):
        return (
            False,
            f"card claims pinned node '{node_id}' but no signature verifies against the pinned key",
        )
    return True, f"pinned node '{node_id}' signature verified"


def pin_card(card: Any, *, url: str = "", name: str = "") -> tuple[dict | None, str]:
    """Validate the card's self-declared node identity + signature, then pin it."""
    block = card.get("node") if isinstance(card, dict) else None
    if not isinstance(block, dict):
        return None, "the Agent Card carries no node identity (has the peer run swarm_identity?)"
    node_id = str(block.get("id") or "")
    jwk = block.get("jwk")
    if not node_id or not isinstance(jwk, dict):
        return None, "the Agent Card's node block is incomplete (id or jwk missing)"
    if node_identity.node_id_for(jwk) != node_id:
        return None, f"the Agent Card's node id '{node_id}' does not match its public key"
    if not node_identity.verify_node_card(card, jwk):
        return None, f"the Agent Card claims node '{node_id}' but its signature does not verify"
    pins = load_pins()
    url_key = _normalize_url(url)
    if url_key:
        for existing_id, existing in list(pins.items()):
            if existing_id != node_id and _normalize_url(existing.get("url")) == url_key:
                pins.pop(existing_id)
    pin = {
        "node_id": node_id,
        "alg": str(block.get("alg") or ""),
        "jwk": node_identity.public_jwk(jwk),
        "name": name,
        "url": url,
        "pinned_at": time.time(),
    }
    pins[node_id] = pin
    _save_pins(pins)
    return pin, ""


def _list_report() -> str:
    pins = load_pins()
    if not pins:
        return "No pinned swarm nodes. Pin a peer with swarm_trust(action='pin', url='http://...')."
    lines = [f"Pinned swarm nodes ({len(pins)}):"]
    for pin in sorted(
        pins.values(), key=lambda item: str(item.get("name") or item.get("node_id"))
    ):
        node_id = str(pin.get("node_id") or "?")
        print_fp = node_identity.fingerprint(pin.get("jwk") or {})[:16]
        url = str(pin.get("url") or "")
        label = f"{pin.get('name')} " if pin.get("name") else ""
        lines.append(
            f"  - {label}{node_id} — fingerprint {print_fp}" + (f" — {url}" if url else "")
        )
    return "\n".join(lines)


def _pin_report(args: dict) -> str:
    target = str(args.get("url") or args.get("node") or args.get("agent") or "").strip()
    if not target:
        return "Error: 'url' (or a configured peer name) is required to pin."
    from . import swarm

    tools = swarm._tools()
    peers = dict(tools._configured_peers() or {})
    entry = peers.get(target)
    url = str(entry.get("url") or "") if entry else target
    if not url.startswith(("http://", "https://")):
        return f"Error: unknown peer '{target}' — pass a configured peer name or an http(s):// URL."
    headers = tools._auth_header((entry or {}).get("auth") or {})
    try:
        card = tools._fetch_card(url, headers, 10)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return f"Error: could not fetch the Agent Card from {url} — {swarm._error_text(exc)}."
    card_name = str(card.get("name") or "") if isinstance(card, dict) else ""
    name = card_name or (target if entry else "")
    pin, error = pin_card(card, url=url, name=name)
    if pin is None:
        return f"Error: {error}."
    return (
        f"Pinned {pin['node_id']}" + (f" ({name})" if name else "")
        + f" — fingerprint {node_identity.fingerprint(pin['jwk'])}.\n"
        "Its Agent Card must now carry that node id signed by this key; a card claiming it "
        "without a valid signature is refused."
    )


def _unpin_report(args: dict) -> str:
    node = str(args.get("node") or args.get("node_id") or "").strip()
    if not node:
        return "Error: 'node' (the node id) is required to unpin."
    pins = load_pins()
    if node not in pins:
        return f"Error: no pinned node '{node}' (see swarm_trust(action='list'))."
    pins.pop(node)
    _save_pins(pins)
    return f"Unpinned {node}. Cards claiming that node id are no longer bound to the old key."


def swarm_trust(args: dict | None = None, **_: Any) -> str:
    """List, pin or unpin peer node identities in the local swarm trust store."""
    args = args or {}
    action = str(args.get("action") or "list").strip().lower() or "list"
    if action == "list":
        return _list_report()
    if action == "pin":
        return _pin_report(args)
    if action in ("unpin", "remove", "revoke"):
        return _unpin_report(args)
    return "Error: action must be 'list', 'pin' or 'unpin'."
