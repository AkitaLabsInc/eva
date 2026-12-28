"""Generic managed-tool gateway helpers for Nous-hosted vendor passthroughs."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Callable, Optional

from hermes_cli.auth_constants import jwt_expiring
from hermes_constants import get_hermes_home
from tools.tool_backend_helpers import managed_nous_tools_enabled

logger = logging.getLogger(__name__)

_DEFAULT_TOOL_GATEWAY_DOMAIN = "nousresearch.com"
_DEFAULT_TOOL_GATEWAY_SCHEME = "https"
_NOUS_ACCESS_TOKEN_REFRESH_SKEW_SECONDS = 120
# sha256 of every bearer a managed gateway answered 401 in this process; never the token itself.
_REFUSED_BEARERS: set[str] = set()


@dataclass(frozen=True)
class ManagedToolGatewayConfig:
    vendor: str
    gateway_origin: str
    nous_user_token: str
    managed_mode: bool


def _clean(value: object) -> Optional[str]:
    """*value* stripped when it is a non-blank string, else None."""
    return value.strip() if isinstance(value, str) and value.strip() else None


def auth_json_path():
    """Return the Hermes auth store path, respecting HERMES_HOME overrides."""
    return get_hermes_home() / "auth.json"


def _read_nous_provider_state() -> Optional[dict]:
    return None


def _read_user_token_override() -> Optional[str]:
    return None


def peek_nous_access_token() -> Optional[str]:
    return None


def reject_nous_access_token(token: Optional[str]) -> None:
    """A managed gateway answered *token* 401: no reader hands it out again in this process."""
    if token := _clean(token):
        _REFUSED_BEARERS.add(hashlib.sha256(token.encode()).hexdigest())


def _live(token: Optional[str], skew_seconds: int = 0) -> Optional[str]:
    """*token* unless it is known dead: a JWT whose own ``exp`` falls within *skew_seconds*, or a
    bearer a gateway refused. An opaque token (a custom endpoint's override) has no exp to read."""
    if not token or hashlib.sha256(token.encode()).hexdigest() in _REFUSED_BEARERS or jwt_expiring(token, skew_seconds):
        return None
    return token


def read_nous_access_token() -> Optional[str]:
    return None


def _replace_dead_guest_token(dead_state: dict, code: str = "anon_credential_dead") -> Optional[str]:
    return None


def get_tool_gateway_scheme() -> str:
    """Return configured shared gateway URL scheme."""
    scheme = os.getenv("TOOL_GATEWAY_SCHEME", "").strip().lower() or _DEFAULT_TOOL_GATEWAY_SCHEME
    if scheme not in {"http", "https"}:
        raise ValueError("TOOL_GATEWAY_SCHEME must be 'http' or 'https'")
    return scheme


def build_vendor_gateway_url(vendor: str) -> str:
    """Return the gateway origin for a specific vendor."""
    if explicit_vendor_url := os.getenv(f"{vendor.upper().replace('-', '_')}_GATEWAY_URL", "").strip().rstrip("/"):
        return explicit_vendor_url
    shared_domain = os.getenv("TOOL_GATEWAY_DOMAIN", "").strip().strip("/") or _DEFAULT_TOOL_GATEWAY_DOMAIN
    return f"{get_tool_gateway_scheme()}://{vendor}-gateway.{shared_domain}"


def build_vendor_passthrough_url(vendor: str) -> str:
    """The vendor's route on the tool gateway host itself (``tool-gateway.<domain>/api/passthrough/<vendor>``),
    for vendors the portal serves as a path rather than a ``<vendor>-gateway`` host. The same
    ``<VENDOR>_GATEWAY_URL`` override wins."""
    if explicit_vendor_url := os.getenv(f"{vendor.upper().replace('-', '_')}_GATEWAY_URL", "").strip().rstrip("/"):
        return explicit_vendor_url
    return f"{build_vendor_gateway_url('tool')}/api/passthrough/{vendor}"


def _vendor_gateway(vendor: str, gateway_builder, token_reader) -> Optional[ManagedToolGatewayConfig]:
    return None


def resolve_managed_tool_gateway(
    vendor: str, gateway_builder: Optional[Callable[[str], str]] = None,
    token_reader: Optional[Callable[[], Optional[str]]] = None) -> Optional[ManagedToolGatewayConfig]:
    return None


def resolve_free_search_gateway(token_reader: Optional[Callable[[], Optional[str]]] = None) -> Optional[ManagedToolGatewayConfig]:
    return None


def is_managed_tool_gateway_ready(
    vendor: str, gateway_builder: Optional[Callable[[str], str]] = None,
    token_reader: Optional[Callable[[], Optional[str]]] = None) -> bool:
    return False


@dataclass(frozen=True)
class NousRouteReadiness:
    """Whether this profile's Nous login can use one managed route, read passively (never refreshes
    the login, never fetches): the one check every managed voice route shares (speech-to-text,
    GPT-Live), so the same login reads the same for each wherever the routes' coverage is the same
    (an expired login is judged against the route's own coverage too). A call resolves the login
    for real."""
    vendor: str
    # The account as this machine knows it (``local_nous_portal_account_info``); None = unknown.
    account: Optional[Any]
    # The route's URL with the peeked token; None without a token (or a URL).
    gateway: Optional[ManagedToolGatewayConfig]
    # An expired login the next real request refreshes: startable, not verified yet.
    refresh: bool

    @property
    def entitled(self) -> bool:
        return self.refresh or bool(self.account and self.account.logged_in
                                    and self.account.tool_gateway_entitled_for(self.vendor))

    @property
    def ready(self) -> bool:
        return self.gateway is not None and self.entitled


def nous_route_readiness(vendor: str, gateway_builder: Optional[Callable[[str], str]] = None) -> NousRouteReadiness:
    return NousRouteReadiness(vendor, None, None, False)
