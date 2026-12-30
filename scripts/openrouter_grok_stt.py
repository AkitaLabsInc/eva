#!/usr/bin/env python3
"""Bridge OpenRouter Speech-to-Text into Eva as a command STT provider.

Usage: openrouter_grok_stt.py <input-audio> <output-text> [--model MODEL] [--language LANG]

Sends the recorded audio to https://openrouter.ai/api/v1/audio/transcriptions
(default model x-ai/grok-stt-2.0) and writes the transcript text to <output-text>.

The audio is uploaded in its own container (wav, mp3, webm, ogg, m4a, flac, aac);
anything else is converted to 16 kHz mono WAV with ffmpeg first. The API key is read
from the environment (OR_TTS_KEY, then OPENROUTER_API_KEY) and, if neither reached
this child, from the profile .env file directly. The key is never printed.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "x-ai/grok-stt-2.0"
ENDPOINT = "https://openrouter.ai/api/v1/audio/transcriptions"
FORMATS = {"wav", "mp3", "webm", "ogg", "m4a", "flac", "aac"}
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


def prepare(path: Path) -> tuple[Path, str]:
    """Return (audio file, format) ready to upload; convert unknown containers to WAV."""
    fmt = path.suffix.lower().lstrip(".")
    if fmt in FORMATS:
        return path, fmt
    ffmpeg = shutil.which("ffmpeg") or "/usr/pkg/bin/ffmpeg"
    converted = Path(tempfile.mkdtemp(prefix="openrouter-stt-")) / "input.wav"
    subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(path),
                    "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(converted)],
                   check=True, timeout=60, stdin=subprocess.DEVNULL)
    return converted, "wav"


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenRouter speech-to-text bridge")
    parser.add_argument("input_file")
    parser.add_argument("output_file")
    parser.add_argument("--model", default=os.environ.get("GROK_STT_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--language", default="")
    args = parser.parse_args()
    source = Path(args.input_file)
    if not source.is_file():
        print(f"audio file not found: {source.name}", file=sys.stderr)
        return 2
    key = api_key()
    if not key:
        print("no OpenRouter key (OR_TTS_KEY / OPENROUTER_API_KEY)", file=sys.stderr)
        return 3
    try:
        upload, fmt = prepare(source)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"audio conversion failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    encoded = base64.b64encode(upload.read_bytes()).decode("ascii")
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
        detail = exc.read()[:200].decode("utf-8", "replace")
        print(f"OpenRouter STT failed: HTTP {exc.code}: {detail}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"OpenRouter STT transport failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    text = str(result.get("text") or "").strip()
    # Speech-to-text favours common spellings; keep the owner's name right.
    text = re.sub(r"\b(?:Sean|Shawn)\b", "Shaun", text)
    out = Path(args.output_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + ("\n" if text else ""), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
