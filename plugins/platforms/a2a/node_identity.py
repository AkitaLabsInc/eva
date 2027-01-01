"""Eva swarm node identity: a per-profile ES256 key that signs this node's Agent Card.

The key lives in ``a2a_swarm/identity.json`` under Eva's home (mode 0600). ``swarm_identity``
mints it; the A2A adapter signs the Agent Card whenever an identity exists (a ``node`` block plus
JWS ``signatures`` over the JCS-canonical card, A2A v1.0 §8.4). Peers pin the node id and public
JWK with ``swarm_trust``; a card that claims a pinned node id without a valid signature is refused
by ``security.verify_peer_card``.

Signing needs PyJWT[crypto] (a core Eva dependency); without it signing is skipped with a warning.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import stat
import time
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home, mkdir_under_hermes_home

from . import card_signature

logger = logging.getLogger(__name__)

_ALG = "ES256"
_PRIVATE_JWK_MEMBERS = ("d", "p", "q", "dp", "dq", "qi", "k")


def identity_path() -> Path:
    return get_hermes_home() / "a2a_swarm" / "identity.json"


def public_jwk(jwk: dict) -> dict:
    """The public half of a JWK (private members removed)."""
    return {key: value for key, value in jwk.items() if key not in _PRIVATE_JWK_MEMBERS}


def fingerprint(jwk: dict) -> str:
    """SHA-256 hex of the canonical public JWK."""
    canonical = json.dumps(public_jwk(jwk), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def node_id_for(jwk: dict) -> str:
    """The node id derived from a (private or public) JWK: ``swarm-<fingerprint[:16]>``."""
    return "swarm-" + fingerprint(jwk)[:16]


def _write_identity(doc: dict) -> None:
    path = identity_path()
    mkdir_under_hermes_home(path.parent)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, path)
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        logger.debug("A2A: could not tighten the identity file permissions", exc_info=True)


def load_identity() -> dict | None:
    """The stored identity document, or ``None`` when absent or unreadable."""
    try:
        data = json.loads(identity_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("jwk"), dict):
        return None
    return data


def ensure_identity(*, rotate: bool = False) -> dict:
    """Load the node identity, minting an ES256 key when absent (or when *rotate* is set)."""
    current = None if rotate else load_identity()
    if current is not None:
        return current
    from cryptography.hazmat.primitives.asymmetric import ec
    from jwt import algorithms

    private_key = ec.generate_private_key(ec.SECP256R1())
    raw = algorithms.get_default_algorithms()[_ALG].to_jwk(private_key)
    jwk = json.loads(raw) if isinstance(raw, str) else dict(raw)
    current = {
        "version": 1,
        "alg": _ALG,
        "node_id": node_id_for(jwk),
        "jwk": jwk,
        "created_at": time.time(),
    }
    _write_identity(current)
    return current


def public_identity() -> dict | None:
    """The ``node`` block peers see — ``{"id", "alg", "jwk"}`` with the public JWK only."""
    current = load_identity()
    if current is None:
        return None
    jwk = current.get("jwk")
    if not isinstance(jwk, dict):
        return None
    return {
        "id": str(current.get("node_id") or node_id_for(jwk)),
        "alg": str(current.get("alg") or _ALG),
        "jwk": public_jwk(jwk),
    }


def public_jwks() -> dict:
    """A JWKS document (``{"keys": [...]}``) suitable for a peer's ``A2A_TRUSTED_SIGNERS``."""
    block = public_identity()
    if block is None:
        return {"keys": []}
    return {"keys": [{**block["jwk"], "kid": block["id"], "alg": block["alg"], "use": "sig"}]}


def sign_card(card: dict) -> dict:
    """Attach ``node`` + JWS ``signatures`` when this node has an identity (never raises)."""
    current = load_identity()
    if current is None:
        return card
    jwk = current.get("jwk")
    if not isinstance(jwk, dict):
        return card
    alg = str(current.get("alg") or _ALG)
    block = {
        "id": str(current.get("node_id") or node_id_for(jwk)),
        "alg": alg,
        "jwk": public_jwk(jwk),
    }
    signed = {**card, "node": block}
    try:
        from jwt import algorithms

        algo = algorithms.get_default_algorithms()[alg]
        private_key = algo.from_jwk(json.dumps(jwk))
        protected = card_signature._b64url_encode(
            json.dumps({"alg": alg, "kid": block["id"]}, separators=(",", ":")).encode("utf-8")
        )
        payload = card_signature._b64url_encode(card_signature.canonicalize(signed))
        signature = algo.sign((protected + "." + payload).encode("ascii"), private_key)
    except Exception:
        logger.warning("A2A: could not sign the Agent Card with the node identity", exc_info=True)
        return card
    return {
        **signed,
        "signatures": [
            {"protected": protected, "signature": card_signature._b64url_encode(signature)}
        ],
    }


def verify_node_card(card: Any, jwk: Any) -> bool:
    """True when *card* carries a signature that verifies against *jwk* (a pinned key)."""
    if not isinstance(card, dict) or not isinstance(jwk, dict):
        return False
    try:
        trusted, _reason = card_signature.verify_card_signatures(card, {"pinned": jwk}, require=True)
    except ImportError:
        logger.warning("A2A: cannot verify a pinned node card without PyJWT[crypto]")
        return False
    return trusted


def swarm_identity(args: dict | None = None, **_: Any) -> str:
    """Show (minting when missing) this node's swarm identity and the JWKS peers can pin."""
    args = args or {}
    raw_rotate = args.get("rotate")
    rotate = raw_rotate is True or str(raw_rotate or "").strip().lower() in {"1", "true", "yes", "on"}
    try:
        current = ensure_identity(rotate=rotate)
    except ImportError as exc:
        return f"Error: node identity needs PyJWT[crypto] — {exc}."
    keys = public_jwks()["keys"]
    if not keys:
        return "Error: the node identity could not be read; remove a2a_swarm/identity.json and retry."
    block = keys[0]
    node_id = str(current.get("node_id") or block["kid"])
    lines = [
        f"Swarm node identity: {node_id} ({block['alg']}) — fingerprint {fingerprint(current['jwk'])}"
    ]
    if rotate:
        lines.append(
            "Rotated: peers that pinned the old key will refuse this node until they re-pin it."
        )
    lines.append("This node's Agent Card is signed with this key.")
    lines.append(
        "Peer JWKS (A2A_TRUSTED_SIGNERS, or let a peer run swarm_trust(action='pin', url=<this node>)):"
    )
    lines.append(json.dumps({"keys": [block]}, ensure_ascii=False))
    return "\n".join(lines)
