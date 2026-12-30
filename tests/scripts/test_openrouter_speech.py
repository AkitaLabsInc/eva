"""Exercise command providers with synthetic inputs. No provider calls leave this process."""
from io import BytesIO
import json
import subprocess
import sys
import wave
from urllib.error import HTTPError

import pytest

from scripts import openrouter_grok_stt as stt, openrouter_grok_tts as tts
from speech.command_provider import command_env_passthrough


@pytest.mark.parametrize("bridge", [stt, tts])
def test_speech_bridge_requires_a_command_key(monkeypatch, tmp_path, bridge):
    source, output = tmp_path / "voice.wav", tmp_path / "output"
    source.write_bytes(b"sample")
    monkeypatch.setattr(sys, "argv", ["voice", str(source), str(output)])
    monkeypatch.delenv("OR_TTS_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-for-commands")
    monkeypatch.setattr(bridge.urllib.request, "urlopen", lambda *a, **k: pytest.fail("unexpected API call"))
    assert command_env_passthrough({"env_passthrough": ["OR_TTS_KEY"]}) == ["OR_TTS_KEY"]
    assert bridge.main() == 3
    assert not output.exists()


def test_stt_cleans_conversion_and_preserves_names_by_default(tmp_path, monkeypatch):
    source, output = tmp_path / "audio.other", tmp_path / "transcript"
    source.write_bytes(b"sample")
    converted = []

    def convert(command, **kwargs):
        target = stt.Path(command[-1])
        converted.append(target)
        target.write_bytes(b"sample")

    def reply(req, timeout):
        data = json.loads(req.data)
        assert data["input_audio"]["format"] == "wav"
        return BytesIO(b'{"text":"Cathy and Kathi"}')

    monkeypatch.setattr(subprocess, "run", convert)
    monkeypatch.setenv("OR_TTS_KEY", "example")
    monkeypatch.setattr(stt.urllib.request, "urlopen", reply)
    argv = ["stt", str(source), str(output)]
    monkeypatch.setattr(sys, "argv", argv)
    assert stt.main() == 0
    assert output.read_bytes() == b"Cathy and Kathi\n"
    assert not converted[0].parent.exists() and source.exists()
    monkeypatch.setattr(sys, "argv", [*argv, "--replace-name", "Cathy=Kathy"])
    assert stt.main() == 0
    assert output.read_bytes() == b"Kathy and Kathi\n"


def test_tts_accepts_bom_and_writes_audio(tmp_path, monkeypatch):
    source, output = tmp_path / "text", tmp_path / "voice.mp3"
    source.write_text("Hello", encoding="utf-8-sig")
    monkeypatch.setattr(sys, "argv", ["tts", str(source), str(output)])
    monkeypatch.setenv("OR_TTS_KEY", "example")

    def reply(req, timeout):
        assert json.loads(req.data)["input"] == "Hello"
        return BytesIO(b"ID3" + b"0" * 300)

    monkeypatch.setattr(tts.urllib.request, "urlopen", reply)
    assert tts.main() == 0
    assert output.read_bytes().startswith(b"ID3")


def test_tts_wav_format_wraps_raw_pcm_without_an_mp3_container(tmp_path, monkeypatch):
    source, output = tmp_path / "text", tmp_path / "voice.wav"
    source.write_text("Hello", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["tts", str(source), str(output), "--format", "wav"])
    monkeypatch.setenv("OR_TTS_KEY", "example")

    def reply(req, timeout):
        assert json.loads(req.data)["response_format"] == "pcm"
        return BytesIO(b"\x00\x01" * 2000)

    monkeypatch.setattr(tts.urllib.request, "urlopen", reply)
    assert tts.main() == 0
    with wave.open(str(output)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24000)
        assert wav.getnframes() == 2000


def test_tts_retries_a_gateway_failure_with_the_same_voice_and_text(tmp_path, monkeypatch):
    source, output = tmp_path / "sentence", tmp_path / "reply.mp3"
    source.write_text("One sentence.", encoding="utf-8")
    monkeypatch.setenv("OR_TTS_KEY", "example")
    monkeypatch.setattr(sys, "argv", ["tts", str(source), str(output), "--voice", "eve"])
    attempts = []
    audio = b"ID3" + b"0" * 300

    def reply(req, timeout):
        assert not output.exists()
        attempts.append((json.loads(req.data), timeout))
        if len(attempts) == 1:
            raise HTTPError(req.full_url, 502, "Bad Gateway", {}, BytesIO())
        return BytesIO(audio)

    monkeypatch.setattr(tts.urllib.request, "urlopen", reply)
    assert tts.main() == 0
    first, retry = attempts
    assert first[0] == retry[0]
    assert retry[0]["voice"] == "eve" and retry[0]["input"] == "One sentence."
    assert 0 < retry[1] < first[1]
    assert output.read_bytes() == audio


@pytest.mark.parametrize(("status", "headers", "expected"), [
    (502, {}, 2), (504, {}, 2), (503, {"Retry-After": "30"}, 1), (401, {}, 1), (402, {}, 1), (429, {}, 1),
])
def test_tts_stops_on_persistent_errors_and_respects_provider_limits(
    tmp_path, monkeypatch, capsys, status, headers, expected,
):
    source, output = tmp_path / "sentence", tmp_path / "reply.mp3"
    source.write_text("Test sentence", encoding="utf-8")
    output.write_bytes(b"previous audio")
    monkeypatch.setenv("OR_TTS_KEY", "example")
    monkeypatch.setattr(sys, "argv", ["tts", str(source), str(output)])
    attempts = []

    def unavailable(req, timeout):
        attempts.append(timeout)
        raise HTTPError(req.full_url, status, "internal provider detail", headers, BytesIO())

    monkeypatch.setattr(tts.urllib.request, "urlopen", unavailable)
    assert tts.main() == 1
    assert len(attempts) == expected
    assert output.read_bytes() == b"previous audio"
    assert capsys.readouterr().err.strip() == f"OpenRouter TTS failed: HTTP {status}"
