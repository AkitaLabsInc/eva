#!/usr/bin/env python3
"""Bridge OpenRouter Grok Voice TTS into Eva as a command TTS provider.

Usage: openrouter_grok_tts.py <text-file> <output-file> [--voice VOICE] [--model MODEL]

Calls https://openrouter.ai/api/v1/audio/speech with the configured Grok Voice TTS
model (default x-ai/grok-voice-tts-1.0) and voice (default "eve"), writing the
audio to <output-file>. Voice and model come from the
tts.providers.grok_eve config block via {voice}/{model} placeholders, so they can
be changed without editing this script (voices: eve, ara, rex, sal, leo).

``--format wav`` asks the API for raw PCM (``response_format: pcm``, 24 kHz mono
int16) and wraps it in a WAV header here. A WAV needs no ffmpeg decode downstream,
which saves about a third of a second per spoken sentence on the speak stream.

Pass the command's OR_TTS_KEY through env_passthrough.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

DEFAULT_MODEL = "x-ai/grok-voice-tts-1.0"
DEFAULT_VOICE = "eve"
PCM_RATE = 24000  # OpenRouter Grok Voice returns 24 kHz mono int16 for response_format pcm
VOICES = ("eve", "ara", "rex", "sal", "leo")
ENDPOINT = "https://openrouter.ai/api/v1/audio/speech"


def _read_audio(request: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _synthesize(request: urllib.request.Request) -> bytes:
    # Once playback starts, the web client cannot replay the reply without repeating
    # earlier sentences. Retry just this request, before any of its audio is delivered.
    timeout = 110
    delay = 0.4
    deadline = time.monotonic() + timeout
    try:
        return _read_audio(request, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code not in (502, 503, 504) or (exc.headers and exc.headers.get("Retry-After")):
            raise
        remaining = deadline - time.monotonic() - delay
        if remaining <= 0:
            raise
        exc.close()
    time.sleep(delay)
    return _read_audio(request, min(10, remaining))


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenRouter Grok Voice TTS bridge")
    parser.add_argument("text_file")
    parser.add_argument("output_file")
    parser.add_argument("--voice", default=os.environ.get("GROK_TTS_VOICE") or DEFAULT_VOICE)
    parser.add_argument("--model", default=os.environ.get("GROK_TTS_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--format", choices=("mp3", "wav"), default="mp3")
    args = parser.parse_args()
    voice = (args.voice or DEFAULT_VOICE).strip().lower()
    model = (args.model or DEFAULT_MODEL).strip()
    if voice not in VOICES:
        print(f"unknown voice {voice!r}; expected one of {', '.join(VOICES)}", file=sys.stderr)
        return 2
    try:
        text = Path(args.text_file).read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as exc:
        print(f"cannot read text file: {type(exc).__name__}", file=sys.stderr)
        return 2
    if not text:
        print("empty text", file=sys.stderr)
        return 2
    key = os.environ.get("OR_TTS_KEY", "").strip()
    if not key:
        print("Configure OR_TTS_KEY and add it to the command provider’s env_passthrough.", file=sys.stderr)
        return 3
    payload = {"model": model, "input": text, "voice": voice,
               "response_format": "pcm" if args.format == "wav" else "mp3"}
    if args.speed is not None and 0.7 <= args.speed <= 1.5:
        payload["speed"] = args.speed
    request = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    try:
        audio = _synthesize(request)
    except urllib.error.HTTPError as exc:
        exc.close()
        print(f"OpenRouter TTS failed: HTTP {exc.code}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"OpenRouter TTS transport failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    if args.format == "wav":
        if len(audio) < 3200 or len(audio) % 2:
            print(f"OpenRouter TTS returned {len(audio)} bytes of PCM; refusing to write", file=sys.stderr)
            return 1
        out = Path(args.output_file)
        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(PCM_RATE)
            wf.writeframes(audio)
        return 0
    if len(audio) < 200 or not (audio.startswith(b"ID3") or (audio[0] == 0xff and audio[1] & 0xe0 == 0xe0)):
        print(f"OpenRouter TTS returned {len(audio)} bytes; refusing to write", file=sys.stderr)
        return 1
    out = Path(args.output_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
