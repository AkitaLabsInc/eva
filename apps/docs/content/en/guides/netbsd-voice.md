# Voice on the NetBSD appliance

The appliance hears and speaks through two `command` providers in `config.yaml` — no extra Eva plugin is required. Both bridge to OpenRouter with the profile's existing `OPENROUTER_API_KEY` (read from the environment, or falling back to the profile `.env` when command-provider secret scrubbing removed it from the child).

## Speaking: OpenRouter Grok Voice TTS

`scripts/openrouter_grok_tts.py` calls `POST https://openrouter.ai/api/v1/audio/speech` with `x-ai/grok-voice-tts-1.0` and writes the returned MP3. Voices are `eve`, `ara`, `rex`, `sal` and `leo`; `mp3` or 24 kHz mono `pcm` are the supported response formats.

```yaml
tts:
  provider: grok_eve
  providers:
    grok_eve:
      type: command
      format: mp3
      voice: eve
      model: x-ai/grok-voice-tts-1.0
      timeout: 120
      command: "python3 /srv/eva-home/scripts/openrouter_grok_tts.py {text_path} {output_path} --voice {voice} --model {model}"
```

Change the voice with `eva config set --force tts.providers.grok_eve.voice ara` (custom provider keys want `--force`), then speak again. `--speed` (0.7–1.5) can be added to the command if a different pace is wanted.

## Listening: OpenRouter Grok STT or local whisper.cpp

On a small VM, local whisper.cpp is slow: `base` takes about 8 s for a 4-second clip on two threads (about 3.7 s on six). OpenRouter's transcription endpoint answers in under a second and needs no model download:

```yaml
stt:
  provider: openrouter-grok
  providers:
    openrouter-grok:
      type: command
      format: txt
      model: x-ai/grok-stt-2.0
      timeout: 60
      command: "python3 /srv/eva-home/scripts/openrouter_grok_stt.py {input_path} {output_path} --model {model} --language {language}"
    netbsd-whisper:              # offline fallback: flip stt.provider back to this
      type: command
      format: txt
      timeout: 300
      command: "/usr/pkg/bin/ffmpeg -nostdin -v error -protocol_whitelist file,pipe -i {input_path} -map 0:a:0 -ar 16000 -ac 1 -c:a pcm_s16le {output_dir}/speech.wav && /usr/local/bin/eva-whisper-cli -m /srv/models/ggml-base.bin -f {output_dir}/speech.wav -l {language} -t 6 -nt -ng -np -otxt -of {output_dir}/transcript"
```

`openrouter_grok_stt.py` uploads the recording in its own container (wav, mp3, webm, ogg, m4a, flac, aac) and converts anything else with ffmpeg. Transcripts are normalised so the spelled name reads `Shaun`.

## Voice chat mode

With the configuration above, `voice.voice_chat_mode: chained` runs the round trip: local or cloud STT → Eva's reply → `grok_eve` TTS. Set it explicitly so voice chat never waits on a realtime credential.

## Realtime (alpha), not wired into Eva yet

OpenRouter also serves `x-ai/grok-voice` over its Realtime WebSocket at `wss://openrouter.ai/api/alpha/realtime?model=x-ai/grok-voice`, authenticated with the same OpenRouter key. It speaks the OpenAI Realtime event schema — session updates, audio and transcript deltas, function tools — and a plain text turn returns PCM audio in a single round. Eva's live-engine table has no OpenRouter entry yet, so chained mode remains the supported path on the appliance. For true listen-while-speaking duplex, OpenRouter currently lists Gemini Live Duplex 1, GPT-Live and Fish Audio Realtime-1 Mini; Grok Voice supports interruption and truncation but is turn-based.
