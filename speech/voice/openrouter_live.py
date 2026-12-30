"""OpenRouter Realtime live engine: xAI's Grok Voice through OpenRouter's realtime alpha.

``voice.voice_chat_mode: openrouter-live`` hands the microphone and speaker to Grok Voice served
by OpenRouter (``wss://openrouter.ai/api/alpha/realtime?model=x-ai/grok-voice``) using the
profile's existing ``OPENROUTER_API_KEY`` — no xAI plan or separate credential. The model answers
what it can itself and hands real work to Eva through the shared ``ask_hermes`` / ``steer_hermes``
/ ``cancel_hermes`` tools (``speech.voice.live_policy``).

Division of labour:

* this module resolves the profile's OpenRouter key, builds the ``session.update`` the renderer
  sends right after the handshake (the same xAI-shaped session ``grok_live.build_session_update``
  builds, verified against ``x-ai/grok-voice`` through the alpha) and hands the renderer a grant
  that carries the key as an ``openai-insecure-api-key.<key>`` subprotocol credential;
* the renderer (``apps/desktop/src/lib/realtime-socket-vendors.ts``) holds the WebSocket and
  streams 24 kHz PCM16 both ways.

The alpha has no ephemeral client-secret mint, so the real profile key reaches the renderer (the
operator's own authenticated desktop link); that is why this engine is opt-in only and never in
``AUTO_ORDER``. The endpoint is intermittent (HTTP 502 / ``internal_error`` observed), so the
renderer falls back to the chained path when a grant or the socket fails.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from speech.voice.live_policy import MissingLiveCredential, openai_function_tools, realtime_instructions

logger = logging.getLogger(__name__)

DEFAULT_OPENROUTER_LIVE_MODEL = "x-ai/grok-voice"
DEFAULT_OPENROUTER_LIVE_VOICE = "eve"
INPUT_SAMPLE_RATE = 24_000
OUTPUT_SAMPLE_RATE = 24_000
# Audio has to end its own turn before the reply starts (realtime-socket-vendors.ts inputSampleRate).
END_OF_TURN_SILENCE_MS = 700
OPENROUTER_LIVE_VOICES = ("eve", "ara", "rex", "sal", "leo")
REALTIME_WS_BASE = "wss://openrouter.ai/api/alpha/realtime"

NO_CREDENTIAL_REASON = "no OpenRouter API key (set OPENROUTER_API_KEY or voice.openrouter_live.api_key)"


def _section(voice: dict[str, Any]) -> dict[str, Any]:
    section = voice.get("openrouter_live")
    return section if isinstance(section, dict) else {}


def _api_key(section: dict[str, Any]) -> str:
    from tools.tool_backend_helpers import resolve_provider_secret  # lazy: pulls the credential pool

    return resolve_provider_secret("OPENROUTER_API_KEY", "openrouter", str(section.get("api_key") or ""))


def _model(section: dict[str, Any]) -> str:
    return str(section.get("model") or DEFAULT_OPENROUTER_LIVE_MODEL)


def _voice(section: dict[str, Any]) -> str:
    return str(section.get("voice") or DEFAULT_OPENROUTER_LIVE_VOICE)


def openrouter_live_status(voice: dict[str, Any]) -> dict[str, Any]:
    """Non-secret readiness of the OpenRouter live engine for this profile. Never returns the key."""
    section = _section(voice)
    key = _api_key(section)
    return {
        "available": bool(key),
        "reason": None if key else NO_CREDENTIAL_REASON,
        "source": "OpenRouter API key" if key else None,
        "auth": "api_key",
        "credentials": {"api_key": bool(key)},
        "model": _model(section),
        "voice": _voice(section),
    }


def build_session_update(section: dict[str, Any], history: Optional[list[Any]] = None) -> dict[str, Any]:
    """The ``session.update`` the renderer sends after the handshake.

    xAI's Grok Voice wire shape at OpenRouter's 24 kHz both ways (the rate the renderer's mic and
    playback use), with the shared delegation tools and the same server VAD pause as Grok Voice.
    """
    return {
        "type": "session.update",
        "session": {
            "voice": _voice(section),
            "instructions": realtime_instructions(section, _grok_result_delivery(), history),
            "turn_detection": {"type": "server_vad", "silence_duration_ms": END_OF_TURN_SILENCE_MS},
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": INPUT_SAMPLE_RATE},
                    "transcription": {"model": "grok-transcribe"},
                },
                "output": {"format": {"type": "audio/pcm", "rate": OUTPUT_SAMPLE_RATE}},
            },
            "tools": openai_function_tools(),
        },
    }


def _grok_result_delivery() -> str:
    """Grok Voice speaks handed-back results as they arrive (shared with grok_live)."""
    from speech.voice.grok_live import _RESULT_DELIVERY

    return _RESULT_DELIVERY


def _realtime_ws_url(model: str) -> str:
    return f"{REALTIME_WS_BASE}?model={model}"


def create_openrouter_session(voice: dict[str, Any], history: Optional[list[Any]] = None) -> dict[str, Any]:
    """Return the grant ``{token, url, model, voice, session_update}`` for OpenRouter's alpha.

    Raises ``MissingLiveCredential`` without a key. No network call: the alpha has no mint endpoint.
    """
    section = _section(voice)
    key = _api_key(section)
    if not key:
        raise MissingLiveCredential(f"OpenRouter live voice needs an OpenRouter API key: {NO_CREDENTIAL_REASON}")
    model = _model(section)
    return {
        "token": key,
        "url": _realtime_ws_url(model),
        "model": model,
        "voice": _voice(section),
        "session_update": build_session_update(section, history),
    }
