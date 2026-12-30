import { expect, test } from 'vitest'

import { httpStatusError } from './api-transport'
import { normalizeRemoteBaseUrl } from './connection-config'
import { createNativeAccessTokenCoordinator } from './native-access-token'
import { type NativeTokenSet, tokenNeedsRefresh } from './native-oauth'
import { createNativeTokenCoordinatorDeps } from './native-token-coordinator-deps'

const gatewayTokens = (overrides: Partial<NativeTokenSet> = {}): NativeTokenSet => ({
  accessToken: 'GW-AT', refreshToken: 'GW-RT', expiresAt: 1, provider: 'gateway', userId: 'u1', ...overrides
})

function makeWiring(opts: { refreshGateway?: () => Promise<NativeTokenSet> } = {}) {
  const store = new Map<string, NativeTokenSet>()
  const gatewayRefreshes: string[] = []
  const coordinator = createNativeAccessTokenCoordinator(
    createNativeTokenCoordinatorDeps({
      loadTokens: url => store.get(url) ?? null,
      storeTokens: (url, tokens) => void store.set(url, tokens),
      clearTokens: url => void store.delete(url),
      normalizeBaseUrl: normalizeRemoteBaseUrl,
      nowSeconds: () => 1_000,
      tokenNeedsRefresh,
      isRetiredUrl: url => url === 'https://retired.example.test',
      refreshGatewayTokens: async baseUrl => {
        gatewayRefreshes.push(baseUrl)
        if (opts.refreshGateway) {
          return opts.refreshGateway()
        }
        throw httpStatusError(401, 'gateway refresh rejected')
      }
    })
  )
  return { coordinator, store, gatewayRefreshes }
}

test.each([
  ['https://retired.example.test', 'gateway'],
  ['https://gw.example.test', 'hermes-cloud-agent'],
  ['https://gw.example.test', 'hermes-desktop']
])('stored credentials for %s with provider %s stay unused', async (url, provider) => {
  const { coordinator, store, gatewayRefreshes } = makeWiring()
  const original = gatewayTokens({ provider, expiresAt: 9_000 })
  store.set(url, original)
  await expect(coordinator.ensure(url)).resolves.toBeNull()
  await expect(coordinator.ensure(url, { forceRefresh: true })).resolves.toBeNull()
  expect(gatewayRefreshes).toEqual([])
  expect(store.get(url)).toEqual(original)
})

test('a gateway token set rotates through the gateway refresher; with no refresh token it is signed out', async () => {
  const { coordinator, store, gatewayRefreshes } = makeWiring({
    refreshGateway: async () => gatewayTokens({ accessToken: 'GW-AT-2', expiresAt: 9_000 })
  })

  store.set('https://gw.example.test', gatewayTokens())
  await expect(coordinator.ensure('https://gw.example.test')).resolves.toBe('GW-AT-2')
  expect(gatewayRefreshes).toEqual(['https://gw.example.test'])

  store.set('https://gw2.example.test', gatewayTokens({ refreshToken: '' }))
  await expect(coordinator.ensure('https://gw2.example.test')).resolves.toBeNull()
  expect(store.has('https://gw2.example.test')).toBe(false)
})
