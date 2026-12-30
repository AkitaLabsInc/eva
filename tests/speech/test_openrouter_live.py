"""OpenRouter Realtime live engine (openrouter_live.py) + its place in the engine family."""

from __future__ import annotations

import json

import pytest

from speech.voice import live_engines, openrouter_live
from speech.voice.live_engines import LiveSessionRequest, create_live_session, resolve_voice_live_status
from speech.voice.live_policy import LIVE_PERSONA, MissingLiveCredential


@pytest.fixture
def key(monkeypatch):
    """Stub the profile's OpenRouter key for these tests."""
    monkeypatch.setattr(openrouter_live, "_api_key", lambda _s: "test-openrouter-key")
    return "test-openrouter-key"


def test_status_reports_the_key_without_leaking_it(key):
    status = openrouter_live.openrouter_live_status({"openrouter_live": {"voice": "ara"}})
    assert status["available"] is True
    assert status["model"] == "x-ai/grok-voice"
    assert status["voice"] == "ara"
    assert key not in json.dumps(status)


def test_status_without_key_says_so(monkeypatch):
    monkeypatch.setattr(openrouter_live, "_api_key", lambda _s: "")
    status = openrouter_live.openrouter_live_status({})
    assert status["available"] is False
    assert "OpenRouter API key" in status["reason"]


def test_session_grant_shape_and_wire_settings(key):
    grant = openrouter_live.create_openrouter_session({"openrouter_live": {"voice": "eve"}})
    assert grant["token"] == key
    assert grant["url"] == "wss://openrouter.ai/api/alpha/realtime?model=x-ai/grok-voice"
    assert grant["model"] == "x-ai/grok-voice"
    session = grant["session_update"]["session"]
    assert grant["session_update"]["type"] == "session.update"
    # 24 kHz both ways: the renderer's mic and playback run at that rate.
    assert session["audio"]["input"]["format"] == {"type": "audio/pcm", "rate": 24_000}
    assert session["audio"]["output"]["format"] == {"type": "audio/pcm", "rate": 24_000}
    assert session["voice"] == "eve"
    assert session["turn_detection"]["type"] == "server_vad"
    assert [t["name"] for t in session["tools"]] == ["ask_hermes", "steer_hermes", "cancel_hermes"]
    assert LIVE_PERSONA in session["instructions"]


def test_session_needs_a_key(monkeypatch):
    monkeypatch.setattr(openrouter_live, "_api_key", lambda _s: "")
    with pytest.raises(MissingLiveCredential):
        openrouter_live.create_openrouter_session({})


def test_registered_as_an_opt_in_engine(key):
    assert "openrouter-live" in live_engines.LIVE_ENGINES
    assert "openrouter-live" in live_engines.VOICE_CHAT_MODES
    assert live_engines.normalize_voice_chat_mode("openrouter_voice") == "openrouter-live"
    assert live_engines.normalize_voice_chat_mode("OpenRouter") == "openrouter-live"
    # Never auto: the same key pays for chat, so auto must not start a metered call.
    assert "openrouter-live" not in live_engines.AUTO_ORDER


def test_auto_never_picks_openrouter_live(key):
    status = resolve_voice_live_status({"voice_chat_mode": "auto"})
    assert "openrouter-live" not in status["auto_candidates"]
    assert status["engines"]["openrouter-live"]["available"] is True


def test_explicit_mode_is_kept_and_has_a_session(key, monkeypatch):
    monkeypatch.setattr(live_engines, "voice_section", lambda: {"voice_chat_mode": "openrouter-live"})
    grant = create_live_session(LiveSessionRequest(engine="openrouter-live"))
    assert grant["engine"] == "openrouter-live"
    assert grant["session_update"]["session"]["tools"]
