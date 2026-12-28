import type { SessionUsageResponse } from '@hermes/shared/gateway-types'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { sessionCommands } from '../app/slash/commands/session.js'
import { applyLocale, resetLocale, t } from '../i18n/runtime.js'

const usageCommand = sessionCommands.find(cmd => cmd.name === 'usage')!

const guarded =
  <T>(fn: (r: T) => void) =>
  (r: null | T) => {
    if (r) {
      fn(r)
    }
  }

/** Build a ctx whose rpc routes by method name to a supplied map of results. */
const buildCtx = (results: Record<string, unknown>) => {
  const sys = vi.fn()
  const panel = vi.fn()

  const rpc = vi.fn((method: string, _params: unknown) => Promise.resolve(results[method]))

  const ctx = {
    gateway: { rpc },
    guarded,
    guardedErr: vi.fn(),
    sid: 'sid-1',
    stale: () => false,
    transcript: { page: vi.fn(), panel, sys }
  }

  const run = async (arg: string) => {
    usageCommand.run(arg, ctx as any, 'usage')
    await rpc.mock.results[0]?.value
    await Promise.resolve()
    await Promise.resolve()
  }

  return { ctx, panel, rpc, run, sys }
}

const baseUsage = (overrides: Partial<SessionUsageResponse> = {}): SessionUsageResponse =>
  ({ calls: 0, input: 0, output: 0, total: 0, ...overrides }) as SessionUsageResponse

describe('/usage slash command', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('uses a locale pack applied after import for an empty session', async () => {
    applyLocale('xx', {
      lang: 'xx',
      messages: { 'slashCmd.session.usage.cta': 'ZZ-CTA', 'slashCmd.session.usage.noCalls': 'ZZ-NOCALLS' },
      surface: 'tui'
    })

    try {
      const { run, sys } = buildCtx({ 'session.usage': baseUsage({ calls: 0, credits_lines: [] }) })
      await run('')
      expect(sys.mock.calls).toEqual([['ZZ-NOCALLS']])
    } finally {
      resetLocale()
    }
  })

  it('ignores billing fields from an older gateway in an empty session', async () => {
    const { panel, rpc, run, sys } = buildCtx({
      'session.usage': baseUsage({ credits_lines: ['Legacy balance'], credits_usage_window: true })
    })
    await run('')
    expect(rpc.mock.calls).toEqual([['session.usage', { session_id: 'sid-1' }]])
    expect(sys.mock.calls).toEqual([[t('slashCmd.session.usage.noCalls')]])
    expect(panel).not.toHaveBeenCalled()
  })

  it('shows session totals with no extra balance panel or billing commands', async () => {
    const { panel, run, sys } = buildCtx({
      'session.usage': baseUsage({
        calls: 2, input: 80, output: 10, total: 90, model: 'local-model', credits_lines: ['Legacy balance']
      })
    })
    await run('')
    expect(sys).not.toHaveBeenCalled()
    expect(panel).toHaveBeenCalledExactlyOnceWith(t('slashCmd.session.usage.usageTitle'), [{
      rows: [
        [t('slashCmd.session.usage.rowModel'), 'local-model'],
        [t('slashCmd.session.usage.rowInputTokens'), '80'],
        [t('slashCmd.session.usage.rowOutputTokens'), '10'],
        [t('slashCmd.session.usage.rowTotalTokens'), '90'],
        [t('slashCmd.session.usage.rowApiCalls'), '2']
      ]
    }])
  })

  it('discards a late reply after the user changes sessions', async () => {
    const { ctx, panel, run, sys } = buildCtx({ 'session.usage': baseUsage({ calls: 1 }) })
    ctx.stale = () => true
    await run('')
    expect(sys).not.toHaveBeenCalled()
    expect(panel).not.toHaveBeenCalled()
  })
})
