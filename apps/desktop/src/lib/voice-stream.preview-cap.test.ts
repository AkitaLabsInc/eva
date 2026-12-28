// @vitest-environment jsdom
// A re-transcribe preview's words stop at the host's cap, so the mic stops streaming to it there.
import { afterEach, describe, expect, it, vi } from 'vitest'

const sent: unknown[] = []
let current: FakeSocket
let endpoint = 'ws://127.0.0.1:9/api/audio/transcribe-stream'

class FakeSocket {
  static OPEN = 1
  binaryType = ''
  readyState = 1
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onopen: (() => void) | null = null

  constructor() {
    current = this
    queueMicrotask(() => this.onopen?.())
  }

  close() {
    this.readyState = 3
  }

  send(data: unknown) {
    sent.push(data)
  }
}

vi.mock('@/api/canonical-protocol', () => ({ openGatewaySocket: () => new FakeSocket() }))
vi.mock('@/lib/sibling-ws-url', () => ({
  resolveSiblingWsUrl: async () => endpoint
}))

import { openDictationStream, PREVIEW_MAX_AUDIO_S } from './voice-stream'

const owner = { profile: 'default' } as never
const RATE = 16_000
const SECOND = new ArrayBuffer(RATE * 2)

afterEach(() => {
  vi.unstubAllGlobals()
  endpoint = 'ws://127.0.0.1:9/api/audio/transcribe-stream'
  sent.length = 0
})

describe('live words preview upload', () => {
  it('sends no audio past the preview cap; a live wire keeps every chunk', async () => {
    vi.stubGlobal('WebSocket', FakeSocket)
    const preview = await openDictationStream(owner, RATE, undefined, 'dictation', true)

    for (let second = 0; second < PREVIEW_MAX_AUDIO_S + 10; second += 1) {
      preview!.pushAudio(SECOND)
    }

    expect(sent.filter(frame => frame instanceof ArrayBuffer)).toHaveLength(PREVIEW_MAX_AUDIO_S)

    sent.length = 0
    const wire = await openDictationStream(owner, RATE, undefined, 'dictation', false)

    for (let second = 0; second < PREVIEW_MAX_AUDIO_S + 10; second += 1) {
      wire!.pushAudio(SECOND)
    }

    expect(sent.filter(frame => frame instanceof ArrayBuffer)).toHaveLength(PREVIEW_MAX_AUDIO_S + 10)
    vi.unstubAllGlobals()
  })
})

it('starts on PCM, switches only after an Opus acknowledgement and drains the last packet before EOS', async () => {
  endpoint = 'wss://example.invalid/api/audio/transcribe-stream'
  vi.stubGlobal('WebSocket', FakeSocket)
  vi.stubGlobal('AudioData', class { close() {} })
  vi.stubGlobal('AudioEncoder', class {
    static async isConfigSupported() { return { supported: true } }
    state = 'configured'
    constructor(private io: AudioEncoderInit) {}
    configure() {}
    encode() {}
    close() {}
    async flush() {
      this.io.output({ byteLength: 4, copyTo: () => {} } as unknown as EncodedAudioChunk)
    }
  })
  const wire = await openDictationStream(owner, RATE)
  const pcm = new ArrayBuffer(640)
  wire!.pushAudio(pcm)
  expect(sent).toEqual([JSON.stringify({ sample_rate: RATE, offer: 'opus' }), pcm])
  current.onmessage!({ data: JSON.stringify({ type: 'codec', codec: 'opus' }) })
  wire!.pushAudio(pcm)
  const stopped = wire!.stop()
  await Promise.resolve()
  expect(sent.slice(2)).toEqual([JSON.stringify({ codec: 'opus' }), new ArrayBuffer(4), JSON.stringify({ eos: true })])
  current.onmessage!({ data: JSON.stringify({ type: 'final', transcript: 'done' }) })
  await expect(stopped).resolves.toBe('done')
})
