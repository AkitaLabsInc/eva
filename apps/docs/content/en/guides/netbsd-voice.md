# Voice on the NetBSD appliance

Configure two command providers for speech recognition and synthesis.
Both send their inputs to OpenRouter and can incur charges. For local processing,
keep a local transcription provider and select a local voice.

The examples assume the checkout is in `/srv/eva-agent`. Adjust the paths
and Python executable for your installation. Give these commands a dedicated
OpenRouter key named `OR_TTS_KEY` in the service environment. Only its name
belongs in `config.yaml`. The scripts do not read the agent's credential files.

## Speaking: OpenRouter Grok Voice TTS

`scripts/openrouter_grok_tts.py` calls `POST https://openrouter.ai/api/v1/audio/speech` with `x-ai/grok-voice-tts-1.0` and writes the returned audio. Voices are `eve`, `ara`, `rex`, `sal` and `leo`; `mp3` or 24 kHz mono `pcm` are the supported response formats. Add `--format wav` (with `format: wav` in the provider block) to request `pcm` and wrap it in a WAV header here: the speak stream then reads it with the stdlib and skips the ffmpeg decode, about a third of a second per sentence.

```yaml
tts:
  provider: grok_eve
  providers:
    grok_eve:
      type: command
      env_passthrough: [OR_TTS_KEY]
      format: wav
      voice: eve
      model: x-ai/grok-voice-tts-1.0
      timeout: 120
      command: "/usr/pkg/bin/python3.14 /srv/eva-agent/scripts/openrouter_grok_tts.py {text_path} {output_path} --voice {voice} --model {model} --format wav"
```

Change the voice with `eva config set --force tts.providers.grok_eve.voice ara` (custom provider keys want `--force`), then speak again. `--speed` (0.7–1.5) can be added to the command if a different pace is wanted.

If OpenRouter returns HTTP 502, 503 or 504, the command waits 0.4 seconds and retries the affected text once with the same voice. It skips the retry if the server sends `Retry-After` or the request has run out of time. The retry uses up to 10 seconds of the remaining request timeout. If the service stays unavailable, you can still read the reply in chat.

## Listening: OpenRouter Grok STT or local whisper.cpp

On a small VM, local whisper.cpp is slow: `base` takes about 8 s for a 4-second clip on two threads (about 3.7 s on six). OpenRouter's transcription endpoint answers in under a second and needs no model download:

```yaml
stt:
  provider: openrouter-grok
  providers:
    openrouter-grok:
      type: command
      env_passthrough: [OR_TTS_KEY]
      format: txt
      model: x-ai/grok-stt-2.0
      timeout: 160
      command: "/usr/pkg/bin/python3.14 /srv/eva-agent/scripts/openrouter_grok_stt.py {input_path} {output_path} --model {model} --language {language}"
    netbsd-whisper:              # offline fallback: flip stt.provider back to this
      type: command
      format: txt
      timeout: 300
      command: "/usr/pkg/bin/ffmpeg -nostdin -v error -protocol_whitelist file,pipe -i {input_path} -map 0:a:0 -ar 16000 -ac 1 -c:a pcm_s16le {output_dir}/speech.wav && /usr/local/bin/eva-whisper-cli -m /srv/models/ggml-base.bin -f {output_dir}/speech.wav -l {language} -t 6 -nt -ng -np -otxt -of {output_dir}/transcript"
```

`openrouter_grok_stt.py` uploads the recording in its own container (wav, mp3, webm, ogg, m4a, flac, aac) and converts anything else with ffmpeg. By default the command leaves names as transcribed. To opt into a personal spelling, append `--replace-name Cathy=Kathy` to the transcription command (repeat the flag for more names). The first spelling is what the model produced; the second is the preferred one. Each flag changes every matching name.

## Voice chat mode

With the configuration above, `voice.voice_chat_mode: chained` runs the round trip: local or cloud STT → Eva's reply → `grok_eve` TTS. Set it explicitly so voice chat never waits on a realtime credential.
