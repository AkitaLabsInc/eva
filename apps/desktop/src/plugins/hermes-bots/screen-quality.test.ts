import { afterEach, expect, test, vi } from 'vitest'

import { adaptScreenQuality } from './screen-quality'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

test('reduces screen traffic during voice, recovers after a quiet period and detaches on close', () => {
  vi.useFakeTimers()
  const connection = { downlink: 10, rtt: 50 }
  vi.stubGlobal('navigator', { connection })
  const viewer = { qualityLevel: 6, compressionLevel: 2 }
  let active = false
  const release = adaptScreenQuality(viewer, () => active)
  expect(viewer.qualityLevel).toBe(7)
  active = true
  vi.advanceTimersByTime(1000)
  expect(viewer.qualityLevel).toBeLessThan(7)
  active = false
  vi.advanceTimersByTime(1000)
  expect(viewer.qualityLevel).toBeLessThan(7)
  vi.advanceTimersByTime(3000)
  expect(viewer.qualityLevel).toBe(7)
  connection.downlink = 0.8
  vi.advanceTimersByTime(1000)
  expect(viewer.compressionLevel).toBeGreaterThan(2)
  release()
  expect(vi.getTimerCount()).toBe(0)
})
