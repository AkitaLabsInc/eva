import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => vi.unstubAllGlobals())

it.each([16_000, 24_000, 48_000])('keeps both mic channels aligned across 20 ms boundaries at %i Hz', async rate => {
  type Processor = { process(inputs: Float32Array[][]): boolean }
  let make: new () => Processor
  const frames: Float32Array[][] = []
  vi.resetModules()
  vi.stubGlobal('sampleRate', rate)
  vi.stubGlobal('AudioWorkletProcessor', class {
    port = { postMessage: (channels: Float32Array[]) => frames.push(channels) }
  })
  vi.stubGlobal('registerProcessor', (_name: string, ctor: new () => Processor) => { make = ctor })
  await import('./voice-frame-processor')
  const processor = new make!()
  const count = rate / 50
  for (let n = 0; n < count * 4; n += 128) {
    const samples = Float32Array.from({ length: 128 }, (_, i) => n + i + 1)
    processor.process([[samples, samples.map(value => -value)]])
    expect(frames.length).toBe(Math.floor((n + 128) / count))
  }
  expect(frames[0][0]).toHaveLength(count)
  expect(frames[1][1][0]).toBe(-count - 1)
  expect(frames[3][0][count - 1]).toBe(count * 4)
})
