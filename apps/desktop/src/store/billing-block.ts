import type { BillingBlock } from '@hermes/shared'
import { atom } from 'nanostores'

import { openExternalLink } from '@/lib/external-link'

/**
 * The active inference billing wall, if any. Set from the gateway
 * `message.complete` / `error` event when a turn fails with
 * `FailoverReason.billing` (see `agent/billing_links.py`). One global slot: a
 * credit wall on the active session's provider is the whole app's problem, and
 * the newest block wins. Cleared when a new turn starts or the user dismisses.
 */
export interface ActiveBillingBlock {
  block: BillingBlock
  sessionId: string
  at: number
}

export const $billingBlock = atom<ActiveBillingBlock | null>(null)

/**
 * Navigation intent counter. A toast fired outside React (or any surface
 * without router context) bumps this to ask the shell — which owns
 * `useNavigate` — to open Settings → Providers in-app. See `contrib/wiring.tsx`.
 */
export const $billingSettingsRequest = atom(0)

export function setBillingBlock(sessionId: string, block: BillingBlock): void {
  $billingBlock.set({ at: Date.now(), block, sessionId })
}

export function clearBillingBlock(sessionId?: string): void {
  const current = $billingBlock.get()

  if (!current) {
    return
  }

  // A scoped clear (new turn on session X) must not wipe a block raised by a
  // different session's provider.
  if (sessionId && current.sessionId !== sessionId) {
    return
  }

  $billingBlock.set(null)
}

export function requestBillingSettings(): void {
  $billingSettingsRequest.set($billingSettingsRequest.get() + 1)
}

/** A legacy account or a server with no billing page needs a different provider. */
function billingUrl(block: BillingBlock): string | null {
  if (!block.billing_url || block.is_nous) {
    return null
  }

  const url = URL.parse(block.billing_url)

  return url?.protocol === 'https:' && !/(^|\.)nousresearch\.com\.?$/i.test(url.hostname) ? url.href : null
}

export function runBillingRecovery(block: BillingBlock): void {
  const url = billingUrl(block)

  if (url) {
    openExternalLink(url)
  } else {
    requestBillingSettings()
  }
}

export function billingCtaLabel(block: BillingBlock, copy: { addCredits: string; providers: string }): string {
  return billingUrl(block) ? copy.addCredits : copy.providers
}
