#!/usr/bin/env python3
"""Bridge OpenRouter Speech-to-Text into Eva as a command STT provider.

Usage: openrouter_grok_stt.py <input-audio> <output-text> [--model MODEL] [--language LANG]

Sends the recorded audio to https://openrouter.ai/api/v1/audio/transcriptions
(default model x-ai/grok-stt-2.0) and writes the transcript text to <output-text>.

The audio is uploaded in its own container (wav, mp3, webm, ogg, m4a, flac, aac);
anything else is converted to 16 kHz mono WAV with ffmpeg first. Pass the command's OR_TTS_KEY through env_passthrough.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "x-ai/grok-stt-2.0"
ENDPOINT = "https://openrouter.ai/api/v1/audio/transcriptions"
FORMATS = {"wav", "mp3", "webm", "ogg", "m4a", "flac", "aac"}


def prepare(path: Path) -> tuple[bytes, str]:
    """Keep a conversion only until its bytes have been read, including on failure."""
    fmt = path.suffix.lower().lstrip(".")
    if fmt in FORMATS:
        return path.read_bytes(), fmt
    with tempfile.TemporaryDirectory(prefix="openrouter-stt-") as tmp:
        converted = Path(tmp) / "input.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
                        "-i", str(path.resolve()), "-map", "0:a:0", "-ar", "16000", "-ac", "1",
                        "-c:a", "pcm_s16le", str(converted)],
                       check=True, timeout=60, stdin=subprocess.DEVNULL)
        return converted.read_bytes(), "wav"


def spelling(pair: str) -> tuple[str, str]:
    before, _, after = pair.partition("=")
    if not before or not after:
        raise argparse.ArgumentTypeError("expected OLD=NEW")
    return before, after


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenRouter speech-to-text bridge")
    parser.add_argument("input_file")
    parser.add_argument("output_file")
    parser.add_argument("--model", default=os.environ.get("GROK_STT_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--language", default="")
    parser.add_argument("--replace-name", action="append", type=spelling, default=[], metavar="OLD=NEW",
                        help="Optional whole-name spelling correction. Repeat for additional spellings.")
    args = parser.parse_args()
    source = Path(args.input_file)
    if not source.is_file():
        print(f"audio file not found: {source.name}", file=sys.stderr)
        return 2
    key = os.environ.get("OR_TTS_KEY", "").strip()
    if not key:
        print("Configure OR_TTS_KEY and add it to the command provider’s env_passthrough.", file=sys.stderr)
        return 3
    try:
        upload, fmt = prepare(source)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"audio conversion failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    encoded = base64.b64encode(upload).decode("ascii")
    payload: dict = {"model": (args.model or DEFAULT_MODEL).strip(),
                     "input_audio": {"data": encoded, "format": fmt}}
    language = (args.language or "").strip()
    if language and language.lower() not in ("auto", "none"):
        payload["language"] = language
    request = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        print(f"OpenRouter STT failed: HTTP {exc.code}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"OpenRouter STT transport failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    if not isinstance(result, dict) or not isinstance(result.get("text"), str):
        print("OpenRouter STT returned no transcript", file=sys.stderr)
        return 1
    text = result["text"].strip()
    if args.replace_name:
        names = dict(args.replace_name)
        pattern = r"\b(?:" + "|".join(re.escape(name) for name in names) + r")\b"
        text = re.sub(pattern, lambda match: names[match.group()], text)
    out = Path(args.output_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + ("\n" if text else ""), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
