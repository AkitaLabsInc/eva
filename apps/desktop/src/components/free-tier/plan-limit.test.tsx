import { act, cleanup, render, screen } from '@testing-library/react'
import { atom } from 'nanostores'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { ChatRuntimeBoundary } from '@/app/chat'
import { PRIMARY_SESSION_VIEW, SessionViewProvider } from '@/app/chat/session-view'
import { stubThreadEnvironment } from '@/components/assistant-ui/test-utils'
import { Thread } from '@/components/assistant-ui/thread'
import { en } from '@/i18n/en'
import { toChatMessages } from '@/lib/chat-messages'
import { $gateway } from '@/store/gateway'

const orgId = 'org-test'
const portal = `https://portal.nousresearch.com/manage-subscription?org_id=${orgId}`
const sessionId = 'limit-session'
const prompt = 'Research these competitors and provide a summary.'

beforeEach(stubThreadEnvironment)

afterEach(() => {
  cleanup()
  $gateway.set(null)
  vi.unstubAllGlobals()
})

function mount(resetsAt?: number) {
  const free = { ok: true, logged_in: true, org_id: orgId, paid_plan: false }
  const subscription = vi.fn().mockResolvedValue(free)
  const openExternal = vi.fn()
  vi.stubGlobal('hermesDesktop', { openExternal })
  $gateway.set({ request: subscription } as never)

  const messages = toChatMessages([
    { role: 'user', content: prompt, timestamp: 1 },
    {
      role: 'assistant',
      content: 'Your request was not processed. Send it again if you still want me to carry it out.',
      display_kind: 'failed_turn',
      display_metadata: {
        error: 'HTTP 429: free model limit',
        error_surface: {
          billing_url: portal, code: 'free_plan_limit', layer: 'provider', org_id: orgId, resets_at: resetsAt, retryable: true
        }
      },
      timestamp: 2
    }
  ])

  const view = {
    ...PRIMARY_SESSION_VIEW,
    $busy: atom(false),
    $messages: atom(messages),
    $runtimeId: atom<string | null>(sessionId),
    $storedId: atom<string | null>('stored-limit-session')
  }

  const reload = vi.fn().mockResolvedValue(undefined)
  render(
    <SessionViewProvider value={view}>
      <ChatRuntimeBoundary
        busy={false}
        onCancel={vi.fn()}
        onEdit={vi.fn()}
        onReload={reload}
        onThreadMessagesChange={vi.fn()}
        suppressMessages={false}
      >
        <MemoryRouter>
          <Thread sessionId={sessionId} />
        </MemoryRouter>
      </ChatRuntimeBoundary>
    </SessionViewProvider>
  )

  return { openExternal, reload, subscription }
}

it.each([undefined, Math.floor(Date.now() / 1000) + 600])(
  'keeps the saved prompt and ignores retired plan recovery with reset time %s',
  async resetsAt => {
    const { openExternal, reload, subscription } = mount(resetsAt)
    const thread = en.assistant.thread
    expect(await screen.findByText(thread.errorRetiredProvider)).toBeTruthy()
    expect(screen.getByRole('button', { name: thread.errorConnectProvider })).toBeTruthy()
    expect(screen.queryByRole('link', { name: en.freePlanLimit.viewPlans })).toBeNull()
    expect(screen.queryByRole('button', { name: en.freePlanLimit.sendWhenResets })).toBeNull()
    expect(screen.queryByText(/HTTP 429/)).toBeNull()
    expect(screen.queryByText(/Your request was not processed/)).toBeNull()

    await act(async () => {
      window.dispatchEvent(new Event('focus'))
    })

    expect(screen.getByText(prompt)).toBeTruthy()
    expect(subscription.mock.calls.flat()).not.toContain('subscription.state')
    expect(openExternal).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
  }
)
