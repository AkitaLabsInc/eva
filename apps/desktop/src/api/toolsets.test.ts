// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'

import { setApiRequestConnection, setApiRequestProfile } from './client'
import { getComputerUseStatus, getToolsetConfig, grantComputerUsePermissions } from './toolsets'

afterEach(() => {
  setApiRequestConnection(null)
  setApiRequestProfile(null)
  vi.unstubAllGlobals()
})

it.each(['local', 'homelab'])(
  'routes computer readiness and permission actions to the explicit %s owner',
  async connectionId => {
    const api = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('hermesDesktop', { api })
    setApiRequestConnection('other-gateway')
    setApiRequestProfile('other-agent')
    const owner = { connectionId, profile: 'research' }

    await getComputerUseStatus(owner)
    await grantComputerUsePermissions(owner)

    expect(api).toHaveBeenNthCalledWith(1, {
      ...owner,
      priority: 'foreground',
      path: '/api/tools/computer-use/status'
    })
    expect(api).toHaveBeenNthCalledWith(2, {
      ...owner,
      priority: 'foreground',
      path: '/api/tools/computer-use/permissions/grant',
      method: 'POST'
    })
  }
)

it('keeps direct tools from older machines while leaving obsolete providers unselected', async () => {
  const api = vi.fn().mockResolvedValue({
    active_provider: 'Nous Subscription',
    has_category: true,
    name: 'image_gen',
    providers: [
      { name: 'Nous Subscription', managed_nous_feature: 'image_gen' },
      { name: 'OpenRouter' },
      { name: 'Older portal', requires_nous_auth: true }
    ]
  })
  vi.stubGlobal('hermesDesktop', { api })

  const result = await getToolsetConfig('image_gen')

  expect(result.active_provider).toBeNull()
  expect(result.providers).toEqual([{ name: 'OpenRouter' }])
})
