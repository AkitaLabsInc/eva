"""Exercise command providers with synthetic inputs. No provider calls leave this process."""
from io import BytesIO
import json
import subprocess
import sys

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
