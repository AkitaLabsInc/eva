---
title: "Audio Pro Ops — Transcribe audio and speak with Deepgram and ElevenLabs"
sidebar_label: "Audio Pro Ops"
description: "Transcribe audio and speak with Deepgram and ElevenLabs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Audio Pro Ops

Transcribe audio and speak with Deepgram and ElevenLabs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/audio-pro-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `audio`, `speech-to-text`, `text-to-speech`, `transcription`, `tts`, `deepgram`, `elevenlabs`, `media` |
| Related skills | [`voice-note`](../../bundled/productivity/productivity-voice-note.md), [`podcast-studio`](../../optional/media/media-podcast-studio.md), [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`youtube-content`](../../bundled/media/media-youtube-content.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Audio Pro Ops

Deepgram transcription and ElevenLabs speech synthesis through the `audio-pro` plugin
(toolset `audio-pro`: `audio_status`, `audio_transcribe`, `audio_speak`; CLI
`eva audio status|transcribe|speak`). The plugin also registers host speech providers:
`stt.provider: deepgram` and `tts.provider: elevenlabs-pro`.

## When to Use

- Turn a local audio recording into text with Deepgram (meetings, voice notes, interview
  clips, podcast segments).
- Synthesize a spoken clip with ElevenLabs and save it as an MP3 under the plugin data
  directory for playback or delivery.
- Configure Eva's speech routes so voice replies use ElevenLabs and transcription uses
  Deepgram, instead of a built-in provider.
- Check which audio providers have keys configured without revealing secrets.

For local/offline transcription or the built-in providers, keep using the relevant voice
settings; `audio-pro` is the optional cloud upgrade.

## Tools and CLI

- `audio_status` — configured providers, whether each key is present and its source
  (`settings` or `environment`), model ids, configured voice id, limits and notes. No
  network and no secrets.
- `audio_transcribe` — args: `path` (local audio file), optional `language` (BCP-47 hint,
  e.g. `en` or `en-US`). POSTs raw bytes to
  `https://api.deepgram.com/v1/listen?model=<deepgram_model>&smart_format=true[&language=…]`
  with `Authorization: Token <key>`. Default model `nova-2`; files must exist, be
  non-empty and fit `max_audio_bytes` (default 25 MB). Returns `{ok, provider, model,
  transcript, confidence, language, duration_seconds, request_id, characters, key_source}`.
- `audio_speak` — args: `text` (≤ 5000 characters), optional `output_path` (plain `.mp3`
  filename inside `<plugin data dir>/audio/`; no directories or `..`), optional `voice_id`,
  optional `model_id`. POSTs JSON `{text, model_id}` to
  `https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128`
  with `xi-api-key`. Returns `{ok, provider, model_id, voice_id, output_format, path,
  bytes, characters}`. Existing files are not overwritten.

CLI: `eva audio status [--json]`, `eva audio transcribe <path> [--language LANG] [--json]`,
`eva audio speak <text> [--output FILENAME] [--voice-id ID] [--model-id ID] [--json]`.
CLI failures exit 1 with a `✗ …` line.

## Provider Registration

- Transcription: set `stt.provider: deepgram`. Provider name `deepgram` is not a built-in.
- TTS: set `tts.provider: elevenlabs-pro`. The name `elevenlabs` is a built-in and always
  wins, so this plugin's provider is `elevenlabs-pro`. The provider writes the host's
  requested `output_path`; MP3 is default, `opus`/`ogg` map to `opus_48000_128`, `wav` maps
  to `wav_24000`, and unsupported formats fall back to MP3 with an `.mp3` extension.

## Settings and Keys (`plugins.entries.audio-pro.settings`)

- `deepgram_api_key` (empty) — fallback env `DEEPGRAM_API_KEY`.
- `elevenlabs_api_key` (empty) — fallback env `ELEVENLABS_API_KEY`.
- `deepgram_model` (`nova-2`; set `nova-3` to opt into Deepgram's newer model).
- `elevenlabs_model` (`eleven_multilingual_v2`).
- `elevenlabs_voice_id` (`21m00Tcm4TlvDq8ikWAM` legacy default).
- `max_audio_bytes` (26214400 = 25 MB; clamp 1–104857600).
- `request_timeout_seconds` (60; clamp 1–300).

Keys are read from settings first, then profile secrets/environment, sent only to their
own provider, never echoed in results or errors, and redacted from upstream error text.
Missing keys return a `ToolError` with `reason: missing_key`.

**Voice id caution:** ElevenLabs retired its default voices on 2026-12-31. The default
`21m00Tcm4TlvDq8ikWAM` (Rachel) routes to Janet where legacy routing is available; accounts
created since March 2026 have no default voices. Ask the user for a voice id from their own
ElevenLabs voice library and set `elevenlabs_voice_id` (or pass `voice_id`).

## Source URLs, Limits and Terms

- Deepgram: https://api.deepgram.com/v1/listen (pre-recorded REST API; `Authorization:
  Token`; `model`, `smart_format`, `language`; response
  `results.channels[0].alternatives[0].transcript`). Deepgram's pricing, terms and data
  retention policy apply; check them before uploading sensitive audio.
- ElevenLabs: https://api.elevenlabs.io/v1/text-to-speech/&#123;voice_id&#125; (`xi-api-key`;
  `output_format=mp3_44100_128`; JSON `text`, `model_id`). ElevenLabs' terms, voice
  licensing and pricing apply; higher bitrates/sample rates may require paid tiers.
- Plugin code MIT. No telemetry, subprocesses, cache or background work; each call sends
  data only to the selected provider over HTTPS.

## Privacy and Terms

Audio, transcripts and synthesized text go only to the provider selected for that call
(Deepgram for transcription, ElevenLabs for synthesis), under that provider's terms and
privacy policy. Obtain consent before recording or uploading someone's voice, respect
recording laws, and do not clone or imitate a person's voice without authorization. Label
AI-generated audio when it could be mistaken for a real person. Check provider pricing
and data-retention terms before sending confidential material.

## Practices

- **Consent and law:** record and upload audio only with consent and where permitted;
  avoid sending confidential recordings or private text to cloud providers without the
  user's agreement. Do not synthesize speech to impersonate someone or deceive listeners;
  label AI-generated audio where appropriate.
- **Check before spending:** call `audio_status` to confirm which provider is configured;
  missing keys produce a clear error rather than a network call.
- **Transcription quality:** pass a `language` hint when known; verify names/numbers and
  treat transcripts as machine output, not ground truth. Empty transcripts can mean silence
  or unsupported audio.
- **File hygiene:** `audio_transcribe` accepts local files only and enforces the size cap;
  `audio_speak` writes only inside the plugin data directory's `audio/` folder. Read back
  the returned `path` before attaching or playing it.
- **Errors:** report the key-redacted message and `reason` (`missing_key`, `auth`,
  `rate_limited`, `too_large`, `invalid_arguments`, `bad_upstream_response`, etc.). Do not
  retry a 401/403 blindly; fix the key first.

## Verify

- `eva audio status --json` — providers, key presence (no secrets), models and voice id.
- `eva audio transcribe /path/to/audio.wav --language en --json` — Deepgram transcription.
- `eva audio speak "Hello from Eva" --output hello --json` — writes an MP3 under the
  plugin data dir `audio/`.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/audio-pro/tests -q`.
- Real Deepgram/ElevenLabs success calls require keys; without keys the endpoints answer
  HTTP 401 (verified), which is reported as `reason: auth`.
