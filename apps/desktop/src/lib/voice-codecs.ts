/** WebCodecs speaks raw Opus packets here. Provider connections keep their own wire formats. */
const OUTPUT = { codec: 'opus', numberOfChannels: 1, sampleRate: 48_000 }
const FRAME_US = 20_000

function remote(url: URL): boolean {
  return !['localhost', '::1', '[::1]'].includes(url.hostname) && !url.hostname.startsWith('127.')
}

export async function playbackUrl(raw: string): Promise<string> {
  if (typeof AudioDecoder === 'undefined') {
    return raw
  }
  const url = new URL(raw)
  if (remote(url) && (await AudioDecoder.isConfigSupported(OUTPUT).catch(() => null))?.supported) {
    url.searchParams.set('codec', 'opus')
    return url.toString()
  }
  return raw
}

export async function microphoneCodec(url: URL, sampleRate: number): Promise<AudioEncoderConfig | null> {
  if (!remote(url) || typeof AudioEncoder === 'undefined' || ![8000, 12000, 16000, 24000, 48000].includes(sampleRate)) {
    return null
  }
  const config: AudioEncoderConfig = {
    ...OUTPUT,
    sampleRate,
    bitrate: 24_000,
    opus: { format: 'opus', frameDuration: FRAME_US }
  }
  return (await AudioEncoder.isConfigSupported(config).catch(() => null))?.supported ? config : null
}

export function opusMicrophone(config: AudioEncoderConfig, send: (packet: ArrayBuffer) => void, fail: () => void) {
  let samples = 0
  const encoder = new AudioEncoder({
    error: fail,
    output(chunk) {
      const packet = new ArrayBuffer(chunk.byteLength)
      chunk.copyTo(packet)
      send(packet)
    }
  })
  encoder.configure(config)

  return {
    encode(data: ArrayBuffer) {
      if (encoder.state !== 'configured' || encoder.encodeQueueSize > 50) {
        return fail()
      }
      const count = data.byteLength / 2
      const frame = new AudioData({
        data, format: 's16', numberOfChannels: 1, numberOfFrames: count, sampleRate: config.sampleRate,
        timestamp: Math.round(samples * 1_000_000 / config.sampleRate)
      })
      samples += count
      try {
        encoder.encode(frame)
      } finally {
        frame.close()
      }
    },
    flush: () => encoder.flush(),
    close() {
      if (encoder.state !== 'closed') {
        encoder.close()
      }
    }
  }
}

export function opusSpeaker(play: (samples: Float32Array, rate: number) => void, fail: () => void) {
  let timestamp = 0
  const decoder = new AudioDecoder({
    error: fail,
    output(frame) {
      try {
        const samples = new Float32Array(frame.numberOfFrames)
        frame.copyTo(samples, { format: 'f32-planar', planeIndex: 0 })
        play(samples, frame.sampleRate)
      } finally {
        frame.close()
      }
    }
  })
  decoder.configure(OUTPUT)

  return {
    decode(data: ArrayBuffer) {
      if (decoder.state !== 'configured') {
        return fail()
      }
      decoder.decode(new EncodedAudioChunk({ type: 'key', timestamp, duration: FRAME_US, data }))
      timestamp += FRAME_US
    },
    flush: () => decoder.flush(),
    close() {
      if (decoder.state !== 'closed') {
        decoder.close()
      }
    }
  }
}
