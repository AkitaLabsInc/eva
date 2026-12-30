"""GPT-Live voice chat mode: the full-duplex voice frontend that delegates to Eva.

``voice.voice_chat_mode: gpt-live`` replaces the chained STT → turn → TTS loop with ONE
full-duplex voice model (OpenAI GPT-Live) that owns the microphone and the speaker and
delegates every real request to Eva as its *client-delegation* backend. Eva stays the
agent: whatever model/provider the session has selected answers, with the full toolset.

Division of labour (the Live API has no tools of its own in client mode):

* the desktop renderer holds the WebRTC media session (mic in, speech out) and the data channel;
* this module resolves WHICH credentials/voice/persona to use and performs the one server-side
  step the API requires — exchanging the browser's SDP offer for an answer with the project key
  (``POST /v1/live/sessions``), or on a ChatGPT subscription with the ``openai-codex`` sign-in
  (``POST chatgpt.com/backend-api/codex/realtime/calls``), so the credential never reaches the client.
  By default Eva tries the ChatGPT sign-in before the API key.
* the renderer turns each ``session.delegation.created`` into a normal ``prompt.submit`` on the
  active session (surface ``voice-live``) and streams the reply back as
  ``session.commentary.append`` — Eva' answer is what the voice speaks.

One row of the engine table in ``speech.voice.live_engines``; the persona and delegation policy
every engine shares are in ``speech.voice.live_policy``.

Vendor contract: https://developers.openai.com/api/docs/guides/live (+ live-delegation,
voice-webrtc). The
subscription call shape is OpenAI Codex's (``codex-rs/codex-api/src/endpoint/realtime_call.rs``),
first mapped for Eva by dr3007 in #166296 (the API's ``/v1/live/sessions`` refuses the sign-in:
403 "Session access denied").
"""

from __future__ import annotations

import http.client
import json
import logging
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

import httpx
from typing import Any, Optional

from agent.codex_headers import codex_cloudflare_headers
from agent.voice_turn_route import voice_instructions
from hermes_cli import auth_codex
from hermes_cli.auth_constants import AuthError
from hermes_cli.urllib_security import open_credentialed_url
from speech.voice import live_auth
from speech.voice.live_auth import LiveCredential
from speech.voice.live_policy import (
    LIVE_PERSONA,
    MissingLiveCredential,
    voice_live_turn_note,  # re-exported: the tools.voice_live compat move resolves it here
    voice_section,
)
from tools import tool_backend_helpers

logger = logging.getLogger(__name__)

DEFAULT_LIVE_MODEL = "gpt-live-1.1"
# Suggestions for the model field (free text stays allowed): newest first, gpt-live-1 is deprecated.
GPT_LIVE_MODELS = ("gpt-live-1.2", "gpt-live-1.1", "gpt-live-1")
DEFAULT_LIVE_VOICE = "cedar"
DEFAULT_LIVE_BASE_URL = "https://api.openai.com/v1"
# Voices the vendor lists for GPT-Live (live-conversations guide) plus the realtime defaults it
# accepts; free text stays allowed for custom voices.
GPT_LIVE_VOICES = (
    "marin", "cedar", "quartz", "ripple", "vesper", "willow", "stone", "gleam", "meridian",
    "bossa", "tempo", "beacon", "delta", "cinder",
)

def _live_section(voice: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    section = (voice if voice is not None else voice_section()).get("gpt_live")
    return section if isinstance(section, dict) else {}


# The ChatGPT sign-in's live model and voices (Codex's voice catalog; the API voices above are refused).
# The model is the one openai/codex sends (codex-rs/core/src/realtime_conversation.rs
# DEFAULT_FRAMELESS_REALTIME_MODEL); Codex sends the same id on every plan.
CHATGPT_LIVE_MODEL = "gpt-live-1.1-codex"
CHATGPT_LIVE_VOICES = ("sol", "arbor", "breeze", "cove", "ember", "juniper", "maple", "spruce", "vale")
_CHATGPT_CALL_QUERY = "intent=quicksilver&architecture=avas"
# The data-channel dialect this call speaks: openai/codex's frameless bidi protocol
# (``input_transcript.added``, ``delegation.created``, ``session.context.append``…), not the Live
# API's ``session.*`` events, which it rejects. Desktop translates at the wire (voice-live-wire.ts).
CHATGPT_WIRE_PROTOCOL = "frameless_bidi"
_SDP_ANSWER_LIMIT = 256 * 1024
# The most one session request may take; the start's shared budget (live_auth.STARTUP_BUDGET_S)
# cuts it shorter once earlier attempts used their share.
SESSION_REQUEST_TIMEOUT_S = 30.0

SOURCE_CONFIG = "voice.gpt_live.api_key"
SOURCE_API_KEY = "OpenAI API key"
SOURCE_CHATGPT = "ChatGPT subscription"
NO_CREDENTIAL_REASON = ("Sign in with ChatGPT (eva auth add openai-codex) or add an OpenAI API key "
                        "(OPENAI_API_KEY or voice.gpt_live.api_key).")
ACCESS = live_auth.EngineAccess(engine="GPT-Live", account="ChatGPT", vendor="OpenAI",
                                config_key="voice.gpt_live.auth", sign_in="eva auth add openai-codex")


def _chatgpt_sign_in(read_only: bool) -> Optional[LiveCredential]:
    """The profile's ``openai-codex`` sign-in (bearer + Codex base URL), or None."""
    try:
        creds = auth_codex.resolve_codex_runtime_credentials(read_only=read_only)
    except (AuthError, httpx.HTTPError, OSError) as exc:
        # A refresh the login server cannot answer must not block a working API key (auto).
        # The Desktop polls the live-status endpoint every few seconds and a profile with no
        # ChatGPT sign-in is an expected state there — the status payload already reports it —
        # so a read-only probe logs a sign-in it cannot use (AuthError) at DEBUG; a broken auth
        # store (OSError) or a network failure (httpx) still warns, as does a real session attempt.
        log = logger.debug if read_only and isinstance(exc, AuthError) else logger.warning
        log("GPT-Live: the ChatGPT sign-in is unavailable (%s)", type(exc).__name__)
        return None
    token = str(creds.get("api_key") or "").strip()
    base = str(creds.get("base_url") or "").strip().rstrip("/")
    return LiveCredential(token, base, live_auth.KIND_SUBSCRIPTION, SOURCE_CHATGPT) if token and base else None


def _api_key(live: dict[str, Any]) -> Optional[LiveCredential]:
    """``voice.gpt_live.api_key``, else the OpenAI audio chain the STT/TTS providers use
    (``VOICE_TOOLS_OPENAI_KEY`` → ``OPENAI_API_KEY`` → pool)."""
    base_url = str(live.get("base_url") or DEFAULT_LIVE_BASE_URL).strip().rstrip("/")
    explicit = str(live.get("api_key") or "").strip()
    if explicit:
        return LiveCredential(explicit, base_url, live_auth.KIND_API_KEY, SOURCE_CONFIG, SOURCE_CONFIG)
    key, env_var = tool_backend_helpers.resolve_openai_audio_api_key_source()
    return LiveCredential(key, base_url, live_auth.KIND_API_KEY, SOURCE_API_KEY, env_var) if key else None


@dataclass(frozen=True)
class _Credentials:
    preference: str
    candidates: list[LiveCredential]
    sign_in: Optional[LiveCredential]
    key: Optional[LiveCredential]


def _resolve_credentials(live: dict[str, Any], *, read_only: bool = False) -> _Credentials:
    """Every credential under ``voice.gpt_live.auth`` (``speech.voice.live_auth``), and the ones to
    try in order. ``read_only`` (status) never refreshes or adopts a sign-in."""
    preference = live_auth.auth_preference(live, live_auth.AUTH_MODES_WITH_NOUS)
    uses = live_auth.kinds(preference)
    sign_in = _chatgpt_sign_in(read_only) if read_only or live_auth.KIND_SUBSCRIPTION in uses else None
    key = _api_key(live)
    return _Credentials(preference, live_auth.ordered(preference, sign_in, key), sign_in, key)


def live_model(live: dict[str, Any], kind: Optional[str]) -> str:
    """The model a call on a credential of *kind* sends (``live_auth.KIND_*``; None = the key's)."""
    if kind == live_auth.KIND_SUBSCRIPTION:
        return CHATGPT_LIVE_MODEL
    return str(live.get("model") or "").strip() or DEFAULT_LIVE_MODEL


def _chatgpt_voice(live: dict[str, Any]) -> str:
    """The configured voice when the ChatGPT catalog has it, else ``""`` (the vendor default)."""
    voice = str(live.get("voice") or "").strip().lower()
    return voice if voice in CHATGPT_LIVE_VOICES else ""


def live_instructions(live: Optional[dict[str, Any]] = None, voice: Optional[dict[str, Any]] = None) -> str:
    """The live persona plus the user's ``voice.instructions`` (every voice conversation) and
    ``voice.gpt_live.instructions`` (this mode only)."""
    voice = voice if voice is not None else voice_section()
    live = live if live is not None else _live_section(voice)
    extras = [voice_instructions(voice), str(live.get("instructions") or "").strip()]
    return "\n\n".join([LIVE_PERSONA, *(extra for extra in extras if extra)])


def gpt_live_status(voice: dict[str, Any]) -> dict[str, Any]:
    """Non-secret readiness of the GPT-Live engine for this profile. Never returns a credential."""
    live = _live_section(voice)
    creds = _resolve_credentials(live, read_only=True)
    first = creds.candidates[0].kind if creds.candidates else None
    subscription = first == live_auth.KIND_SUBSCRIPTION
    return {
        **live_auth.access_status(ACCESS, creds.preference, creds.sign_in, creds.key, NO_CREDENTIAL_REASON),
        "model": live_model(live, first),
        "voice": _chatgpt_voice(live) if subscription else _api_voice(live),
    }


def _api_voice(live: dict[str, Any]) -> str:
    """The configured API voice, trimmed: what status reports and the session request sends."""
    return str(live.get("voice") or "").strip() or DEFAULT_LIVE_VOICE


def _voice_param(live: dict[str, Any]) -> Any:
    """Session ``audio.output.voice``: a named voice as a string, a custom voice as ``{"id": ...}``.

    OpenAI refuses a custom voice id (``voice_...``) sent as a bare string with 403
    "Voice session access denied"; custom voices must be referenced by object.
    """
    voice = _api_voice(live)
    return {"id": voice} if voice.startswith("voice_") else voice


def build_session_config(history: Optional[list] = None, kind: Optional[str] = None) -> dict[str, Any]:
    """The ``session`` object for ``POST /v1/live/sessions`` on a credential of *kind* (client
    delegation, WebRTC — the transport negotiates the audio format, so none is set)."""
    voice = voice_section()
    live = _live_section(voice)
    config: dict[str, Any] = {
        "model": live_model(live, kind),
        "instructions": live_instructions(live, voice),
        "audio": {"output": {"voice": _voice_param(live)}},
        "delegation": {"type": "client"},
    }
    if history:
        config["input"] = history
    return config


def _chatgpt_call(cred: LiveCredential, sdp_offer: str, history: Optional[list], timeout_s: float) -> dict[str, Any]:
    """The subscription call: a JSON offer in, the SDP answer as the body, the call id in
    ``Location`` (``/v1/live/rtc_…``). Returned in the API's ``/live/sessions`` shape."""
    session = build_session_config(history, cred.kind)
    voice = _chatgpt_voice(_live_section())
    if voice:
        session["audio"]["output"]["voice"] = voice
    else:
        session.pop("audio")
    if "input" in session:
        session["initial_items"] = session.pop("input")
    call_id = str(uuid.uuid4())
    req = urllib.request.Request(
        f"{cred.base_url}/realtime/calls?{_CHATGPT_CALL_QUERY}", method="POST",
        data=json.dumps({"sdp": sdp_offer, "session": session}).encode("utf-8"),
        headers={**codex_cloudflare_headers(cred.bearer, base_url=cred.base_url),
                 "Authorization": f"Bearer {cred.bearer}", "Content-Type": "application/json",
                 "OpenAI-Alpha": "quicksilver=v2", "session-id": call_id, "thread-id": call_id,
                 "x-session-id": call_id})
    with open_credentialed_url(req, timeout=timeout_s) as resp:
        answer = resp.read(_SDP_ANSWER_LIMIT + 1).decode("utf-8", "replace")
        location = str(resp.headers.get("Location") or "")
    if not answer.startswith("v=0") or len(answer) > _SDP_ANSWER_LIMIT:
        raise RuntimeError("GPT-Live session creation failed: the ChatGPT call returned no SDP answer")
    return {"session": {"id": location.rstrip("/").rsplit("/", 1)[-1] or call_id},
            "transport": {"type": "webrtc", "sdp": answer}, "protocol": CHATGPT_WIRE_PROTOCOL}


def _api_session(cred: LiveCredential, sdp_offer: str, history: Optional[list], timeout_s: float) -> dict[str, Any]:
    body = json.dumps({
        "session": build_session_config(history, cred.kind),
        "transport": {"type": "webrtc", "sdp": sdp_offer},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{cred.base_url}/live/sessions", data=body, method="POST",
        headers={"Authorization": f"Bearer {cred.bearer}", "Content-Type": "application/json"})
    with open_credentialed_url(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _vendor_detail(raw: str) -> str:
    """The sentence a person can act on: ChatGPT's voice-limit notice (e.g. "Voice is unavailable
    until usage resets in 6 hours.") when the subscription call carries one, else the raw body."""
    try:
        notice = (json.loads(raw).get("voice_limit_message") or {}).get("description_markdown")
    except (ValueError, AttributeError):
        notice = None
    return notice.strip() if isinstance(notice, str) and notice.strip() else raw[:600]


def _open(cred: LiveCredential, sdp_offer: str, history: Optional[list], timeout_s: float) -> dict[str, Any]:
    try:
        if cred.kind == live_auth.KIND_SUBSCRIPTION:
            return _chatgpt_call(cred, sdp_offer, history, timeout_s)
        return _api_session(cred, sdp_offer, history, timeout_s)
    except urllib.error.HTTPError as exc:
        raise live_auth.VendorRefusal(exc.code, _vendor_detail(exc.read(8192).decode("utf-8", "replace"))) from exc
    except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:  # no HTTP answer: DNS, TLS, timeout
        raise live_auth.VendorUnreachable(str(getattr(exc, "reason", None) or exc)) from exc


def create_webrtc_session(sdp_offer: str, history: Optional[list] = None) -> dict[str, Any]:
    """Exchange the renderer's SDP offer for the Live session answer.

    Returns the vendor response ``{"session": {"id": ...}, "transport": {"type": "webrtc",
    "sdp": ...}}`` (the ChatGPT call is reshaped to match), plus ``auth_fallback`` when the
    credential the call tried first refused it and the call moved on.
    Raises ``MissingLiveCredential`` for a missing credential and ``RuntimeError`` (with the
    vendor status/detail and the way out) for a rejected request.
    """
    creds = _resolve_credentials(_live_section())
    candidates = creds.candidates
    if not candidates:
        status = live_auth.access_status(ACCESS, creds.preference, creds.sign_in, creds.key, NO_CREDENTIAL_REASON)
        raise MissingLiveCredential(f"GPT-Live needs a credential: {status['reason']}")
    result, fallback = live_auth.open_with_fallback(
        ACCESS, creds.preference, candidates,
        lambda cred, timeout_s: _open(cred, sdp_offer, history, timeout_s),
        api_key_exists=creds.key is not None, attempt_cap_s=SESSION_REQUEST_TIMEOUT_S)
    return {**result, **({"auth_fallback": fallback} if fallback else {})}
