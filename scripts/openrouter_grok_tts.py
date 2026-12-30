#!/usr/bin/env python3
"""Bridge OpenRouter Grok Voice TTS into Eva as a command TTS provider.

Usage: openrouter_grok_tts.py <text-file> <output-file> [--voice VOICE] [--model MODEL]

Calls https://openrouter.ai/api/v1/audio/speech with the configured Grok Voice TTS
model (default x-ai/grok-voice-tts-1.0) and voice (default "eve"), writing the
returned MP3 bytes to <output-file>. Voice and model come from the
tts.providers.grok_eve config block via {voice}/{model} placeholders, so they can
be changed without editing this script (voices: eve, ara, rex, sal, leo).

The API key is read from the environment (OR_TTS_KEY, then OPENROUTER_API_KEY) and,
if neither is exported to this child, from the profile .env file directly. The key is
never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "x-ai/grok-voice-tts-1.0"
DEFAULT_VOICE = "eve"
VOICES = ("eve", "ara", "rex", "sal", "leo")
ENDPOINT = "https://openrouter.ai/api/v1/audio/speech"
ENV_FILE = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes")) / ".env"


def _from_env_file(name: str) -> str | None:
    try:
        for line in ENV_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
            match = re.match(rf"\s*{re.escape(name)}\s*=\s*(.+?)\s*$", line)
            if match:
                return match.group(1).strip().strip('"').strip("'")
    except OSError:
        return None
    return None


def api_key() -> str | None:
    for name in ("OR_TTS_KEY", "OPENROUTER_API_KEY"):
        value = os.environ.get(name) or _from_env_file(name)
        if value:
            return value
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenRouter Grok Voice TTS bridge")
    parser.add_argument("text_file")
    parser.add_argument("output_file")
    parser.add_argument("--voice", default=os.environ.get("GROK_TTS_VOICE") or DEFAULT_VOICE)
    parser.add_argument("--model", default=os.environ.get("GROK_TTS_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--speed", type=float, default=None)
    args = parser.parse_args()
    voice = (args.voice or DEFAULT_VOICE).strip().lower()
    model = (args.model or DEFAULT_MODEL).strip()
    if voice not in VOICES:
        print(f"unknown voice {voice!r}; expected one of {', '.join(VOICES)}", file=sys.stderr)
        return 2
    try:
        text = Path(args.text_file).read_text(encoding="utf-8").strip()
    except OSError as exc:
        print(f"cannot read text file: {type(exc).__name__}", file=sys.stderr)
        return 2
    if not text:
        print("empty text", file=sys.stderr)
        return 2
    key = api_key()
    if not key:
        print("no OpenRouter key (OR_TTS_KEY / OPENROUTER_API_KEY)", file=sys.stderr)
        return 3
    payload = {"model": model, "input": text, "voice": voice, "response_format": "mp3"}
    if args.speed is not None and 0.7 <= args.speed <= 1.5:
        payload["speed"] = args.speed
    request = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=110) as response:
            audio = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:200].decode("utf-8", "replace")
        print(f"OpenRouter TTS failed: HTTP {exc.code}: {detail}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"OpenRouter TTS transport failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    if len(audio) < 200:
        print(f"OpenRouter TTS returned {len(audio)} bytes; refusing to write", file=sys.stderr)
        return 1
    out = Path(args.output_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    return 0


if __name__ == "__main__":
    sys.exit(main())
