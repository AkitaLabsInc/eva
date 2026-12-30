import { afterEach, expect, test, vi } from 'vitest'

import { LiveTiming, PlayoutBuffer, voiceTrafficActive } from './voice-network'

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

test('keeps continuous packets gapless and absorbs repeated short stalls without delaying the next turn', () => {
  const buffer = new PlayoutBuffer()
  expect(buffer.start(0, 0)).toBe(0.02)
  expect(buffer.start(0.03, 0.04)).toBe(0.04)
  expect(buffer.start(0.08, 0.06)).toBeGreaterThan(0.1)
  for (let i = 1; i < 12; ++i) {
    expect(buffer.start(i, i - 0.15)).toBeLessThanOrEqual(i + 0.1)
  }
  expect(buffer.start(14, 11)).toBe(14.02)
  expect(buffer.start(15, 0)).toBe(15.02)
})

test('repeated audio renews the short priority window without logging every packet', () => {
  vi.useFakeTimers()
  const log = vi.spyOn(console, 'warn').mockImplementation(() => {})
  const timing = new LiveTiming('test')
  timing.start()
  timing.mark('first_audio')
  vi.advanceTimersByTime(1500)
  timing.mark('first_audio')
  vi.advanceTimersByTime(1500)
  expect(voiceTrafficActive()).toBe(true)
  expect(log).toHaveBeenCalledTimes(1)
  vi.advanceTimersByTime(600)
  expect(voiceTrafficActive()).toBe(false)
})
