import { readStatusCode } from './api-transport'
import type { NativeAccessTokenCoordinatorDeps } from './native-access-token'
import { CLOUD_AGENT_TOKEN_PROVIDER, type NativeTokenSet, PORTAL_TOKEN_PROVIDER } from './native-oauth'

interface DesktopNativeTokenDeps extends Pick<NativeAccessTokenCoordinatorDeps,
  'commitRefresh' | 'loadTokens' | 'storeTokens' | 'clearTokens' | 'normalizeBaseUrl' | 'nowSeconds' | 'tokenNeedsRefresh'
> {
  refreshGatewayTokens: (baseUrl: string, tokens: NativeTokenSet) => Promise<NativeTokenSet>
  isRetiredUrl: (baseUrl: string) => boolean
}

export function createNativeTokenCoordinatorDeps(deps: DesktopNativeTokenDeps): NativeAccessTokenCoordinatorDeps {
  const { isRetiredUrl, refreshGatewayTokens, loadTokens, ...store } = deps
  return {
    ...store,
    loadTokens: baseUrl => {
      if (isRetiredUrl(baseUrl)) {
        return null
      }
      // Upgrades preserve the token store. Never reuse a hosted bearer for a direct gateway.
      const tokens = loadTokens(baseUrl)
      return tokens?.provider === CLOUD_AGENT_TOKEN_PROVIDER || tokens?.provider === PORTAL_TOKEN_PROVIDER ? null : tokens
    },
    isRefreshAuthRejection: error => readStatusCode(error) === 401,
    refreshTokens: refreshGatewayTokens
  }
}
