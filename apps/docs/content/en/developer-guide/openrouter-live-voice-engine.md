# OpenRouter Realtime as a live voice engine — design pass

> Eva now includes `openrouter-live` as an opt-in Desktop engine. See
> [OpenRouter Realtime settings](../user-guide/configuration.mdx#openrouter-realtime-for-desktop)
> for setup and how Desktop uses the profile key. The original design follows.

This note records how an `openrouter-live` engine would slot into Eva's live voice stack: the verified vendor behaviour, the exact code seams on the backend and the desktop renderer, and the open decisions. It follows the existing engine contract (`speech/voice/live_engines.py`, `apps/desktop/src/lib/voice-live-engines.ts`) rather than adding a new transport.

## Why

Today the appliance speaks through the chained path: local or cloud STT → one Eva turn → `tts.provider` (currently OpenRouter Grok Voice TTS). Sentence-level streaming already exists (`/api/audio/speak-stream`; the desktop feeds reply deltas and the server speaks each sentence as it completes), so the remaining wait is the double round trip: transcription first, then synthesis. A live engine removes that by keeping one WebSocket open for the whole conversation.

OpenRouter's Realtime (alpha) API exposes xAI's Grok Voice (`x-ai/grok-voice`) at `wss://openrouter.ai/api/alpha/realtime?model=x-ai/grok-voice`, authenticated with the profile's existing `OPENROUTER_API_KEY`. No xAI subscription is involved.

## What was verified (Dec 30, 2026, from the appliance)

| Check | Result |
| --- | --- |
| `session.update` from `speech/voice/grok_live.py::build_session_update` against `x-ai/grok-voice` | Accepted (`session.updated`), including the xAI-shaped top-level `voice`, `turn_detection`, nested `audio` formats and the three `openai_function_tools()` definitions |
| Text turn (`conversation.item.create` + `response.create`) | `response.output_audio.delta` events arrived (24 kHz mono PCM), `response.output_audio_transcript.delta` streamed, `response.done` completed |
| OpenAI browser-style subprotocol auth: `['realtime', 'openai-insecure-api-key.<key>']` | Connects; `ws.subprotocol == 'realtime'`. This is the same mechanism the renderer already uses for ElevenLabs (`realtime-socket-vendors.ts`), so no header path is needed |
| `xai-client-secret.<key>` subprotocol | Rejected (HTTP 401) — do not reuse the Grok-live protocol row |
| `conversation.item.create` with xAI's `force_message` item | Not reliable through OpenRouter (alpha returned `internal_error` / HTTP 502 on connections during the test window) |
| Stability | Alpha is intermittent: several connections returned HTTP 502 or `server_error: internal_error` within minutes of successful turns. Any engine must fall back to `chained` on session failure |

Model properties from OpenRouter's realtime model table: Grok Voice supports function tools, caller transcripts, interruption/truncation and session updates; it is **not** full duplex (that list is Gemini Live Duplex 1, GPT-Live and Fish Audio Realtime-1 Mini). Billing is per minute of session time.

## Backend design

New module `speech/voice/openrouter_live.py`, mirroring `grok_live.py`:

- `openrouter_live_status(voice)` → `available` when `OPENROUTER_API_KEY` resolves for the profile (credential pool or `.env`), `model` = `x-ai/grok-voice`, `voice` = `voice.openrouter_live.voice` or `eve`. Never returns the key.
- `create_openrouter_session(voice, history)` → the same grant shape every engine returns:
  ```json
  {
    "token": "<exchange credential>",
    "url": "wss://openrouter.ai/api/alpha/realtime?model=x-ai/grok-voice",
    "model": "x-ai/grok-voice",
    "voice": "eve",
    "session_update": { "...": "built like build_session_update, audio rates 24000/24000" }
  }
  ```
  `session_update` reuses `live_policy.realtime_instructions()` and `live_policy.openai_function_tools()` so delegation works unchanged.
- Register in `speech/voice/live_engines.py`:
  ```python
  LiveEngine("openrouter-live", frozenset({"openrouter", "openrouter-voice"}),
             openrouter_live.openrouter_live_status, _openrouter_live_session)
  ```
  Do **not** add it to `AUTO_ORDER`: the OpenRouter key is also the chat key, and auto-selecting a per-minute-billed realtime call on every voice session would surprise. Opt-in only, like `elevenlabs-live`.
- `VOICE_CHAT_MODES` picks up the new key automatically; `resolve_voice_live_status` exposes readiness under `engines["openrouter-live"]`.

## Desktop renderer design

Three small rows, no new transport code:

1. `apps/desktop/src/lib/voice-live.ts` — add `'openrouter-live'` to the `LiveEngineMode` union.
2. `apps/desktop/src/lib/voice-live-engines.ts` — `LIVE_ENGINES` row: `new RealtimeSocketLiveSession('openrouter-live', handlers, owner)` plus `prewarmLiveGrant('openrouter-live', owner, history)`.
3. `apps/desktop/src/lib/realtime-socket-vendors.ts` — extend `RealtimeSocketEngine` and add a vendor row:
   - `protocols: token => ['realtime', 'openai-insecure-api-key.' + token]` (verified)
   - `inputSampleRate: 24_000` (session.update uses `audio/pcm` at 24 kHz in both directions)
   - `sayEvents: text => [ messageItem('user', systemTagged('Say this to the user now, word for word, then stop: ' + text)), { type: 'response.create' } ]` — the ElevenLabs style; OpenRouter's Grok is xAI-compatible but `force_message` was not dependable through the alpha.
   - `noteItem: text => messageItem('system', text)`
   - `keepAliveMs: 45_000`, `sessionLimitMs: null` (OpenRouter pings the socket; confirm the idle close empirically before pinning).

The renderer's event map (`response.output_audio.delta`, `response.output_audio_transcript.delta`, `response.done`, `session.updated`, `input_audio_buffer.speech_started/stopped`) matches the events observed from OpenRouter; `input_audio_buffer.*` with `server_vad` is the one pair not yet captured in a live microphone test and should be checked first when integrating.

## Security

- The renderer receives the real profile `OPENROUTER_API_KEY` as the subprotocol credential: OpenRouter's alpha has no ephemeral client-secret mint (that is what xAI's `POST /realtime/client_secrets` gives `grok-live`). The desktop app already talks to the host over the authenticated gateway link and is operator-owned, so this is acceptable for an opt-in engine, but it belongs in the engine's status reason and docs.
- If OpenRouter later ships provisioning-key-scoped or short-lived keys, mint a session key host-side and return that instead. The grant schema does not change.

## Failure handling and fallback

- `create_live_session` errors (`MissingLiveCredential`, `VendorUnreachable`, `VendorRefusal`) already surface to the renderer's session request; the desktop's live conversation hook falls back to the chained path when a grant fails.
- Mid-call failures: the alpha's intermittent 502 / `internal_error` ends the socket; `closeReason` should map connection loss to `connection_lost` (existing path), and the UI offers reconnect, which re-mints the grant.
- Session cap and billing: per-minute billing means the grant path should keep the existing hang-up release behaviour; OpenRouter sessions have no server-side `release_id`, so `release` stays `None`.

## Work breakdown

| Step | Files | Effort |
| --- | --- | --- |
| Backend engine module + registration + status test | `speech/voice/openrouter_live.py`, `speech/voice/live_engines.py`, `tests/…` | small |
| Desktop engine rows (union + record + vendor row) | 3 TS files above | small |
| Live microphone smoke test (VAD events, interruption, `sayEvents` playback) | desktop only | medium — needs a real call |
| Docs | `guides/netbsd-voice.md` realtime section | small |

## Open questions

- Does `input_audio_buffer.speech_started/stopped` fire with `server_vad` on `x-ai/grok-voice` through OpenRouter? (Verify during the smoke test.)
- Is the alpha session's idle close time documented? If not, keep `keepAliveMs` non-null and cheap (empty append).
- Should `openrouter-live` appear in the desktop settings picker while the endpoint is alpha, or behind a warning hint?
