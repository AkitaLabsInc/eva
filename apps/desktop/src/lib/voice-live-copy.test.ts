import { describe, expect, it } from 'vitest'

import { en } from '@/i18n/en'

import { parseAuthFallback } from './voice-live'
import { authFallbackNotice } from './voice-live-copy'

const notice = (raw: Record<string, unknown>) => authFallbackNotice(en, parseAuthFallback(raw)!, 'gpt-live')

describe('a call Auto moved to another credential', () => {
  it('keeps every credential kind the backend names, on both ends', () => {
    for (const from of ['subscription', 'api_key', 'nous'] as const) {
      for (const to of ['subscription', 'api_key', 'nous'] as const) {
        expect(parseAuthFallback({ detail: 'x', from, reason: 'refused', to })).toMatchObject({ from, to })
      }
    }

    expect(parseAuthFallback({ from: 'mystery', to: 42 })).toMatchObject({ from: 'subscription', to: 'api_key' })
    expect(parseAuthFallback(null)).toBeNull()
  })

  it('ignores obsolete managed routes from an older machine', () => {
    expect(notice({ from: 'api_key', reason: 'refused', to: 'nous' })).toBeNull()
    expect(notice({ from: 'subscription', reason: 'quota', to: 'nous' })).toBeNull()
  })

  it('keeps the plan-to-key notice for a spent or refused plan', () => {
    expect(notice({ from: 'subscription', reason: 'quota', to: 'api_key' })).toContain('voice allowance is used up')
    expect(notice({ from: 'subscription', reason: 'refused', to: 'api_key' })).toContain('plan refused')
  })

  it('has no notice on an engine without a sign-in', () => {
    expect(authFallbackNotice(en, parseAuthFallback({ to: 'api_key' })!, 'gemini-live')).toBeNull()
  })
})
