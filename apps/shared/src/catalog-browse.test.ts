import { describe, expect, it } from 'vitest'

import { isEvaNativePlugin } from './catalog-browse'

describe('isEvaNativePlugin', () => {
  it.each([
    { source: 'official' },
    { source: 'bundled' },
    { tier: 'official' },
    { tier: 'community', repo: 'https://github.com/AkitaLabsInc/eva-market' },
    { tier: 'community', repo: 'https://github.com/akitalabsinc/eva-market.git' }
  ])('recognises first-party Eva plugins: %j', entry => {
    expect(isEvaNativePlugin(entry)).toBe(true)
  })

  it.each([
    { tier: 'verified', repo: 'https://github.com/tavily-ai/tavily-plugin' },
    { source: 'community', repo: 'https://github.com/NousResearch/hermes-plugins' },
    { source: 'community' }
  ])('leaves Hermes-compatible third-party plugins non-native: %j', entry => {
    expect(isEvaNativePlugin(entry)).toBe(false)
  })
})
